# GAL 2026-12-18 | Temporary MSB HA camera comparison. No production card changes.
[CmdletBinding()]
param([switch]$Preview, [switch]$Remove)
$ErrorActionPreference = 'Stop'
$repo = Split-Path -Parent $PSScriptRoot
$python = Join-Path $repo '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $python)) { $python = 'python' }
& $python -c "import websocket, yaml; assert hasattr(websocket, 'create_connection')"
if ($LASTEXITCODE -ne 0) {
    & $python -m pip install websocket-client PyYAML
    if ($LASTEXITCODE -ne 0) { throw 'Missing Python dependencies.' }
}
$arguments = @((Join-Path $PSScriptRoot 'install_camera_comparison.py'))
if ($Preview) { $arguments += '--preview' }
if ($Remove) { $arguments += '--remove' }
& $python @arguments
if ($LASTEXITCODE -ne 0) { throw 'Comparison dashboard operation incomplete. See the message above.' }
