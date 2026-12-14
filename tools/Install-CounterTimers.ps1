# Install the protected timer cards without changing any helper values.
$ErrorActionPreference = 'Stop'
$repo = Split-Path -Parent $PSScriptRoot
$python = Join-Path $repo '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $python)) { $python = 'python' }
& $python -c 'import importlib.util, sys; sys.exit(importlib.util.find_spec(sys.argv[1]) is None)' websocket
if ($LASTEXITCODE -ne 0) {
    & $python -m pip install websocket-client
    if ($LASTEXITCODE -ne 0) { throw 'Could not install websocket-client.' }
}
& $python (Join-Path $PSScriptRoot 'install_counter_timers.py')
if ($LASTEXITCODE -ne 0) { throw 'The counter timer installation did not finish.' }
