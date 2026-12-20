# Dashboard only. Run from the Show Controls checkout on the park network.
# Reuse the audit installer for browser login, backup, concurrency check and readback.
[CmdletBinding()]
param([switch]$TabletsOnly, [switch]$AllDashboards)
$ErrorActionPreference = 'Stop'
$repo = Split-Path -Parent $PSScriptRoot
$python = Join-Path $repo '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $python)) { $python = 'python' }
if (-not (Test-Path -LiteralPath (Join-Path $PSScriptRoot 'install_audit_warning.py'))) {
    throw 'Run this installer in the MSB-Show-Controls tools folder.'
}
& $python -c 'import yaml, websocket'
if ($LASTEXITCODE -ne 0) {
    & $python -m pip install PyYAML websocket-client
    if ($LASTEXITCODE -ne 0) { throw 'Dashboard dependencies failed to install.' }
}

# Keep this block ASCII for Windows PowerShell 5.1 stdin.
$installer = @'
import json
import sys
from contextlib import closing
from copy import deepcopy
from urllib.request import Request, urlopen
sys.path.insert(0, sys.argv[1])
import yaml
from install_audit_warning import HA, install, login, post

CARD = yaml.safe_load(r"""
# Read-only. The shutdown target is independent of HA's admission extension.
type: markdown
grid_options:
  columns: 12
  rows: auto
content: |
  {%- set t = now() -%}
  {%- set stop = today_at('21:30') -%}
  {%- set close = as_datetime(states('sensor.msb_effective_entry_closing_time'), none) -%}
  {%- set valid = close is not none and close.tzinfo is not none and as_local(close).date() == t.date() -%}
  {%- set gate = states('binary_sensor.msb_show_open') -%}
  {%- set pre = valid and gate == 'on' and close > t -%}
  {%- set closed = valid and gate == 'off' and t >= close -%}
  {%- set n = states('sensor.msb_in_park_cars_canonical') | int(none) -%}
  {# Use the raw derivative because the published per-minute rate shuts off at close. #}
  {%- set r = states('sensor.msb_exit_rate_cars_s') | float(0) * 60 -%}
  {%- set x = states.sensor.msb_gate_counter_exit_cars -%}
  {%- set age = (t - x.last_changed).total_seconds() if x is defined and x is not none and is_number(x.state) else 99999 -%}
  {# Keep the two live streams independent of admissions and official windows. #}
  {%- set e = states.sensor.msb_car_counter_enter_cars -%}
  {%- set ea = (t - e.last_changed).total_seconds() if e is defined and e is not none and is_number(e.state) else 99999 -%}
  {%- set ir = states('sensor.msb_enter_rate_cars_s') | float(-1) * 60 -%}
  {# After closing, anchor the estimate to the latest observed count event.
     A quiet gate does not advance the expected exit every minute. #}
  {%- set healthy = n is not none and n >= 0 and 0 <= age < 99999 and 0 <= ea < 99999 -%}
  {%- set anchor = closed and healthy and age <= ea and x.last_changed >= close -%}
  {%- set base = as_local(close) if pre else (as_local(x.last_changed) if anchor else t) -%}
  {%- set left = (stop - base).total_seconds() / 60 -%}
  {%- set recorded = as_local(x.last_changed).strftime('%I:%M:%S %p').lstrip('0') if healthy and as_local(x.last_changed).date() == t.date() else '' -%}
  {%- set estimate = (pre or closed) and healthy and n > 0 and r > 0 and (age <= 120 or anchor) -%}
  {%- set usable = false -%}
  {%- set historical = false -%}
  {# Before cutoff, compare projected occupancy with an unchanged count. #}
  {%- if estimate -%}
    {%- set projected = n + (ir - r) * (base - t).total_seconds() / 60 -%}
    {%- set trend = pre and 0 <= ea <= 120 and ir >= 0 and projected > 0 -%}
    {%- set count = projected if trend else n -%}
    {%- set up = timedelta(seconds=59, microseconds=999999) -%}
    {%- set finish = (base + timedelta(minutes=count/r) + up).strftime('%I:%M %p').lstrip('0') -%}
    {%- set historical = anchor and (age > 120 or base + timedelta(minutes=count/r) <= t) -%}
    {%- set usable = not historical -%}
    {%- set margin = (left - ([count,n] | max) / r) | round(0,'floor') | int -%}
  {%- endif -%}
  ### Park clearing

  ## {{ 'Estimate at last exit update ' ~ finish if historical else ('Estimated empty ' ~ finish if usable else 'Verify guest clearance' if closed and healthy else 'Estimated empty unavailable') }}

  | Park status | Estimate |
  |:--|--:|
  | Count balance | **{{ n if n is not none and n >= 0 else 'Unknown' }}** |
  | Scheduled shutdown | 9:30 PM |
  {% if usable -%}
  {% if trend -%}
  | At {{ base.strftime('%I:%M %p').lstrip('0') }} | {{ count | round(0) | int }} cars projected |
  | If count stays at {{ n }} | {{ (base + timedelta(minutes=n/r) + up).strftime('%I:%M %p').lstrip('0') }} |
  {% elif pre -%}
  | At {{ base.strftime('%I:%M %p').lstrip('0') }} | Assuming {{ n }} cars |
  {% endif -%}
  | {{ 'Later estimate' if trend else 'Timing' }} | {{ (margin ~ ' min ahead of schedule') if margin > 0 else (((-margin) ~ ' min past shutdown') if margin < 0 else 'No time to spare') }} |
  | Show extension | **{{ 'Extend show' if margin <= 0 else ('Prepare to extend' if margin < 10 else 'Currently unnecessary') }}** |
  {% else -%}
  | Show extension | **Verify with captain** |
  {% endif %}
  {% if not (pre or closed) -%}
  Check admission schedule.
  {% elif n is none or n < 0 -%}
  Occupancy unreliable. Check counters.
  {% elif not healthy -%}
  Check counters.
  {% elif n == 0 -%}
  Count is zero. Confirm the park is clear.
  {% elif closed and not usable and recorded -%}
  Last exit count change **{{ recorded }}**. Live ETA paused.
  {% elif not usable -%}
  No recent exit rate. ETA withheld.
  {% endif %}
  {% if 0 <= ea < 86400 and as_local(e.last_changed).date() == t.date() -%}
  Last entry **{{ as_local(e.last_changed).strftime('%I:%M:%S %p').lstrip('0') }}** ({{ (ea / 60) | int ~ ' min ago' if ea >= 60 else 'under a minute ago' }})
  {% endif %}

  | Live counts | Cars | 5 min avg | Last change |
  |:--|--:|--:|--:|
  | In | {{ e.state if ea != 99999 else '--' }} | {{ ((ir | round(2)) ~ '/min') if 0 <= ea <= 120 and ir >= 0 else '--' }} | {{ as_local(e.last_changed).strftime('%I:%M:%S %p').lstrip('0') if ea != 99999 else '--' }} |
  | Out | {{ x.state if age != 99999 else '--' }} | {{ ((r | round(2)) ~ '/min') if 0 <= age <= 120 and r > 0 else '--' }} | {{ as_local(x.last_changed).strftime('%I:%M:%S %p').lstrip('0') if age != 99999 else '--' }} |

  Verify the final guest exit before shutdown.
""")

