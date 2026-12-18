# GAL 2026-12-18 | Compare both live rosters and repair the operator camera grids.
[CmdletBinding()]
param([switch]$Preview)
$ErrorActionPreference = 'Stop'
$repo = Split-Path -Parent $PSScriptRoot
$python = Join-Path $repo '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $python)) { $python = 'python' }
& $python -c "import websocket, yaml; assert hasattr(websocket, 'create_connection')"
if ($LASTEXITCODE -ne 0) {
    & $python -m pip install websocket-client PyYAML
    if ($LASTEXITCODE -ne 0) { throw 'Missing Python dependencies.' }
}
$arguments = @((Join-Path $PSScriptRoot 'install_traffic_views.py'))
if ($Preview) { $arguments += '--preview' }
& $python @arguments
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
