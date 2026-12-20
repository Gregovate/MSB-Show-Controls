"""Archive the laptop's MSB-Recovery tree on the Show PC. Copy only unless --move."""
import argparse
import hashlib
import os
from pathlib import Path
import re
import shutil
import stat
import tempfile

if __package__:
    from .traffic_progress import Progress, awake
else:
    from traffic_progress import Progress, awake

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


def inventory(folder, progress, phase, total=0):
    progress.update(phase, 0, total)
    done = 0
    result = {}
    def visit(directory):
        nonlocal done
        checked(directory)
        for path in directory.iterdir():
            rel = path.relative_to(folder)
            if stat.S_ISDIR(checked(path).st_mode):
                result[rel] = None
                visit(path)
            else:
                result[rel] = digest(path)
                done += 1
                progress.update(phase, done, total, rel)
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
        # Stage on the destination. Windows rename fails if a concurrent copy arrived.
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


def transfer(source, root, move=False, direct=False, verify_only=False):
    with awake(), Progress() as progress:
        return _transfer(source, root, move, direct, verify_only, progress)


def _transfer(source, root, move, direct, verify_only, progress):
    def targets(rel):
        return [root / rel] if direct else destinations(root, rel)

    snapshot = inventory(source, progress, 'Hashing source')
    files = {p: h for p, h in snapshot.items() if h is not None}
    if not files:
        raise ValueError("No source files found")
    print(f"Found {len(files)} files. Destination: {root}", flush=True)
    ensure_dir(root)
    ensure_dir(root / "historical-recovery")
    ensure_dir(root / "manual")
    copied = 0
    for rel, expected in snapshot.items():
        for dst in targets(rel):
            if verify_only:
                if expected is None and not dst.is_dir():
                    raise ValueError(f"Copy and sync new directory first: {dst}")
                continue
            if expected is None:
                ensure_dir(dst)
            else:
                copy_file(source / rel, dst, expected)

        if expected is not None and not verify_only:
            copied += 1
            progress.update('Copying and checking', copied, len(files), rel)

    # Global barrier. Every file must verify before any local original is removed.
    if inventory(source, progress, 'Rechecking source', len(files)) != snapshot:
        raise ValueError("Local files changed during transfer. Rerun after writes stop.")
    for index, (rel, expected) in enumerate(files.items(), 1):
        for dst in targets(rel):
            if digest(dst) != expected:
                raise ValueError(f"Verification failed: {dst}")
        progress.update('Verifying destination', index, len(files), rel)
    print(f"VERIFIED {len(files)} source files against destination using SHA-256.", flush=True)
    if not move:
        return
    for index, (rel, expected) in enumerate(files.items(), 1):
        local = source / rel
        if digest(local) != expected or any(digest(p) != expected for p in targets(rel)):
            raise ValueError(f"Changed during cleanup. Stopped at {local}")
        local.unlink()
        progress.update('Removing verified originals', index, len(files), rel)
    # Never recursively delete. New or locked contents prevent directory removal.
    for rel in sorted(snapshot, key=lambda p: len(p.parts), reverse=True):
        if snapshot[rel] is None:
            (source / rel).rmdir()
    source.rmdir()
    print(f"MOVED {len(files)} verified files. Source tree removed.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--move", action="store_true", help="Remove verified local originals")
    args = parser.parse_args()
    parser.error("Legacy laptop-to-HA migration retired. Use Show PC migration instead.")
