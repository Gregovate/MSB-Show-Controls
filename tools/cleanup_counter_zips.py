"""Remove only three byte-verified, cloud-archived root ZIPs. Preview by default."""
import argparse
import os
from archive_counter_seasons import Counter, DEVICES, Progress, awake, listing, read_file, season_root, verify

# Pins from independent Drive readback. Never infer eligibility from a name or size.
FILES = {
    'Car': [('CC261123.zip', 2026, 'historical-recovery', 542207,
             'a536552f9a0c613d85e40b47dd2cc8aaac938442306164d5efb4166d77b3babb')],
    'Gate': [('GC2024.zip', 2024, 'season-archive', 205011,
              'fc280119690dac1f65e3b77e624a5f70f9867f63952190ba4b3f83f0d703cb83'),
             ('GC2025.zip', 2025, 'season-archive', 3314,
              'd915e6f3a91e99f248a0c3cbed60c0b4ae31fc8a42bd42420371ea6a243a0678')]
}


def healthy(counter, active):
    s = counter.status()
    if (s['seasonFolder'] != active or s.get('firmware') != '2026.12.18.6'
            or s.get('countsReady') is not True or s.get('journalHealth') != 'OK'
            or s.get('journalArchive') != 'IDLE'):
        raise RuntimeError('Unexpected season, firmware or counter health. Stop and inspect.')


def run(device, counter, roots, progress, apply=False):
    active = '/' + DEVICES[device][1] + '/2026'
    healthy(counter, active)
    try:
        for name, year, folder, size, digest in FILES[device]:
            path = roots[year] / folder / (device + 'Counter') / name
            progress.update('Checking Drive and SD', name=name)
            verify(path, (size, digest))
            rows = listing(counter, '/')
            if name not in rows:
                print(f'{device} /{name} absent. Drive verified.', flush=True)
                continue
            if rows[name] != size:
                raise ValueError(f'Unexpected SD size for {name}')
            with counter.get('/download', filename=name) as stream:
                if read_file(stream) != (size, digest):
                    raise ValueError(f'SD content differs for {name}')
            print(f'{device} VERIFIED /{name} ({size} bytes) -> {path}', flush=True)
            if not apply:
                continue
            # The firmware resolves basenames relative to a shared folder pointer.
            # Recheck root immediately before deletion. Never request a binary override.
            healthy(counter, active)
            if listing(counter, '/').get(name) != size:
                raise RuntimeError('Root inventory changed')
            with counter.get('/delete', filename=name) as response:
                if response.read().decode().strip() != 'File deleted successfully: /' + name:
                    raise RuntimeError(f'Unexpected delete response for {name}. Inspect SD.')
            if name in listing(counter, '/'):
                raise RuntimeError(f'Removal unconfirmed: {name}')
            print(f'{device} REMOVED /{name}', flush=True)
    finally:
        counter.select(active)
    healthy(counter, active)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apply', action='store_true', help='Remove verified root ZIPs only')
    args = parser.parse_args()
    if os.name != 'nt':
        raise SystemExit('Use the Show PC with G: mounted.')
    roots = {y: season_root(y) for y in (2024, 2025, 2026)}
    print('Close file managers and avoid concurrent backup jobs. Run outside show hours.')
    with awake(), Progress() as progress:
        # Preflight both devices before any removal. Repeat checks at removal time.
        for apply in ([False, True] if args.apply else [False]):
            print('APPLY' if apply else 'PREVIEW', flush=True)
            for device in FILES:
                run(device, Counter(device, 'http://' + DEVICES[device][0], lambda: None),
                    roots, progress, apply)
    print('Checks complete.' if args.apply else 'Preview complete. No SD files changed.')
