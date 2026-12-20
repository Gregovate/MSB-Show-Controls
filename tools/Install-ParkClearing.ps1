# Dashboard only. Run from the Show Controls checkout on the park network.
# Reuse the audit installer for browser login, backup, concurrency check and readback.
[CmdletBinding()]
param()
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
  {%- set base = as_local(close) if pre else t -%}
  {%- set left = (stop - base).total_seconds() / 60 -%}
  ### Park clearing | 9:30 PM target
  {% if not (pre or closed) %}
  **Check admission schedule and actual gate status.** Projection paused.
  {% elif n is none or n < 0 %}
  **Occupancy unreliable.** Check counters and cameras.
  {% elif n == 0 %}
  **Count is zero.** Confirm the last guest has exited with the captain.
  {% else %}
  {% if age > 120 or age < 0 or r <= 0 %}
  **Estimated empty unavailable.** Check exits now. ETA withheld.
  {% else %}
  {# Stop projecting arrivals at cutoff. Keep the fixed-count scenario for comparison. #}
  {%- set projected = n + (ir - r) * (base - t).total_seconds() / 60 -%}
  {%- set trend = pre and 0 <= ea <= 120 and ir >= 0 and projected > 0 -%}
  {%- set count = projected if trend else n -%}
  {%- set duration = count / r -%}
  {%- set margin = left - ([count,n] | max) / r -%}
  {%- set eta = base + timedelta(minutes=duration) -%}
  {%- set up = timedelta(seconds=59, microseconds=999999) %}
  {%- set finish = (eta + up).strftime('%I:%M %p').lstrip('0') %}
  {% if trend %}
  **{{ count | round(0) | int }} cars** projected at cutoff. If still {{ n }} cars, **{{ (base + timedelta(minutes=n/r) + up).strftime('%I:%M %p').lstrip('0') }}**.
  {% elif pre %}
  Trend unavailable. Assuming **{{ n }} cars** at cutoff.
  {% else %}
  **{{ n }} cars** remaining now. Assumes no further entries.
  {% endif %}

  **Estimated empty {{ finish }}** | Drain **{{ duration | round(0,'ceil') | int }} min**

  {{ 'Prepare show extension' if margin < 10 else 'Monitor final vehicles' }} | {{ margin | round(0,'floor') | int }} min margin{{ ' (later estimate)' if trend else '' }}
  {% endif %}
  {% if left > 0 %}
  Need **{{ (n / left) | round(2,'ceil') }}/min** for {{ n }} cars by 9:30.
  {% else %}
  **No time left by 9:30. Check show extension now.**
  {% endif %}
  {% endif %}

  Admissions **{{ as_local(close).strftime('%I:%M %p').lstrip('0') if valid else 'Check schedule' }}** | HA **{{ {'on':'open','off':'closed'}.get(gate,'unknown') }}**

  | Live counts | Cars | 5 min avg | Last change |
  |:--|--:|--:|--:|
  | In | {{ e.state if ea != 99999 else '--' }} | {{ ((ir | round(2)) ~ '/min') if 0 <= ea <= 120 and ir >= 0 else '--' }} | {{ as_local(e.last_changed).strftime('%I:%M:%S %p').lstrip('0') if ea != 99999 else '--' }} |
  | Out | {{ x.state if age != 99999 else '--' }} | {{ ((r | round(2)) ~ '/min') if 0 <= age <= 120 and r > 0 else '--' }} | {{ as_local(x.last_changed).strftime('%I:%M:%S %p').lstrip('0') if age != 99999 else '--' }} |

  Steady exits assumed. Times round up. Verify the final guest exit.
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

def run():
    import websocket
    auth = login()
    try:
        token = auth['access_token']
        # Ask HA to render the card before any dashboard write.
        request = Request(HA + '/api/template', data=json.dumps({'template': CARD['content']}).encode(),
                          headers={'Authorization': 'Bearer ' + token, 'Content-Type': 'application/json'})
        with urlopen(request, timeout=20) as response:
            preview = response.read().decode()
        if '### Park clearing' not in preview:
            raise RuntimeError('Card preview failed. Dashboard unchanged.')
        print(preview.strip())
        with closing(websocket.create_connection(HA.replace('http:', 'ws:') + '/api/websocket',
                                                 timeout=30, suppress_origin=True)) as ws:
            install(ws, token, patch)
    finally:
        post('/auth/token', dict(action='revoke', token=auth['refresh_token']))

if __name__ == '__main__':
    run()
'@
$installer | & $python - $PSScriptRoot
if ($LASTEXITCODE -ne 0) { throw 'Park clearing update failed. Review the output above.' }
Write-Host 'Refresh Overview > Car Count Audit. No restart or schedule change.'

