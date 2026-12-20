# Manual current-season backup on the park LAN. Defaults to both counters.
[CmdletBinding()]
param([ValidateSet('Gate','Car','Both')][string]$Counter = 'Both',
      [string]$Destination)

$ErrorActionPreference = 'Stop'
$collector = Join-Path (Split-Path -Parent $PSScriptRoot) 'ha\custom_components\msb_counter_backup\backup.py'
$python = Join-Path $env:USERPROFILE '.platformio\python3\python.exe'
if (!(Test-Path -LiteralPath $python)) { $python = (Get-Command python -ErrorAction Stop).Source }
$root = & $python "$PSScriptRoot\show_pc_traffic.py" check
if ($LASTEXITCODE -ne 0) { throw 'Run on the configured Show PC.' }
if (!$Destination) { $Destination = Join-Path $root manual }
& $python $collector $Counter $Destination
if ($LASTEXITCODE -ne 0) { throw 'See the failed counter above. Any verified ZIP is available at its printed path.' }
