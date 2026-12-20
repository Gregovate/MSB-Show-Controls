"""Preserve 2024/25 counter ZIPs without deleting, extracting or replacing anything."""
import os
import re
import tempfile
import zipfile
from pathlib import Path

from inspect_counter_sd import listing
from show_pc_traffic import Counter, DEVICES, season_root
from traffic_progress import awake, Progress
from backup import read_file


def verify(path, expected):
    with path.open('rb') as f:
        if read_file(f) != expected:
            raise ValueError(f'Digest or length differs: {path}')
    with zipfile.ZipFile(path) as archive:
        if not any(not item.is_dir() for item in archive.infolist()) or archive.testzip() is not None:
            raise ValueError(f'Empty or damaged ZIP: {path}')


def save(counter, directory, name, size, dest, progress):
    dest.mkdir(parents=True, exist_ok=True)
    counter.select(directory)
    with tempfile.NamedTemporaryFile(dir=dest, suffix='.partial', delete=False) as out:
        tmp = Path(out.name)
    try:
        progress.update('Reading ' + name)
        remote = directory.strip('/') + '/' + name if directory != '/' else name
        with counter.get('/download', filename=name) as response, tmp.open('wb') as f:
            expected = read_file(response, f)
        if expected[0] != size or listing(counter, directory).get(name) != size:
            raise ValueError(f'Unstable or incomplete download: {remote}')
        verify(tmp, expected)
        target = dest/name
        if target.exists():
            with target.open('rb') as f:
                if read_file(f) != expected:
                    target = dest / (name[:-4] + '-SD-' + expected[1][:16] + '.zip')
        if not target.exists():
            # Windows rename refuses an existing destination.
            tmp.rename(target)
        verify(target, expected)
        print(f'VERIFIED {remote} -> {target} | {size} bytes | SHA256 {expected[1]}', flush=True)
        return target
    finally:
        tmp.unlink(missing_ok=True)


def collect(device, counter, roots, progress):
    active = counter.status()['seasonFolder']
    parent = active.rsplit('/',1)[0]
    found = set()
    try:
        pending = ['/', parent]
        for folder in pending:
            print(f'{device} checking {folder}', flush=True)
            rows = listing(counter, folder)
            for name, size in rows.items():
                if size is None:
                    if folder == parent and name in ('2024','2025'):
                        pending.append(parent+'/'+name)
                    continue
                if not name.lower().endswith('.zip'):
                    continue
                # A year in a filename is a routing hint, never proof of completeness.
                years = {y for y in roots if str(y) in name or folder.endswith('/'+str(y))}
                if (len(years)!=1 or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9 ._()-]*\.zip',name,re.I)
                        or name.upper().startswith('GC' if device=='Car' else 'CC')):
                    print(f'REVIEW ONLY {folder} {name} ({size} bytes)')
                    continue
                year = years.pop()
                save(counter, folder, name, size, roots[year]/'season-archive'/(device+'Counter'), progress)
                found.add(year)
    finally:
        counter.select(active)
    for year in sorted(set(roots)-found):
        print(f'{device} {year}: no matching ZIP in scanned directories. Review original exports.')
    return found


if __name__ == '__main__':
    if os.name != 'nt':
        raise SystemExit('Run on the Show PC with Google Drive mounted.')
    roots = {y: season_root(y) for y in (2024, 2025)}
    failed = False
    with awake(), Progress() as progress:
        for device, settings in DEVICES.items():
            try:
                result = collect(device, Counter(device,'http://'+settings[0],lambda:None), roots, progress)
                failed |= len(result) != len(roots)
            except Exception as exc:
                failed = True
                print(f'{device} INCOMPLETE: {exc}', flush=True)
    print('Review missing or ambiguous files.' if failed else 'ZIP copies verified. Check season coverage separately.')
    raise SystemExit(int(failed))
