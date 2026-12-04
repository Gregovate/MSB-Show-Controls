# Install only this integration and its package on the existing HA config share.
[CmdletBinding()]
param([string]$Config = '\\192.168.3.20\config')
$ErrorActionPreference = 'Stop'
$source = Join-Path (Split-Path -Parent $PSScriptRoot) 'ha'
if (!(Test-Path -LiteralPath (Join-Path $Config 'configuration.yaml') -PathType Leaf)) {
    throw "Home Assistant configuration share unavailable: $Config"
}
$files = @('custom_components\msb_counter_backup\backup.py',
    'custom_components\msb_counter_backup\__init__.py',
    'custom_components\msb_counter_backup\manifest.json',
    'custom_components\msb_counter_backup\services.yaml',
    'packages\counter_sd_backup.yaml')
foreach ($file in $files) {
    $from = Join-Path $source $file
    $target = Join-Path $Config $file
    $dir = [IO.Path]::GetDirectoryName($target)
    [IO.Directory]::CreateDirectory($dir) | Out-Null
    $tmp = Join-Path $dir ([guid]::NewGuid().ToString() + '.tmp')
    try {
        Copy-Item -LiteralPath $from -Destination $tmp
        if ((Get-FileHash -LiteralPath $from).Hash -ne (Get-FileHash -LiteralPath $tmp).Hash) {
            throw "HA copy failed verification: $file"
        }
        if (Test-Path -LiteralPath $target) {
            if ((Get-FileHash -LiteralPath $tmp).Hash -eq (Get-FileHash -LiteralPath $target).Hash) { continue }
            [IO.File]::Replace($tmp, $target, "$target.$(Get-Date -Format yyyyMMdd-HHmmss-fff).bak")
        } else { [IO.File]::Move($tmp, $target) }
    } finally { if (Test-Path -LiteralPath $tmp) { Remove-Item -LiteralPath $tmp } }
}
Write-Host 'Files installed. In Home Assistant, check configuration under Developer tools > YAML, then restart Home Assistant to load the nightly backup.'
