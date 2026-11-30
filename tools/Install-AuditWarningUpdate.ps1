# Run from the pulled Show Controls checkout. Use its Python environment if available.
$ErrorActionPreference = 'Stop'
$repo = Split-Path -Parent $PSScriptRoot
$python = Join-Path $repo '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $python)) { $python = 'python' }
& $python -c "import importlib.util, sys; sys.exit(0 if importlib.util.find_spec('websocket') else 1)"
if ($LASTEXITCODE -ne 0) {
    & $python -m pip install websocket-client
    if ($LASTEXITCODE -ne 0) { throw 'Could not install websocket-client.' }
}
& $python (Join-Path $PSScriptRoot 'install_audit_warning.py')
if ($LASTEXITCODE -ne 0) { throw 'Audit dashboard installation did not complete. See the error above.' }
