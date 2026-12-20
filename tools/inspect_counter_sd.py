"""List counter SD cleanup candidates without modifying card contents."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'ha/custom_components/msb_counter_backup'))
from backup import Counter, DEVICES


def listing(counter, folder):
    # The firmware shares this directory pointer with the browser and backup job.
    counter.select(folder)
    with counter.get('/listFiles') as reply:
        lines = reply.read().decode().splitlines()
    if lines[:2] != [f'Files in {folder}:', 'Name\tSize (bytes)\tLast Write']:
        raise ValueError(f'Unexpected or incomplete listing: {folder}')
    entries = {}
    for line in lines[2:]:
        if not line:
            continue
        name, size, stamp = line.split('\t')
        directory = size == '(folder)'
        if directory:
            name = name.removesuffix('/')
        if not name or name in ('.', '..') or '/' in name or '\\' in name or name in entries:
            raise ValueError(f'Invalid entry in {folder}')
        entries[name] = None if directory else int(size)
    return entries


def inspect(device, counter):
    state = counter.status()
    active = state['seasonFolder']
    parent = active.rsplit('/', 1)[0]
    print(f"{device}: {active}", flush=True)
    for key in ('firmware', 'countsReady', 'journalHealth', 'journalArchive', 'sdRecovery'):
        if key in state:
            print(f'  {key} = {state[key]}')
    try:
        for folder in ('/', parent, active):
            print(f'Listing {folder}', flush=True)
            rows = listing(counter, folder)
            for name, size in rows.items():
                path = folder.rstrip('/') + '/' + name
                label = 'retain'
                if path == active + '-TEST' and size is None:
                    label = 'review cutover archive'
                elif folder == '/' and size is not None and name.lower().endswith('.zip'):
                    label = 'review root ZIP'
                print(f'  {path} | {"folder" if size is None else str(size)+" bytes"} | {label}')
        # Do not enumerate TrafficJournal. Its listing can be large on an ESP32.
        journal = counter.json('/occupancyJournal')
        if journal.get('device') != state['device']:
            raise ValueError('Journal identity mismatch')
        print('Journal:', {k: journal.get(k) for k in ('floor','last','cleanThrough','incident')})
    finally:
        counter.select(active)


if __name__ == '__main__':
    failed = False
    for device, settings in DEVICES.items():
        try:
            inspect(device, Counter(device, 'http://' + settings[0], lambda: None))
        except Exception as exc:
            print(f'{device} inventory incomplete: {exc}', flush=True)
            failed = True
    sys.exit(int(failed))
