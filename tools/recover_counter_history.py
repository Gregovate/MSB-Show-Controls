"""Show PC only. Preserve loose historical exports and inspect the Car snapshot."""
import os
import re
import tempfile
import zipfile
from pathlib import Path

from archive_counter_seasons import Counter, DEVICES, Progress, awake, listing, read_file, save, season_root, verify


def describe(path):
    # Report date evidence without assuming the counter clocks were correct.
    with zipfile.ZipFile(path) as archive:
        files = [item for item in archive.infolist() if not item.is_dir()]
        print(f'{path.name}: {len(files)} files')
        for i, item in enumerate(files):
            name = item.filename
            if name.lower().endswith('.csv'):
                dates = set()
                with archive.open(item) as stream:
                    for line in stream:
                        for y,m,d,mm,dd,yy in re.findall(
                            rb'\b(20\d\d)[/-](\d{1,2})[/-](\d{1,2})|\b(\d{1,2})[/-](\d{1,2})[/-](20\d\d)', line):
                            dates.add((int(y or yy), int(m or mm), int(d or dd)))
                spans = []
                for year in sorted({dt[0] for dt in dates}):
                    days = sorted(f'{m:02}-{d:02}' for y,m,d in dates if y == year)
                    spans.append(f'{year} {days[0]} to {days[-1]} ({len(days)} dates)')
                print(f'  {name} | {item.file_size} bytes | {", ".join(spans) or "review dates"}')
            elif i < 5 or name.lower().endswith('.zip'):
                print(f'  {name} | {item.file_size} bytes')


def preserve(counter, folder, dest, device, progress):
    rows = listing(counter, folder)
    dest.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=dest, suffix='.partial', delete=False) as out:
        tmp = Path(out.name)
    try:
        hashes = {}
        with zipfile.ZipFile(tmp, 'w', zipfile.ZIP_DEFLATED) as archive:
            for name, size in sorted(rows.items()):
                if size is None:
                    print(f'REVIEW subfolder skipped: {folder}/{name}')
                    continue
                if not re.fullmatch(r'[A-Za-z0-9_. ()-]+', name):
                    raise ValueError(f'Review unexpected name {name!r}')
                progress.update(f'Reading {folder}/{name}')
                with counter.get('/download', filename=name) as src, archive.open('SD/'+name,'w') as dst:
                    hashes[name] = read_file(src, dst)
                if hashes[name][0] != size:
                    raise ValueError(f'Incomplete download: {folder}/{name}')
            if not hashes:
                raise ValueError(f'No direct files in {folder}')
            archive.writestr(zipfile.ZipInfo('SHA256SUMS'), ''.join(f'{v[1]}  SD/{k}\n' for k,v in hashes.items()))
        if listing(counter, folder) != rows:
            raise ValueError(f'Inventory changed: {folder}')
        with zipfile.ZipFile(tmp) as archive:
            for name, expected in hashes.items():
                with archive.open('SD/'+name) as src:
                    if read_file(src) != expected:
                        raise ValueError(f'Readback mismatch: {name}')
        with tmp.open('rb') as src:
            digest = read_file(src)
        # On Windows rename cannot replace an existing archive.
        target = dest / f'{device}Counter-{folder[-4:]}-SD-exports-{digest[1][:16]}.zip'
        if not target.exists():
            tmp.rename(target)
        verify(target, digest)
        print(f'VERIFIED {target} | SHA256 {digest[1]}', flush=True)
        describe(target)
    finally:
        tmp.unlink(missing_ok=True)


def recover(device, counter, roots, progress):
    active = counter.status()['seasonFolder']
    parent = active.rsplit('/', 1)[0]
    try:
        folders = listing(counter, parent)
        for year in (2024, 2025):
            if folders.get(str(year), False) is None:
                print(f'{device} reading {parent}/{year}', flush=True)
                preserve(counter, f'{parent}/{year}', roots[year]/'season-archive'/(device+'Counter'), device, progress)
        if device == 'Car':
            name = 'CC261123.zip'
            size = listing(counter, '/').get(name)
            if not size:
                raise ValueError(f'Missing or empty {name}')
            # Keep the whole original, including nested ZIPs, pending review.
            target = save(counter, '/', name, size, roots[2026]/'historical-recovery'/'CarCounter', progress)
            describe(target)
    finally:
        counter.select(active)


if __name__ == '__main__':
    if os.name != 'nt':
        raise SystemExit('Run on the Show PC with Google Drive mounted.')
    roots = {y: season_root(y) for y in (2024, 2025, 2026)}
    failed = False
    with awake(), Progress() as progress:
        for device, settings in DEVICES.items():
            try:
                recover(device, Counter(device,'http://'+settings[0],lambda:None), roots, progress)
            except Exception as exc:
                failed = True
                print(f'{device} INCOMPLETE: {exc}', flush=True)
    print('Review coverage and cloud sync before SD cleanup.')
    raise SystemExit(int(failed))