def patch(config):
    # Match the live section, preserving other customizations including the graph.
    result = deepcopy(config)
    view, = [v for v in result['views'] if v.get('path') == 'car-count-audit']
    cards, = [s['cards'] for s in view['sections'] if any(
        c.get('type') == 'markdown' and 'sensor.msb_in_park_cars_canonical' in c.get('content','')
        and 'Gate sample' in c['content'] for c in s.get('cards', []))]
    existing = [i for i,c in enumerate(cards) if c.get('type') == 'markdown'
                and '### Park clearing' in c.get('content','')]
    if len(existing) > 1:
        raise RuntimeError('Multiple clearing cards found. No change made.')
    if existing:
        cards[existing[0]] = CARD
    else:
        i, = [i for i,c in enumerate(cards) if c.get('type') == 'markdown'
              and 'Gate sample' in c.get('content','')]
        cards.insert(i+1, CARD)
    # Hide only the legacy show-only rate row and explanation after closing.
    # Preserve all existing visibility conditions and the operator's graph.
    rule = dict(condition='state', entity='binary_sensor.msb_show_open', state='on')
    for card in cards:
        row = card.get('type') == 'glance' and {
            'sensor.msb_enter_rate_cars_min', 'sensor.msb_exit_rate_cars_min',
            'sensor.msb_travel_time_estimate_min'
        } == {item.get('entity') if isinstance(item, dict) else item
              for item in card.get('entities', [])}
        explanation = (card.get('type') == 'markdown'
                       and 'sensor.msb_exit_rate_cars_min' in card.get('content', '')
                       and 'Park trip' in card['content'])
        if row or explanation:
            conditions = card.setdefault('visibility', [])
            if rule not in conditions:
                conditions.append(rule.copy())
    return result

