"""Show PC only. Direct counter reads never require the HA share."""
import argparse
import contextlib
import hashlib
from datetime import datetime, time, timedelta
import os
from pathlib import Path
import sys

from move_msb_recovery import CONFIG, checked, transfer

BASE = Path(__file__).resolve().parents[1]
def season_root(year, drive=Path("G:/")):
    """Resolve an existing season. Never invent a second shared drive or season."""
    parents = [drive / 'Sesonal Files', drive / 'Seasonal Files',
               drive / 'Shared drives' / 'Seasonal Files']
    matches = [p / str(year) for p in parents if (p / str(year)).is_dir()]
    if len(matches) != 1:
        raise ValueError(f'Expected one existing G: season folder for {year}. Found {matches}')
    return matches[0] / 'Traffic'


def show_year(now):
    # The final Dec 31 backup is collected on Jan 1.
    return (now.date() - timedelta(days=1)).year


ROOT = None  # Resolved only on the Show PC.
sys.path[:0] = [str(BASE/'ha/custom_components/msb_counter_backup'), str(BASE/'ha/packages')]
from backup import Counter, capture, verify_zip, DEVICES
from backup_show_buckets import main as save_buckets


def nightly(root, now=datetime.now):
    """Use the show date and the original maintenance windows on the park clock."""
    start = now()
    label = (start.date() - timedelta(days=1)).isoformat()
    print(start.isoformat(), 'show night', label)
    if start.time() < time(0, 15):
        return 0
    failed = 0
    if start.time() < time(6):
        failed = save_buckets(root)
    if start.time() < time(0, 45):
        return failed

    def check_time():
        current = now()
        if current.date() != start.date() or current.hour >= 6:
            raise TimeoutError("Counter maintenance window ended")

    folder = root / 'season-files'
    for device in DEVICES:
        try:
            if start.hour < 6:
                capture(device, folder, label, check_time=check_time)
            else:
                verify_zip(folder / (device+'Counter') / f'{device}Counter-{label}.zip', device, label)
            print('VERIFIED', device, label)
        except Exception as exc:
            failed = 1
            print('FAILED', device, label, exc)
    return failed


LEGACY = {'counter_sd_backup.yaml': '0ddb9ef684e6b0443c043d00a73bd9161e3055c2b786e2b86cb3af988f1b4391', 'traffic_bucket_backup.yaml': 'a571b06631df0ed3a072ccb708aade337411562c5bad8176365f82f767c219a5'}

def retire(apply):
    # Preserve custom edits. Only retire known, unmodified package definitions.
    pending = []
    for name, expected in LEGACY.items():
        path = CONFIG / 'packages' / name
        if not path.exists():
            continue
        if path.read_bytes() == (BASE/'ha/packages'/name).read_bytes():
            continue
        disabled = path.with_suffix('.yaml.disabled')
        if (not apply or disabled.exists() or
                hashlib.sha256(path.read_bytes().replace(b'\r\n', b'\n')).hexdigest() != expected):
            raise ValueError(f'Check HA package before migration: {path}')
        pending.append((path, disabled))
    for path, disabled in pending:
        path.rename(disabled)
        print('Disabled on disk:', path)


def report_archives(root, label):
    print('Drive location:', root, flush=True)
    for device in DEVICES:
        folder = device + 'Counter'
        path = root/'season-files'/folder/f'{folder}-{label}.zip'
        if path.is_file():
            verify_zip(path, device, label)
            print('Nightly ZIP verified:', path.name, flush=True)
        else:
            print('Nightly ZIP missing:', path.name, flush=True)
        manual = sorted((root/'manual'/folder).glob(f'{folder}-{label}-*.zip'))
        if manual:
            verify_zip(manual[-1], device, manual[-1].stem[len(folder)+1:])
            print('Manual ZIP verified:', manual[-1].name, flush=True)
        else:
            print('No manual ZIP for', device, label, flush=True)


def migrate(move):
    # Only the dedicated legacy traffic directory is eligible for removal.
    source = CONFIG / 'msb-traffic-backups'
    if not (CONFIG/'configuration.yaml').is_file():
        raise ValueError("HA config share unavailable")
    checked(source)
    allowed = {'CarCounter','GateCounter','analysis','manual','season-files','historical-recovery'}
    unexpected = [p.name for p in source.iterdir() if p.name not in allowed or not p.is_dir()]
    if unexpected:
        raise ValueError(f'Unrecognized HA content, inspect first: {unexpected}')
    transfer(source, ROOT, move, direct=True, verify_only=move)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['nightly','copy-ha','move-ha','check','retire-ha'])
    args = parser.parse_args()
    now = datetime.now()
    year = 2026 if args.command in ('copy-ha','move-ha','retire-ha') else show_year(now)
    ROOT = season_root(year)
    marker = Path(os.environ['LOCALAPPDATA'])/'MSB-Show-Controls'/'traffic-host.txt'
    if os.name != 'nt' or marker.read_text().strip().lower() != os.environ['COMPUTERNAME'].lower():
        parser.error("Install on the Show PC first")
    if args.command in ('nightly','check'):
        ROOT.mkdir(exist_ok=True)
    checked(ROOT)
    if not ROOT.is_dir():
        parser.error("Seasonal Files unavailable")
    if args.command == 'check':
        print(ROOT)
    if args.command == 'nightly':
        with (ROOT/'backup.log').open('a', encoding='utf8', buffering=1) as log:
            with contextlib.redirect_stdout(log), contextlib.redirect_stderr(log):
                probe = marker.with_suffix('.probe')
                if probe.exists():
                    probe.unlink()
                    for device, settings in DEVICES.items():
                        state = Counter(device, 'http://' + settings[0], lambda: None).status()
                        print(datetime.now(), 'PROBE', device, state['seasonFolder'])
                    sys.exit(0)
                status = nightly(ROOT)
                if datetime.now().time() < time(0,45) and not status:
                    sys.exit(0)
                if status:
                    (ROOT/'BACKUP-FAILED.txt').write_text(f'{datetime.now()} See backup.log')
                else:
                    (ROOT/'BACKUP-FAILED.txt').unlink(missing_ok=True)
                sys.exit(status)
    elif args.command == 'retire-ha':
        retire(True)
    elif args.command != 'check':
        if args.command == 'move-ha':
            retire(False)
        migrate(args.command == 'move-ha')
        if args.command == 'copy-ha':
            report_archives(ROOT, (now.date()-timedelta(days=1)).isoformat())
