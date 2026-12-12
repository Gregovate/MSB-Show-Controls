"""Audit, install or roll back the food reader from the Show Controls checkout."""
import argparse
from datetime import datetime
from hashlib import sha256
import json
from pathlib import Path
import re
import tempfile

SOURCE = Path(__file__).resolve().parents[1] / "ha"
COMPONENT = "custom_components/msb_show_sheet/"
CAR = COMPONENT + "car_sheet.py"
SIGNS = "packages/signs.yaml"
SENSOR = COMPONENT + "sensor.py"
# Released food platforms. Match across Git's Windows line endings.
RELEASED_FOOD_SENSORS = {
    "e162e1d21d4151ce4662ad065af886a905595dbb4362593f09f19e4c2dc8c1bd",  # b57a455
    "fa509a955eea0fd011ae6aa312576454f05aa741183ea733cc1f528710dc892d",  # 03c9d5a
}
FILES = (CAR, COMPONENT + "manifest.json", COMPONENT + "food.py", SENSOR, "packages/show_food.yaml", SIGNS)
# Normalized hashes of the reviewed main sources and the working OAuth uploader.
BASE = {COMPONENT + "manifest.json": "ae668648f00f7da5a40b47a973399bd5e3c5a388022436774b9695326e167f12",
        CAR: "7171b4e40a688e0b27debf2b0a21f395a21ec5b01c7df8978043a67a377f986b",
        SIGNS: "48449f503596d40be1568f4740e2e2e3e9224c7d484456b28062a7bdae211a04"}
OAUTH_CAR = "8688f22b4d3b7a888ee5d3eaa3af4dc0d4e1300a933f7c246fc918fb8ce00c7a"
ENTITY = "sensor.msb_season_food_total"


def read(path):
    return path.read_bytes() if path.exists() else None


def digest(data):
    return sha256(data.replace(b"\r\n", b"\n")).hexdigest() if data is not None else None


def check_registry(config):
    registry = json.loads((config / ".storage/core.entity_registry").read_text(encoding="utf-8"))
    for entry in registry["data"]["entities"]:
        eid = entry["entity_id"]
        if not eid.startswith("sensor."):
            continue
        uid = ENTITY.split(".")[1]
        if (re.fullmatch(re.escape(ENTITY) + r"(?:_\d+)?", eid)
                or (entry["unique_id"] == uid and entry["platform"] == "msb_show_sheet")):
            if (eid, entry["platform"], entry["unique_id"]) != (ENTITY, "msb_show_sheet", uid):
                raise ValueError(f"Resolve the existing food entity registry entry {eid} before installing")


def check_food_setup(config):
    check_registry(config)
    if not (config / COMPONENT / "__init__.py").is_file():
        raise ValueError("Existing msb_show_sheet installation not found")
    if not any((config / p / "msb-show-sheets.json").is_file() for p in ("msb_show_sheet", ".")):
        raise ValueError("Existing Sheets credential not found in either supported location")
    # Detect copied platform packages under another filename, including nested packages.
    for path in (config / "packages").rglob("*"):
        if path.suffix.lower() in (".yml", ".yaml") and path != config / "packages/show_food.yaml":
            if re.search(r"(?m)^\s*-?\s*platform:\s*['\"]?msb_show_sheet\b", path.read_text(encoding="utf-8-sig")):
                raise ValueError(f"Food platform already configured in {path}")


def plan(config, reminder_only=False):
    if not reminder_only:
        check_food_setup(config)
    changes = {}
    for rel in ((SENSOR,) if reminder_only else FILES):
        old, new = read(config / rel), (SOURCE / rel).read_bytes()
        current = digest(old)
        if reminder_only and old is None:
            raise ValueError("Sensor-only upgrade requires the installed season food sensor")
        if current == digest(new):
            print("Current:", rel)
        elif rel == CAR and current == OAUTH_CAR:
            print("Keeping verified Workspace OAuth uploader:", rel)
        elif current != BASE.get(rel) and not (rel == SENSOR and current in RELEASED_FOOD_SENSORS):
            raise ValueError(f"Installed file differs from reviewed source: {rel}. Reconcile the live copy first.")
        else:
            print("Would install:", rel)
            changes[rel] = (old, new)
    return changes


def replace(path, expected, new):
    if read(path) != expected:
        raise ValueError(f"{path} changed during the operation")
    if new is None:
        path.unlink()
        return
    # Stage alongside the destination so a dropped SMB transfer cannot truncate it.
    with tempfile.NamedTemporaryFile(dir=path.parent, prefix=".msb-food-", delete=False) as stream:
        temp = Path(stream.name)
    try:
        temp.write_bytes(new)
        if temp.read_bytes() != new or read(path) != expected:
            raise ValueError(f"Staged copy or destination changed for {path}")
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)


def restore(config, backup):
    manifest = json.loads((backup / "manifest.json").read_text(encoding="utf-8"))
    if set(manifest) - set(FILES):
        raise ValueError("Unexpected paths in food rollback manifest")
    pending = []
    for rel, hashes in manifest.items():
        current, old = read(config / rel), read(backup / rel)
        if digest(old) != hashes["original"]:
            raise ValueError(f"Missing or damaged original backup for {rel}")
        if current == old:
            continue
        if digest(current) != hashes["installed"]:
            raise ValueError(f"Restore stopped: {rel} has changed since this installation")
        pending.append((config / rel, current, old))
    for path, current, old in reversed(pending):
        replace(path, current, old)
    print("File rollback complete. Check configuration and restart HA in the approved window.")


def install(config, changes):
    if not changes:
        print("All food files already current.")
        return
    backup = Path.home() / ("MSB-food-before-" + datetime.now().strftime("%Y%m%d-%H%M%S-%f"))
    backup.mkdir()
    manifest = {}
    for rel, (old, new) in changes.items():
        manifest[rel] = {"original": digest(old), "installed": digest(new)}
        if old is not None:
            path = backup / rel
            path.parent.mkdir(exist_ok=True, parents=True)
            path.write_bytes(old)
    (backup / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print("Backup:", backup, flush=True)
    try:
        for rel, (old, new) in changes.items():
            replace(config / rel, old, new)
            if read(config / rel) != new:
                raise ValueError(f"Readback failed for {rel}")
    except Exception:
        restore(config, backup)
        raise
    print("Verified installed files. Check configuration before the approved restart.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=Path(r"\\192.168.3.20\config"))
    parser.add_argument("--reminder-only", action="store_true",
                        help="Audit or update only the already-installed food sensor")
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--apply", action="store_true")
    action.add_argument("--restore", type=Path, metavar="BACKUP")
    args = parser.parse_args()
    if args.restore:
        if args.reminder_only:
            parser.error("--restore uses the files listed in the backup")
        restore(args.config, args.restore)
    else:
        changes = plan(args.config, reminder_only=args.reminder_only)
        if args.apply:
            install(args.config, changes)
        else:
            print("Read-only audit complete.")
