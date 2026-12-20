"""MSB Show Controls: offline FIFO travel estimates from nightly or manual counter backups."""
import argparse, shutil
import csv, hashlib, io, json, math, os, statistics, sys, zipfile
from collections import defaultdict
from datetime import date, datetime
from pathlib import Path

DEFAULT_ROOT = Path(r"\\192.168.3.20\config\msb-traffic-backups")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'ha'/'custom_components'/'msb_counter_backup'))
from backup import verify_zip

def import_manual(source, root, day):
    """Copy the latest manual pair without replacing or deleting any archives."""
    for device in ('Car', 'Gate'):
        folder = device+'Counter'
        candidates = sorted((source/folder).glob(f'{folder}-{day}-*.zip'))
        if not candidates:
            print(f'No local {device} archive. Checking server instead.')
            continue
        src = candidates[-1]
        label = src.stem[len(folder)+1:]
        verify_zip(src, device, label)
        dst = root/'manual'/folder/src.name
        dst.parent.mkdir(parents=True, exist_ok=True)
        if not dst.exists():
            # Exclusive creation prevents overwrites. Verify the destination again below.
            with src.open('rb') as original, dst.open('xb') as target:
                shutil.copyfileobj(original, target)
        verify_zip(dst, device, label)
        if hashlib.sha256(src.read_bytes()).digest()!=hashlib.sha256(dst.read_bytes()).digest():
            raise ValueError(f'Archive conflict: {dst}')
        print('Verified copy:',dst)

def select_pair(root, day):
    # Prefer a complete nightly pair. Do not silently mix two capture types.
    for kind in ('season-files','manual'):
        pair = {}
        for device in ('Car','Gate'):
            folder = device+'Counter'
            suffix = '' if kind=='season-files' else '-*'
            matches = sorted((root/kind/folder).glob(f'{folder}-{day}{suffix}.zip'))
            if matches:
                pair[device] = matches[-1]
        if len(pair)==2:
            print('Archive source:',kind)
            return pair
    raise ValueError(f'No complete nightly or manual pair for {day} under {root}')

def read_log(path, device, day):
    verify_zip(path, device, path.stem[len(device+'Counter-'):])
    name = f'SD/CC/{day.year}/EnterLog.csv' if device == 'Car' else f'SD/GC/{day.year}/ExitLog.csv'
    print(path.name)
    with zipfile.ZipFile(path) as z:
        m = json.loads(z.read('manifest.json'))
        if m['device'] != device or path.stem != device+'Counter-'+m['date']:
            raise ValueError('Archive identity mismatch')
        data = z.read(name)
        meta = m['files'][name]
        if len(data) != meta['bytes'] or hashlib.sha256(data).hexdigest() != meta['sha256']:
            raise ValueError('Log failed manifest check: '+name)
    events = {}
    col = 'EnterDailyTotal' if device=='Car' else 'ExitDailyTotal'
    rows = csv.reader(io.StringIO(data.decode('utf-8-sig',errors='replace')),skipinitialspace=True)
    header = next(rows, [])
    if len(header)<3 or header[0].strip()!='DateTime' or header[2].strip()!=col:
        raise ValueError(f'Unexpected header {header!r}')
    last = None
    for row in rows:
        if not row or not row[0].strip().startswith(str(day)):
            continue
        t = datetime.strptime(row[0].strip(),'%Y-%m-%d %H:%M:%S')
        k = int(row[2])
        if k<1 or (last and (k<=last[0] or t<last[1])):
            raise ValueError(f'Check reset, duplicate or clock reversal at {name} line {rows.line_num}')
        events[k]=t
        last=k,t
    if not events:
        raise ValueError('No events for requested date in '+name)
    print(f'{len(events)} records, {max(events)-len(events)} missing ordinals through #{max(events)}, {clock(min(events.values()))} to {clock(max(events.values()))}')
    return events

def clock(t):
    return t.strftime('%I:%M:%S %p').lstrip('0')

def analyze(root,day):
    pair = select_pair(root,day)
    entered = read_log(pair["Car"],'Car',day)
    exited = read_log(pair["Gate"],'Gate',day)
    out=root/'analysis'/str(day.year)/f'Trips-{day}'
    out.mkdir(parents=True, exist_ok=True)
    groups=defaultdict(list)
    # Never renumber after a missing log record. Keep raw and unmatched rows.
    with (out/'pairs.csv').open('w',newline='') as f:
        w=csv.writer(f)
        w.writerow(['ordinal','entry_local','exit_local','FIFO_seconds','status'])
        for k in sorted(entered.keys() | exited.keys()):
            a,b=entered.get(k),exited.get(k)
            sec=int((b-a).total_seconds()) if a and b else None
            status='missing entry' if not a else 'missing exit' if not b else 'nonpositive' if sec<=0 else 'FIFO estimate'
            w.writerow([k,a,b,sec,status])
            if a:
                groups[a.replace(minute=a.minute//15*15,second=0)].append(k)
    def durations(keys,offset):
        # Positive offsets simulate extra exits before the matched guest.
        return sorted((exited[k+offset]-entered[k]).total_seconds()/60 for k in keys
                      if k+offset in exited and exited[k+offset]>entered[k])
    def med(vals):
        return round(statistics.median(vals),2) if vals else ''
    offsets=(-5,-1,1,5)
    with (out/'summary.csv').open('w',newline='') as f:
        w=csv.writer(f)
        w.writerow(['entry_period_local','entries','positive_pairs','median_min','mean_min','p90_min']+
                   [f'median_exit_offset_{i:+d}_min' for i in offsets])
        print('Entry period   Pairs/entries   Median    P90 (minutes)')
        for label,keys in [(t.strftime('%I:%M %p').lstrip('0'),v) for t,v in sorted(groups.items())]+[('All',list(entered))]:
            vals=durations(keys,0)
            p90=round(vals[math.ceil(.9*len(vals))-1],2) if vals else ''
            w.writerow([label,len(keys),len(vals),med(vals),round(statistics.mean(vals),2) if vals else '',p90]+
                       [med(durations(keys,i)) for i in offsets])
            print(f'{label:12} {len(vals):5}/{len(keys):<6} {str(med(vals)):>7} {str(p90):>8}')
    print('Unpaired entries:',len(entered.keys()-exited.keys()),'Unpaired exits:',len(exited.keys()-entered.keys()),
          'Nonpositive:',sum(exited[k]<=entered[k] for k in entered.keys() & exited.keys()))
    print('Approximate FIFO only. Staff, missing crossings and reordered cars can shift matches.')
    print('Offset columns are sensitivity checks, not corrections. Results:',out)

if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('day', type=date.fromisoformat)
    parser.add_argument('--root', type=Path, default=DEFAULT_ROOT)
    parser.add_argument('--import-manual', action='store_true', help='Copy legacy local archives to server first')
    args = parser.parse_args()
    if args.root == DEFAULT_ROOT and (os.name!='nt' or not args.root.parent.is_dir()):
        parser.error('HA config share unavailable. No local fallback.')
    if args.import_manual:
        import_manual(Path(os.environ['LOCALAPPDATA'])/'MSB-Recovery',args.root,args.day)
    analyze(args.root,args.day)
