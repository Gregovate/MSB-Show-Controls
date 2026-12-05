# Run during maintenance from the reviewed Show Controls checkout.
[CmdletBinding(DefaultParameterSetName='Templates')]
param(
    [Parameter(ParameterSetName='Templates')][switch]$TemplatesOnly,
    [Parameter(ParameterSetName='Badges')][switch]$BadgesOnly
)
$ErrorActionPreference = 'Stop'
$repo = Split-Path -Parent $PSScriptRoot
$python = Join-Path $repo '.venv\Scripts\python.exe'
if (-not (Test-Path $python)) { $python = 'python' }
& $python -c 'import yaml, websocket'
if ($LASTEXITCODE -ne 0) {
    & $python -m pip install PyYAML websocket-client
    if ($LASTEXITCODE -ne 0) { throw 'Could not install dashboard dependencies.' }
}
if ($BadgesOnly) {
    & $python (Join-Path $PSScriptRoot 'install_nightly_traffic.py') --badges-only
    if ($LASTEXITCODE -ne 0) { throw 'Audit badge update failed. See the error above.' }
    return
}
$source = Join-Path $repo 'ha\packages\traffic_analytics.yaml'
$target = '\\192.168.3.20\config\packages\traffic_analytics.yaml'
$backup = Join-Path $env:TEMP ("traffic_analytics-{0}.yaml" -f (Get-Date -Format 'yyyyMMdd-HHmmss-fff'))
Copy-Item -LiteralPath $target -Destination $backup
Write-Host "Original analytics package backed up to $backup"
try {
    Copy-Item -LiteralPath $source -Destination $target -Force
    if ((Get-FileHash $source).Hash -ne (Get-FileHash $target).Hash) { throw 'Package readback failed.' }
    $options = @()
    if ($TemplatesOnly) { $options += '--templates-only' }
    & $python (Join-Path $PSScriptRoot 'install_nightly_traffic.py') @options
    if ($LASTEXITCODE -ne 0) { throw 'Dashboard update or live configuration check failed.' }
} catch {
    # Avoid overwriting a separate edit made on HA during this installation.
    if ((Get-FileHash $target).Hash -eq (Get-FileHash $source).Hash) {
        Copy-Item -LiteralPath $backup -Destination $target -Force
        Write-Host 'Restored the previous analytics package. Dashboard backups are listed above.'
    }
    throw
}
if ($TemplatesOnly) { Write-Host 'Configuration checked and Home Assistant templates reloaded.'; return }
Write-Host 'Configuration checked and dashboard updates verified. Restart Home Assistant during maintenance to load the new MQTT entities.'