# Generate both tablet displays from the audit formula so time zones, admission
# extensions and stale-count handling cannot diverge between screens.
PREFIX = CARD['content'].split('### Park clearing')[0]
SUMMARY = PREFIX + """{%- if not (pre or closed) -%}
Unavailable
{%- elif not healthy -%}
Check counters
{%- elif n == 0 -%}
Verify park clear
{%- elif historical -%}
Last ETA {{ finish }} | Verify clear
{%- elif closed and not usable and recorded -%}
Exit count {{ recorded }} | Verify clear
{%- elif not usable -%}
Check exits
{%- else -%}
{{ finish }}
{%- endif -%}"""
TILE = dict(type='custom:mushroom-template-card', primary='Estimated last exit',
            secondary=SUMMARY, multiline_secondary=True, icon='mdi:clock-end', color='teal',
            tap_action={'action':'none'}, hold_action={'action':'none'},
            double_tap_action={'action':'none'})

def groups(node):
    if isinstance(node, dict):
        for key, value in node.items():
            if key == 'cards' and isinstance(value, list):
                yield value
            yield from groups(value)
    elif isinstance(node, list):
        for value in node:
            yield from groups(value)

def tablet(config, role):
    result = deepcopy(config)
    view, = [v for v in result['views'] if v.get('path') == 'show-control']
    lists = list(groups(view))
    old = [(cards,i) for cards in lists for i,c in enumerate(cards)
           if c.get('primary') == TILE['primary'] and c.get('type') == TILE['type']]
    if len(old) > 1:
        raise RuntimeError('Duplicate estimated exit tiles. Review ' + role)
    tile = deepcopy(TILE)
    if role == 'captain':
        tile['grid_options'] = {'columns':'full'}
    if old:
        cards,i = old[0]
        cards[i] = tile
    elif role == 'captain':
        (cards,i), = [(cards,i) for cards in lists for i,c in enumerate(cards)
                   if c.get('type') == 'grid' and any(
                     child.get('entity') == 'sensor.msb_in_park_cars_canonical'
                     for child in c.get('cards', []))]
        cards.insert(i+1,tile)
    else:
        cards, = [cards for cards in lists if any(
            c.get('entity') == 'switch.lane_2_switch' for c in cards)
            and any(c.get('entity') == 'sensor.msb_travel_time_estimate_min' for c in cards)]
        if len(cards) != 3:
            raise RuntimeError('Kiosk traffic layout changed. Check Lane 2 grid.')
        cards.append(tile)
    return result

