"""Read production counter files over the park LAN and verify a dated ZIP locally."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import struct
import tempfile
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen

DEVICES = {
    "Car": ("192.168.3.31", "CC", "EnterLog.csv", "HourlyData.csv", "EnterTotal.txt", "ShowTotal.txt"),
    "Gate": ("192.168.3.30", "GC", "ExitLog.csv", "GateHourlyData.csv", "DAILYTOT.txt", "SHOWTOT.txt"),
}
ROOT_FILES = {"operating-settings.a", "operating-settings.b", "recording-calendar.a", "recording-calendar.b"}
CHUNK = 64 * 1024


def read_file(stream, destination=None, check_time=lambda: None):
    digest = hashlib.sha256()
    size = 0
    while True:
        check_time()
        chunk = stream.read(CHUNK)
        if not chunk:
            return size, digest.hexdigest()
        if destination:
            destination.write(chunk)
        digest.update(chunk)
        size += len(chunk)


class Counter:
    def __init__(self, device, base, check_time):
        self.device = device
        self.base = base
        self.check_time = check_time

    def get(self, route, **params):
        self.check_time()
        url = self.base + route + ("?" + urlencode(params) if params else "")
        return urlopen(url, timeout=12)

    def json(self, route):
        with self.get(route) as reply:
            return json.load(reply)

    def select(self, directory):
        with self.get("/changeDirectory", dir=directory) as reply:
            if reply.read().decode().strip() != f"Changed directory to {directory}":
                raise ValueError(f"Could not select {directory}")

    def inventory(self, directory):
        self.select(directory)
        with self.get("/listFiles") as reply:
            lines = reply.read().decode().splitlines()
        if lines[:2] != [f"Files in {directory}:", "Name\tSize (bytes)\tLast Write"]:
            raise ValueError(f"Wrong directory or incomplete listing for {directory}")
        files = {}
        for line in lines[2:]:
            if not line:
                continue
            name, size, stamp = line.split("\t")
            if size == "(folder)":
                continue  # Never descend into old seasons, test folders or journal archives.
            if directory == "/" and name.lower() not in ROOT_FILES:
                continue
            if not name or name in (".", "..") or any(c in name for c in '/\\:\x00') or not size.isdecimal():
                raise ValueError(f"Unsafe or incomplete SD listing in {directory}")
            key = directory.rstrip("/") + "/" + name
            if key in files:
                raise ValueError(f"Duplicate listing for {key}")
            files[key] = (int(size), stamp)
        return files

    def status(self):
        info = self.json("/storageStatus")
        prefix = DEVICES[self.device][1]
        if (info.get("device") != f"esp{self.device}Counter" or info.get("sdAvailable") is not True
                or not re.fullmatch(rf"/{prefix}/[0-9]{{4}}", str(info.get("seasonFolder")))):
            raise ValueError("Unexpected device, season folder or offline SD")
        return info


def check_sources(device, inventory, season):
    names = {path.rsplit("/", 1)[1].lower(): size for path, (size, _) in inventory.items()
             if path.startswith(season + "/")}
    required = (*DEVICES[device][2:], "ShowSummary.csv", "ShowSummaryBuckets.csv")
    for name in required:
        if names.get(name.lower(), 0) <= 0:
            raise ValueError(f"Missing or empty production file: {season}/{name}")
    if not any(names.get("countstate." + slot) == 224 for slot in ("a", "b")):
        raise ValueError(f"No 224-byte count checkpoint in {season}")
    for stem in ("operating-settings", "recording-calendar"):
        if not any(path.lower() in {f"/{stem}.a", f"/{stem}.b"} and size > 0
                   for path, (size, _) in inventory.items()):
            raise ValueError(f"Missing root recovery file: {stem}")


def check_marker(data, floor):
    # Production admission on a replacement SD uses this single immutable record.
    if len(data) != 320:
        raise ValueError("Unexpected production card marker size")
    words = struct.unpack("<80I", data)
    checksum = 2166136261
    for byte in data[:304]:
        checksum = ((checksum ^ byte) * 16777619) & 0xffffffff
    if (words[0:2] != (0x4D53424A, floor) or words[2] not in (1, 2)
            or words[16] != 7 or words[76:78] != (checksum, 0x434D4954)):
        raise ValueError("Invalid production card marker")


def verify_zip(path, device, label):
    with zipfile.ZipFile(path) as archive:
        manifest = json.loads(archive.read("manifest.json"))
        if manifest["device"] != device or manifest["date"] != label or not manifest["files"]:
            raise ValueError(f"Wrong identity/date in {path.name}")
        if len(archive.namelist()) != 1 + len(manifest["files"]) or set(archive.namelist()) != {"manifest.json", *manifest["files"]}:
            raise ValueError("ZIP members differ from manifest")
        for name, meta in manifest["files"].items():
            with archive.open(name) as stream:
                size, digest = read_file(stream)
            if size != meta["bytes"] or digest != meta["sha256"]:
                raise ValueError(f"ZIP readback failed for {name}")


def capture(device, destination, label, *, base=None, check_time=lambda: None, dated=True):
    ip, prefix, *_ = DEVICES[device]
    folder = Path(destination) / (device + "Counter")
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / f"{device}Counter-{label}.zip"
    if dated and target.exists():
        try:
            verify_zip(target, device, label)
        except (OSError, KeyError, ValueError, zipfile.BadZipFile):
            pass  # Replace a damaged local ZIP only after its replacement verifies.
        else:
            return target  # A successful first run costs no extra counter traffic.
    remote = Counter(device, base or f"http://{ip}", check_time)
    before = remote.status()
    season = before["seasonFolder"]
    if season != f"/{prefix}/{label[:4]}":
        raise ValueError(f"Expected season {label[:4]}, found {season}")
    staged = None
    try:
        inventory = remote.inventory("/") | remote.inventory(season)
        check_sources(device, inventory, season)
        journal = remote.json("/occupancyJournal")
        floor = journal["floor"]
        if journal.get("device") != before["device"] or type(floor) is not int or not 0 < floor <= 0xffffffff:
            raise ValueError("Unrecognized production session")
        marker = f"{season}/TrafficJournal/{floor:010d}.bin"
        # Paths are relative to the firmware's shared file-manager directory.
        # From root, an intervening directory change normally fails closed (404).
        remote.select("/")
        with tempfile.NamedTemporaryFile(dir=folder, prefix=target.stem + "-", suffix=".partial", delete=False) as f:
            staged = Path(f.name)
        manifest = {"device": device, "date": label, "before": before, "files": {},
                    "startedUTC": datetime.now(timezone.utc).isoformat()}
        with zipfile.ZipFile(staged, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=3) as archive:
            for path, (expected, stamp) in inventory.items():
                name = "SD" + path
                with remote.get("/download", filename=path.lstrip("/")) as reply, archive.open(name, "w", force_zip64=True) as output:
                    size, digest = read_file(reply, output, check_time)
                if size != expected:
                    raise ValueError(f"{path} changed size or the download was incomplete")
                manifest["files"][name] = {"bytes": size, "sha256": digest, "sdModified": stamp}
            with remote.get("/download", filename=marker.lstrip("/")) as reply:
                data = reply.read(321)
            check_marker(data, floor)
            archive.writestr("SD" + marker, data)
            manifest["files"]["SD" + marker] = {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
            if (remote.inventory("/") | remote.inventory(season)) != inventory:
                raise ValueError("Production files changed during the backup; retry at the next quiet opportunity")
            after = remote.status()
            if any(before.get(key) != after.get(key) for key in ("seasonFolder", "firmware", "daily", "show", "countsReady")):
                raise ValueError("Counter status changed during capture")
            manifest.update(after=after, finishedUTC=datetime.now(timezone.utc).isoformat())
            archive.writestr("manifest.json", json.dumps(manifest, indent=2))
        verify_zip(staged, device, label)
        os.replace(staged, target)
        return target
    finally:
        if staged:
            staged.unlink(missing_ok=True)
        # File manager normally opens on the active season.
        try:
            remote.select(season)
        except (OSError, ValueError, TimeoutError):
            pass


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("counter", choices=[*DEVICES, "Both"])
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    label = datetime.now().strftime("%Y-%m-%d-%H%M%S-%f")
    failures = []
    for device in DEVICES if args.counter == "Both" else [args.counter]:
        try:
            print(f"Copying {device} production SD files ...", flush=True)
            print(f"Verified ZIP: {capture(device, args.destination, label, dated=False)}", flush=True)
        except Exception as exc:
            failures.append(f"{device}: {exc}")
    if failures:
        raise SystemExit("\n".join(failures))
