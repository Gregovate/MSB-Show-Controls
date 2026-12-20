"""Read-only evening sampler. Run on the Show PC in the Drive user's session."""
import csv
import json
import os
import textwrap
import time
from datetime import datetime, timedelta
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from install_audit_warning import HA, login, post
from show_pc_traffic import season_root
from traffic_progress import awake

ENTITIES = dict(
    entered='sensor.msb_car_counter_enter_cars',
    exited='sensor.msb_gate_counter_exit_cars',
    balance='sensor.msb_in_park_cars_canonical',
    lane2='switch.lane_2_switch', admissions='binary_sensor.msb_show_open',
    cutoff='sensor.msb_effective_entry_closing_time',
    travel_min='sensor.msb_travel_time_estimate_min',
    enter_ha_cars_s='sensor.msb_enter_rate_cars_s',
    exit_ha_cars_s='sensor.msb_exit_rate_cars_s',
    advisory_eta='sensor.msb_estimated_last_guest_exit',
    flow_watch='sensor.msb_exit_flow_watch')
for side in ('car', 'gate'):
    counter = side + '_counter'
    for field, suffix in [('status', 'msb_'+counter+'_status_2'),
                          ('alarm', 'msb_'+counter+'_alarm'),
                          ('heartbeat', counter+'_heartbeat')]:
        ENTITIES[side+'_'+field] = 'sensor.msb_'+counter+'_'+suffix


def template():
    # Render the tracked tablet calculation inside the same HA request as its inputs.
    # Never execute installer code or infer what an individual browser displayed.
    source = Path(__file__).with_name('Install-ParkClearing.ps1').read_text(encoding='utf8')
    prefix = textwrap.dedent(source.split('content: |'+'\n', 1)[1].split('  ### Park clearing')[0])
    tile = source.split('SUMMARY = PREFIX + """', 1)[1].split('"""', 1)[0]
    fields = {k: "states('%s')" % v for k, v in ENTITIES.items()}
    fields.update(issued='t.isoformat()', lights_target='stop.isoformat()',
                  tablet_model='label | trim',
                  entry_changed='e.last_changed.isoformat() if e is defined and e is not none else none',
                  exit_changed='x.last_changed.isoformat() if x is defined and x is not none else none')
    body = ', '.join(repr(k)+': '+v for k, v in fields.items())
    return prefix + '{% set label %}' + tile + '{% endset %}{{ {' + body + '} | to_json }}'


def sample(auth, payload):
    for attempt in range(2):
        req = Request(HA+'/api/template', data=payload, headers={
            'Authorization': 'Bearer '+auth['access_token'], 'Content-Type': 'application/json'})
        try:
            with urlopen(req, timeout=12) as response:
                row = json.load(response)
            if not isinstance(row, dict) or not ENTITIES.keys() <= row.keys():
                raise ValueError('Unexpected HA response')
            return row
        except HTTPError as exc:
            if exc.code != 401 or attempt:
                raise
            # Keep credentials in memory only. Refresh once on expiration.
            token = json.loads(post('/auth/token', dict(grant_type='refresh_token',
                               client_id=auth['client_id'], refresh_token=auth['refresh_token'])))
            auth['access_token'] = token['access_token']


def enrich(row, history):
    # Require every intervening minute. A reset, outage or absent count leaves a blank.
    stamp = datetime.fromisoformat(row['issued'])
    minute = int(stamp.timestamp() // 60)
    history[minute] = row
    for side in ('entered', 'exited'):
        for window in (1, 5, 15):
            key = f'{side}_{window}m_cars_min'
            row[key] = None
            try:
                series = [history[i] for i in range(minute-window, minute+1)]
                values = [int(r[side]) for r in series]
                elapsed = (stamp-datetime.fromisoformat(series[0]['issued'])).total_seconds()
                if min(values) >= 0 and values == sorted(values) and elapsed > 0:
                    row[key] = round(60*(values[-1]-values[0])/elapsed, 3)
            except (KeyError, TypeError, ValueError):
                pass
    return row


def publish(local, root):
    # Publish the full session so a temporary Drive failure heals on the next tick.
    folder = root / 'live'
    folder.mkdir(parents=True, exist_ok=True)
    dest = folder / local.name
    data = local.read_bytes()
    temp = dest.with_suffix('.partial')
    temp.write_bytes(data)
    if temp.read_bytes() != data:
        raise OSError('Drive staging verification failed')
    temp.replace(dest)
    return dest


def run():
    start = datetime.now()
    end = start.replace(hour=22, minute=0, second=0, microsecond=0)
    if not 17 <= start.hour < 22:
        raise SystemExit('Start between 17:00 and 22:00 park time.')
    payload = json.dumps({'template': template()}).encode()
    local = Path.home() / 'MSB-Backups' / 'traffic-live' / start.strftime('traffic-%Y-%m-%d-%H%M%S.csv')
    local.parent.mkdir(parents=True, exist_ok=True)
    print('Local session:', local, flush=True)
    history = {}
    writer = None
    with local.open('x', encoding='utf8', newline='') as handle, awake():
        auth = login(include_client=True)
        try:
            while datetime.now() < end:
                tick = datetime.now()
                try:
                    row = sample(auth, payload)
                    if abs(datetime.fromisoformat(row['issued']).timestamp()-time.time()) > 60:
                        raise ValueError('Check Show PC and HA clocks')
                except (OSError, ValueError, KeyError) as exc:
                    print(tick, 'HA sample missed', type(exc).__name__, getattr(exc,'code',''), flush=True)
                else:
                    enrich(row, history)
                    if writer is None:
                        writer = csv.DictWriter(handle, fieldnames=list(row))
                        writer.writeheader()
                    writer.writerow(row)
                    handle.flush()
                    os.fsync(handle.fileno())
                    print(row['issued'], 'IN', row['entered'], 'OUT', row['exited'],
                          'ETA', row['tablet_model'], flush=True)
                if writer:
                    try:
                        print('Drive path:', publish(local, season_root(start.year)), flush=True)
                    except (OSError, ValueError) as exc:
                        print('Local only. Retrying Drive next minute.', exc, flush=True)
                next_tick = tick + timedelta(minutes=1)
                time.sleep(max(0, (next_tick-datetime.now()).total_seconds()))
        finally:
            try:
                post('/auth/token', dict(action='revoke', token=auth['refresh_token']))
            except OSError:
                print('Session revocation failed. Revoke this login in HA.')
    print('Session complete:', local)


if __name__ == '__main__':
    try:
        run()
    except KeyboardInterrupt:
        print('Stopped by operator.')