def targets(ws,token):
    if json.loads(ws.recv())['type'] != 'auth_required':
        raise RuntimeError('Unexpected HA greeting')
    ws.send(json.dumps(dict(type='auth',access_token=token)))
    if json.loads(ws.recv())['type'] != 'auth_ok':
        raise RuntimeError('Login failed')
    def read(seq,kind,**kw):
        ws.send(json.dumps(dict(id=seq,type=kind,**kw)))
        reply=json.loads(ws.recv())
        if reply.get('id') != seq or not reply.get('success'):
            raise RuntimeError('Unable to read ' + kind)
        return reply['result']
    found={}
    for i,d in enumerate(read(1,'lovelace/dashboards/list'),2):
        path=d.get('url_path')
        label=(str(path)+' '+str(d.get('title'))).lower()
        if not path or d.get('mode') != 'storage' or not any(
                k in label for k in ('captain','kiosk','volunteer')):
            continue
        cfg=read(i,'lovelace/config',url_path=path)
        for v in cfg.get('views',[]):
            if v.get('path') != 'show-control':
                continue
            title=v.get('title','').lower().replace(' ','')
            role=('captain' if title=='parkcaptain' or 'captain' in label else
                  'kiosk' if title=='showdata' or path=='kiosk-dashboard' else None)
            if not role:
                continue
            if role in found:
                raise RuntimeError('Ambiguous dashboard for '+role)
            # Validate both layouts before writing either dashboard.
            tablet(cfg,role)
            found[role]=path
    if set(found) != {'captain','kiosk'}:
        raise RuntimeError('Could not identify both show-control dashboards. Found '+str(found))
    return found


def run():
    import websocket
    auth = login()
    try:
        token = auth['access_token']
        tablets = sys.argv[2] != 'audit'
        # Ask HA to render the card before any dashboard write.
        request = Request(HA + '/api/template', data=json.dumps({'template': SUMMARY if tablets else CARD['content']}).encode(),
                          headers={'Authorization': 'Bearer ' + token, 'Content-Type': 'application/json'})
        with urlopen(request, timeout=20) as response:
            preview = response.read().decode()
        if not preview.strip() or (not tablets and '### Park clearing' not in preview):
            raise RuntimeError('Card preview failed. Dashboard unchanged.')
        print(preview.strip())
        with closing(websocket.create_connection(HA.replace('http:', 'ws:') + '/api/websocket',
                                                 timeout=30, suppress_origin=True)) as ws:
            if not tablets:
                install(ws, token, patch)
                return
            paths = targets(ws,token)
        if sys.argv[2] == 'all':
            request = Request(HA + '/api/template', data=json.dumps({'template': CARD['content']}).encode(),
                              headers={'Authorization': 'Bearer ' + token, 'Content-Type': 'application/json'})
            with urlopen(request, timeout=20) as response:
                audit = response.read().decode()
            if '### Park clearing' not in audit:
                raise RuntimeError('Audit preview failed. Dashboard unchanged.')
            print(audit.strip())
            with closing(websocket.create_connection(HA.replace('http:', 'ws:') + '/api/websocket',
                                                     timeout=30, suppress_origin=True)) as ws:
                install(ws, token, patch)
        for role,path in paths.items():
            with closing(websocket.create_connection(HA.replace('http:', 'ws:') + '/api/websocket',
                                                     timeout=30, suppress_origin=True)) as ws:
                install(ws, token, lambda cfg: tablet(cfg,role), path)
    finally:
        post('/auth/token', dict(action='revoke', token=auth['refresh_token']))

if __name__ == '__main__':
    run()
'@
$mode = if ($AllDashboards) { 'all' } elseif ($TabletsOnly) { 'tablets' } else { 'audit' }
$installer | & $python - $PSScriptRoot $mode
if ($LASTEXITCODE -ne 0) { throw 'Park clearing update failed. Review the output above.' }
if ($AllDashboards) { Write-Host 'Refresh Audit, Park Captain and kiosk ShowData.'; return }
if ($TabletsOnly) { Write-Host 'Refresh Park Captain and kiosk ShowData. No restart needed.'; return }
Write-Host 'Refresh Overview > Car Count Audit. No restart or schedule change.'
