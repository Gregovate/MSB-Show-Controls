"""Save each distinct dated official report row on the Show PC during maintenance."""
import csv
import hashlib
import io
import os
import sys
import tempfile
from datetime import date
from pathlib import Path
from urllib.request import urlopen

SOURCES = {"CarCounter": "192.168.3.31", "GateCounter": "192.168.3.30"}
HEADER = "Date,DaysRunning,6PM,7PM,8PM,9PM,After9PM,DailyTotal,ShowTotal,DailyAvgTemp,ExtensionMin"


def save_report(root, device, report):
    rows = csv.reader(io.StringIO(report))
    if next(rows, []) != HEADER.split(","):
        raise ValueError("Unexpected official bucket header")
    saved = 0
    dates = set()
    for row in rows:
        if not row:
            continue
        if len(row) != 11:
            raise ValueError("Incomplete official bucket row")
        day = date.fromisoformat(row[0]).isoformat()
        if day in dates:
            raise ValueError(f"Duplicate report date {day}")
        dates.add(day)
        counts = [int(value) for value in row[2:9]]
        if min(counts) < 0 or sum(counts[:5]) > counts[5]:
            raise ValueError(f"Inconsistent official counts for {day}")
        output = io.StringIO()
        writer = csv.writer(output, lineterminator="\n")
        writer.writerow(HEADER.split(","))
        writer.writerow(row)
        data = output.getvalue().encode()
        folder = root / device / day
        folder.mkdir(parents=True, exist_ok=True)
        # Keep both versions if a counter later corrects an official report.
        target = folder / (hashlib.sha256(data).hexdigest() + ".csv")
        if target.exists():
            if target.read_bytes() != data:
                raise OSError(f"Local backup failed verification: {target}")
            continue
        with tempfile.NamedTemporaryFile(dir=folder, delete=False) as staged:
            temp = Path(staged.name)
            try:
                staged.write(data)
                staged.flush()
                os.fsync(staged.fileno())
            except BaseException:
                temp.unlink(missing_ok=True)
                raise
        try:
            if temp.read_bytes() != data:
                raise OSError("Backup readback failed")
            os.replace(temp, target)
        finally:
            temp.unlink(missing_ok=True)
        saved += 1
    if not dates:
        raise ValueError("No dated reports available")
    return saved


def main(root=None):
    if root is None:
        raise SystemExit("Run the Show PC collector instead.")
    failed = False
    for device, ip in SOURCES.items():
        try:
            with urlopen(f"http://{ip}/ShowSummaryBuckets.csv", timeout=10) as response:
                report = response.read().decode("utf-8-sig")
            added = save_report(root, device, report)
            print(f"{device}: {added} new report versions")
        except (OSError, ValueError, csv.Error) as exc:
            print(f"{device}: {exc}", file=sys.stderr)
            failed = True
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
