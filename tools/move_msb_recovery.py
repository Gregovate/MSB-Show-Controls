"""Archive the laptop's MSB-Recovery tree on park HA. Copy only unless --move."""
import argparse
import hashlib
import os
from pathlib import Path
import re
import shutil
import stat
import tempfile

CONFIG = Path(r"\\192.168.3.20\config")


def checked(path):
    # Reject junctions as well as symlinks before walking or copying.
    info = path.lstat()
    if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & 1024:
        raise ValueError(f"Unexpected link or reparse point: {path}")
    return info


def digest(path):
    if not stat.S_ISREG(checked(path).st_mode):
        raise ValueError(f"Expected regular file: {path}")
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.digest()


def inventory(folder):
    result = {}
    def visit(directory):
        checked(directory)
        for path in directory.iterdir():
            rel = path.relative_to(folder)
            if stat.S_ISDIR(checked(path).st_mode):
                result[rel] = None
                visit(path)
            else:
                result[rel] = digest(path)
    visit(folder)
    return result


def destinations(root, rel):
    yield root / "historical-recovery" / rel
    # Keep the original tree intact and make manual captures visible to analysis.
    if len(rel.parts) == 2 and rel.parts[0] in ("CarCounter", "GateCounter"):
        if re.fullmatch(rel.parts[0] + r"-\d{4}-\d{2}-\d{2}-\d{6}-\d{6}\.zip", rel.name):
            yield root / "manual" / rel


def ensure_dir(folder):
    if not folder.exists():
        if folder.parent == folder:
            raise FileNotFoundError(folder)
        ensure_dir(folder.parent)
        folder.mkdir(exist_ok=True)
    if not stat.S_ISDIR(checked(folder).st_mode):
        raise ValueError(f"Expected directory: {folder}")


def copy_file(src, dst, expected):
    ensure_dir(dst.parent)
    if not dst.exists():
        # Stage on the share. Windows rename fails if a concurrent copy arrived.
        with tempfile.NamedTemporaryFile(dir=dst.parent, delete=False, suffix=".partial") as f:
            temp = Path(f.name)
        try:
            shutil.copyfile(src, temp)
            if digest(temp) != expected:
                raise ValueError(f"Copy changed: {src}")
            temp.rename(dst)
        finally:
            temp.unlink(missing_ok=True)
    if digest(dst) != expected:
        raise ValueError(f"Destination conflict: {dst}")


def transfer(source, root, move=False):
    snapshot = inventory(source)
    files = {p: h for p, h in snapshot.items() if h is not None}
    if not files:
        raise ValueError("No source files found")
    print(f"Found {len(files)} files. Destination: {root}", flush=True)
    ensure_dir(root)
    ensure_dir(root / "historical-recovery")
    ensure_dir(root / "manual")
    for rel, expected in snapshot.items():
        for dst in destinations(root, rel):
            if expected is None:
                ensure_dir(dst)
            else:
                copy_file(source / rel, dst, expected)

    # Global barrier. Every file must verify before any local original is removed.
    if inventory(source) != snapshot:
        raise ValueError("Local files changed during transfer. Rerun after writes stop.")
    for rel, expected in files.items():
        for dst in destinations(root, rel):
            if digest(dst) != expected:
                raise ValueError(f"Verification failed: {dst}")
    print(f"VERIFIED {len(files)} source files against HA using SHA-256.", flush=True)
    if not move:
        return
    for rel, expected in files.items():
        local = source / rel
        if digest(local) != expected or any(digest(p) != expected for p in destinations(root, rel)):
            raise ValueError(f"Changed during cleanup. Stopped at {local}")
        local.unlink()
    # Never recursively delete. New or locked contents prevent directory removal.
    for rel in sorted(snapshot, key=lambda p: len(p.parts), reverse=True):
        if snapshot[rel] is None:
            (source / rel).rmdir()
    source.rmdir()
    print(f"MOVED {len(files)} verified files. Local MSB-Recovery removed.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--move", action="store_true", help="Remove verified local originals")
    args = parser.parse_args()
    if os.name != "nt" or not (CONFIG / "configuration.yaml").is_file():
        parser.error("Run on the Windows laptop with the park HA config share connected.")
    source = Path(os.environ["LOCALAPPDATA"]) / "MSB-Recovery"
    if not source.is_absolute() or not source.is_dir():
        parser.error(f"Missing recovery directory: {source}")
    transfer(source, CONFIG / "msb-traffic-backups", args.move)
