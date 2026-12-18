# GAL 2026-12-18 | Install the HA-hosted camera clock check from Show Controls.
# Run on a Windows admin workstation with browser access to park HA.
param([switch]$Preview)
$ErrorActionPreference = 'Stop'
$repo = Split-Path -Parent $PSScriptRoot
$python = Join-Path $repo '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $python)) { $python = 'python' }
& $python -c "import importlib.util, sys; sys.exit(0 if importlib.util.find_spec('websocket') else 1)"
if ($LASTEXITCODE -ne 0) {
    & $python -m pip install websocket-client
    if ($LASTEXITCODE -ne 0) { throw 'Could not install websocket-client.' }
}
$arguments = @((Join-Path $PSScriptRoot 'install_camera_clock_audit.py'))
if ($Preview) { $arguments += '--preview' }
& $python @arguments
if ($LASTEXITCODE -ne 0) { throw 'Camera clock audit installation did not complete. See the error above.' }
