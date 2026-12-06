# Install the Home Assistant card from the park laptop.
$ErrorActionPreference = 'Stop'
$repo = Split-Path -Parent $PSScriptRoot
$python = Join-Path $repo '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $python)) { $python = 'python' }
& $python -c 'import websocket'
if ($LASTEXITCODE -ne 0) {
    & $python -m pip install websocket-client
    if ($LASTEXITCODE -ne 0) { throw 'Could not install websocket-client.' }
}
& $python (Join-Path $PSScriptRoot 'install_counter_recovery.py')
if ($LASTEXITCODE -ne 0) { throw 'The recovery card installation did not finish.' }
