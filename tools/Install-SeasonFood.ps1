# Run from a Show Controls checkout. With no switch this only compares files.
[CmdletBinding(DefaultParameterSetName = 'Audit')]
param(
    [Parameter(Mandatory, ParameterSetName = 'Install')][switch]$Apply,
    [Parameter(Mandatory, ParameterSetName = 'Slot')][switch]$UpdateSlot17,
    [Parameter(Mandatory, ParameterSetName = 'UndoFiles')][string]$RestoreFiles,
    [Parameter(Mandatory, ParameterSetName = 'UndoSlot')][string]$RestoreSlot17,
    [Parameter(ParameterSetName = 'Audit')]
    [Parameter(ParameterSetName = 'Install')][Alias('SensorOnly')][switch]$ReminderOnly,
    [Parameter(ParameterSetName = 'Audit')]
    [Parameter(ParameterSetName = 'Install')]
    [Parameter(ParameterSetName = 'UndoFiles')][string]$ConfigPath
)
$ErrorActionPreference = 'Stop'
$repoPython = Join-Path (Split-Path -Parent $PSScriptRoot) '.venv/Scripts/python.exe'
$python = if (Test-Path -LiteralPath $repoPython) { $repoPython } else { 'python' }
if ($UpdateSlot17 -or $RestoreSlot17) {
    # The existing browser login uses websocket-client, as on the other park installers.
    & $python -c "import importlib.util, sys; sys.exit(0 if importlib.util.find_spec('websocket') else 1)"
    if ($LASTEXITCODE -ne 0) {
        & $python -m pip install websocket-client
        if ($LASTEXITCODE -ne 0) { throw 'Could not install websocket-client into the selected Python environment.' }
    }
    $script = Join-Path $PSScriptRoot 'update_food_slot.py'
    $arguments = @('--apply')
    if ($RestoreSlot17) { $arguments = @('--restore', $RestoreSlot17) }
} else {
    $script = Join-Path $PSScriptRoot 'install_season_food.py'
    $arguments = @()
    if ($ConfigPath) { $arguments += @('--config', $ConfigPath) }
    if ($ReminderOnly) { $arguments += '--reminder-only' }
    if ($Apply) { $arguments += '--apply' }
    if ($RestoreFiles) { $arguments += @('--restore', $RestoreFiles) }
}
& $python $script @arguments
if ($LASTEXITCODE -ne 0) { throw 'Season food operation did not complete. See the error above.' }
