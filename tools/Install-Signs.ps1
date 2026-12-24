#requires -Version 5.1
<#
.SYNOPSIS
    Preview, install or restore the reviewed MSB Sign Bridge 0.3.4 release.
.DESCRIPTION
    Run from the Windows MSB-Show-Controls main checkout. Default is read-only.
    Only the existing signs package and three files in the local app are updated.
    Does not restart Home Assistant, edit helper values, or update the running app.
    The operator must disable overlays, stop the bridge and approve the maintenance
    window before file changes, and check configuration before restarting.
#>
[CmdletBinding(DefaultParameterSetName='Preview')]
param(
    [Parameter(ParameterSetName='Preview')][switch]$Preview,
    [Parameter(ParameterSetName='Install',Mandatory=$true)][switch]$Apply,
    [Parameter(ParameterSetName='Restore',Mandatory=$true)][string]$Restore,
    [string]$ConfigRoot = '\\192.168.3.20\config',
    [string]$AppRoot,
    [string]$BackupRoot = (Join-Path $HOME 'MSB-Backups')
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$Repo = Split-Path -Parent $PSScriptRoot
$Release = '0.3.4'

# SHA-256 of the exact reviewed 0.3.3 and 0.3.4 files, normalized for Git CRLF.
# Unknown live modifications stop installation; no forced overwrite is offered.
$Files = @(
    @{ Name='signs.yaml'; Source='ha/packages/signs.yaml'; Destination='config';
       Old=@('2be6f07bfd03e017a67b87ecc4d884ae90866e526dcf81884813beadee9da5e5',
             '8ba88c89ef5292950676c011f6215434cea264044eba082622015af2560bf26f');
       New='69ef3091d2a9f001b66f0661b6f25721f7ffffb34a03224ec3ec6141e5684279' },
    @{ Name='engine.py'; Source='ha/local_apps/msb_sign_bridge/engine.py'; Destination='app';
       Old='af2ae77ffa79659b82bbeeaf31e15baeffad0bc9f083fef306c11e4f6d6647d6';
       New='4632648967395a8ce392b42533f28641dfc92c57a8299024f998f7fa0b3216c2' },
    @{ Name='bridge.py'; Source='ha/local_apps/msb_sign_bridge/bridge.py'; Destination='app';
       Old='abd4eedb185f2325e3dfc7a9b526df4c4e3f57e7f26f34512fd4220d6f959d00';
       New='3837c35db8d604fdffa2cbd198042c7948c940598d2324c3c162510f1d00c79a' },
    @{ Name='config.yaml'; Source='ha/local_apps/msb_sign_bridge/config.yaml'; Destination='app';
       Old='2fa6dbfa4a75d9d40efaaf920ac3d9be9f958702295cdfeadb59395ec87b889b';
       New='a589c2a1c0bc5b5afd918074dc4b960c0c3acca39819ba8a72fbb26d02387d35' }
)
$Utf8 = [System.Text.UTF8Encoding]::new($false, $true)

function Get-ByteHash([byte[]]$Bytes) {
    $sha = [System.Security.Cryptography.SHA256]::Create()
    try { return [BitConverter]::ToString($sha.ComputeHash($Bytes)).Replace('-', '').ToLowerInvariant() }
    finally { $sha.Dispose() }
}

function Get-TextHash([byte[]]$Bytes) {
    return Get-ByteHash ($Utf8.GetBytes($Utf8.GetString($Bytes).Replace("`r`n", "`n")))
}

function Read-Bytes([string]$Path) {
    if (-not (Test-Path -LiteralPath $Path -PathType Leaf)) { throw "Required file not found: $Path" }
    # Prevent PowerShell from enumerating the byte array into individual objects.
    return ,([System.IO.File]::ReadAllBytes($Path))
}

function Get-Destination($File) {
    if ($File.Destination -eq 'config') { return Join-Path (Join-Path $ConfigRoot 'packages') $File.Name }
    return Join-Path $AppRoot $File.Name
}

function Set-CheckedFile([string]$Path, [string]$Expected, [byte[]]$Bytes) {
    # Stage on the same SMB filesystem. Never truncate the original in place.
    if ((Get-ByteHash (Read-Bytes $Path)) -ne $Expected) { throw "Destination changed since preflight: $Path" }
    $temp = Join-Path (Split-Path -Parent $Path) ('.msb-signs-' + [guid]::NewGuid().ToString('N') + '.tmp')
    try {
        [System.IO.File]::WriteAllBytes($temp, $Bytes)
        if ((Get-ByteHash (Read-Bytes $temp)) -ne (Get-ByteHash $Bytes)) { throw "Staging verification failed: $Path" }
        if ((Get-ByteHash (Read-Bytes $Path)) -ne $Expected) { throw "Destination changed during staging: $Path" }
        # ReplaceFile is atomic on a supporting Windows/SMB filesystem. Stop if
        # unsupported; do not fall back to a truncate/delete-and-copy write.
        [System.IO.File]::Replace($temp, $Path, [NullString]::Value)
        if ((Get-ByteHash (Read-Bytes $Path)) -ne (Get-ByteHash $Bytes)) { throw "Readback failed: $Path" }
    } finally {
        if (Test-Path -LiteralPath $temp) { Remove-Item -LiteralPath $temp -Force }
    }
}

function Confirm-Maintenance([string]$Word, [bool]$StopBridge = $true) {
    Write-Host ''
    Write-Host 'Use a non-show maintenance window only.' -ForegroundColor Yellow
    Write-Host 'In park HA: turn Sign Overlays Enabled OFF.'
    if ($StopBridge) { Write-Host 'STOP MSB Sign Bridge before replacing app files.' }
    Write-Host 'Confirm the existing configuration has the correct season dates and America/Chicago time zone.'
    if ((Read-Host "Type $Word after doing these checks, or press Enter to cancel") -cne $Word) {
        throw 'Cancelled; no park files changed by this action.'
    }
}

function Restore-Backup([string]$Folder) {
    $manifestPath = Join-Path $Folder 'manifest.json'
    $manifest = Get-Content -LiteralPath $manifestPath -Raw -Encoding UTF8 | ConvertFrom-Json
    if ($manifest.Release -ne $Release -or $manifest.ConfigRoot -ne $ConfigRoot -or $manifest.AppRoot -ne $AppRoot) {
        throw 'Backup release or destination differs from this installation. Nothing restored.'
    }

    # Validate every backup before replacing anything, including partial installs.
    $pending = @()
    if (@($manifest.Files).Count -ne $Files.Count) { throw 'Invalid backup file list.' }
    foreach ($f in $Files) {
        $record = @($manifest.Files | Where-Object { $_.Name -eq $f.Name })
        if ($record.Count -ne 1) { throw "Backup lacks one unique record for $($f.Name)" }
        $r = $record[0]
        $old = Read-Bytes (Join-Path $Folder $f.Name)
        if ((Get-ByteHash $old) -ne $r.Original) { throw "Backup integrity failure: $($f.Name)" }
        $path = Get-Destination $f
        $current = Get-ByteHash (Read-Bytes $path)
        if ($current -eq $r.Original) { continue }
        if ($current -ne $r.Installed) { throw "Restore refused; file changed independently: $path" }
        $pending += [pscustomobject]@{ Path=$path; Expected=$current; Bytes=$old }
    }
    # Restore in reverse installation order; all backup hashes were checked above.
    for ($i = $pending.Count - 1; $i -ge 0; $i--) {
        $item = $pending[$i]
        Set-CheckedFile $item.Path $item.Expected $item.Bytes
        Write-Host "Restored $($item.Path)"
    }
    Write-Host 'Rollback file verification complete. Check HA configuration and reload/rebuild the previous bridge before re-enabling overlays.'
}

# Resolve the existing share and app directory. Samba commonly exposes local apps
# as addons; older setups may expose local_apps. Never create a second app folder.
if (-not (Test-Path -LiteralPath (Join-Path $ConfigRoot 'packages/signs.yaml') -PathType Leaf)) {
    throw "Cannot access the existing park signs package under $ConfigRoot. Open the config share in Explorer first."
}
$ConfigRoot = (Resolve-Path -LiteralPath $ConfigRoot).ProviderPath.TrimEnd('\','/')
if (-not $AppRoot) {
    $candidates = @('\\192.168.3.20\addons\msb_sign_bridge',
                    '\\192.168.3.20\local_apps\msb_sign_bridge',
                    '\\192.168.3.20\addons\local\msb_sign_bridge')
    $found = @($candidates | Where-Object { Test-Path -LiteralPath (Join-Path $_ 'Dockerfile') -PathType Leaf })
    if ($found.Count -ne 1) {
        throw 'Could not uniquely find the existing local bridge app. Run again with -AppRoot <existing SMB folder containing Dockerfile, bridge.py, engine.py, config.yaml>.'
    }
    $AppRoot = $found[0]
}
$AppRoot = (Resolve-Path -LiteralPath $AppRoot).ProviderPath.TrimEnd('\','/')
Write-Host "MSB Signs $Release | config: $ConfigRoot | app: $AppRoot"

if ($PSCmdlet.ParameterSetName -eq 'Restore') {
    Confirm-Maintenance 'RESTORE'
    Restore-Backup $Restore
    return
}

$branch = & git -C $Repo branch --show-current
if ($LASTEXITCODE -ne 0 -or $branch -ne 'main') { throw 'Run from the existing MSB-Show-Controls main checkout.' }
$commit = & git -C $Repo log -1 '--format=%h'
if ($LASTEXITCODE -ne 0) { throw 'Cannot identify checkout revision.' }
Write-Host "Checkout: main $commit"
$dockerHash = Get-TextHash (Read-Bytes (Join-Path $AppRoot 'Dockerfile'))
if ($dockerHash -ne '714983d02abb2b6f971b30b697084cd8f297527864831350f0056c5e2eacb5d8') {
    throw 'Live app Dockerfile differs from the reviewed release. Review before installing.'
}

$plan = @()
foreach ($f in $Files) {
    $source = Read-Bytes (Join-Path $Repo $f.Source)
    if ((Get-TextHash $source) -ne $f.New) { throw "Source is not the reviewed 0.3.4 file: $($f.Source). Pull GitHub main first." }
    $path = Get-Destination $f
    $old = Read-Bytes $path
    $oldText = Get-TextHash $old
    if ($oldText -notin @($f.Old) -and $oldText -ne $f.New) {
        throw "Live file differs from both reviewed versions: $path. Nothing changed; reconcile first."
    }
    $change = $oldText -ne $f.New
    # Preserve an already current file even if its line endings differ.
    $desired = if ($change) { $source } else { $old }
    $plan += [pscustomobject]@{ Name=$f.Name; Path=$path; Old=$old; New=[byte[]]$desired;
        Original=(Get-ByteHash $old); Installed=(Get-ByteHash ([byte[]]$desired)); Change=$change }
    $label = if ($change) { 'UPDATE ' } else { 'CURRENT' }
    Write-Host "$label $path"
}
if (@($plan | Where-Object Change).Count -eq 0) {
    Write-Host 'All four source files are already current. Verify active HA package and running bridge version separately.'
    return
}
if (-not $Apply) {
    Write-Host 'Preview complete. No park files changed. Run with -Apply when ready.'
    return
}

$appChanges = @($plan | Where-Object { $_.Change -and $_.Name -ne 'signs.yaml' }).Count -gt 0
Confirm-Maintenance 'INSTALL' $appChanges
# Store original bytes in a dated local backup, outside the active HA directories.
$backup = Join-Path $BackupRoot ('MSB-Signs-before-' + (Get-Date -Format 'yyyyMMdd-HHmmss-fff'))
if (Test-Path -LiteralPath $backup) { throw "Backup directory already exists: $backup" }
[void](New-Item -ItemType Directory -Path $backup -Force)
foreach ($item in $plan) {
    $path = Join-Path $backup $item.Name
    [System.IO.File]::WriteAllBytes($path, $item.Old)
    if ((Get-ByteHash (Read-Bytes $path)) -ne $item.Original) { throw "Backup verification failed: $path" }
}
$manifest = [ordered]@{ Release=$Release; ConfigRoot=$ConfigRoot; AppRoot=$AppRoot; Commit=$commit;
    Files=@($plan | Select-Object -Property @('Name','Original','Installed')) }
[System.IO.File]::WriteAllText((Join-Path $backup 'manifest.json'), ($manifest | ConvertTo-Json -Depth 5), $Utf8)
Write-Host "Backup: $backup" -ForegroundColor Green

try {
    foreach ($item in $plan) {
        if ((Get-ByteHash (Read-Bytes $item.Path)) -ne $item.Original) { throw "Live file changed after preview: $($item.Path)" }
    }
    foreach ($item in $plan | Where-Object Change) {
        Set-CheckedFile $item.Path $item.Original $item.New
        Write-Host "Installed and verified $($item.Path)"
    }
    foreach ($item in $plan) {
        if ((Get-ByteHash (Read-Bytes $item.Path)) -ne $item.Installed) { throw "Final readback failed: $($item.Path)" }
    }
    Write-Host ''
    Write-Host 'In Home Assistant run Developer Tools > YAML > Check configuration NOW.' -ForegroundColor Yellow
    Write-Host 'Do not restart yet. If validation fails, this script will restore the original files.'
    if ((Read-Host 'Type PASSED only after HA reports a successful configuration check') -cne 'PASSED') {
        throw 'HA configuration check was not confirmed.'
    }
} catch {
    $failure = $_
    Write-Warning "Installation interrupted: $failure"
    try { Restore-Backup $backup }
    catch { Write-Warning "Automatic rollback incomplete: $_. Preserve backup $backup and keep overlays disabled." }
    throw $failure
}

Write-Host ''
Write-Host 'Files installed and verified; HA configuration check confirmed by operator.' -ForegroundColor Green
if ($appChanges) {
    Write-Host '1. Reload affected HA configuration or restart Core in the approved maintenance window.'
    Write-Host '2. Open Settings > Apps > Install app (the App Store). In the STORE menu choose Check for updates; refresh the page.'
    Write-Host '   Return to the EXISTING MSB Sign Bridge and select Update to 0.3.4. Rebuild alone does not update its version. Do not uninstall.'
    Write-Host '   If the version is not discovered, open HA Terminal & SSH and run: ha store reload'
    Write-Host "   Verify: ha apps info local_msb_sign_bridge | grep -E '^(version|version_latest|update_available|state):'"
    Write-Host '   When version_latest is 0.3.4 and update_available is true, update in the UI or run: ha apps update local_msb_sign_bridge'
    Write-Host '   No further Core restart is required for the app update. Start the app if stopped.'
} else {
    Write-Host 'Only signs.yaml changed. Reload Automations in Developer Tools > YAML.'
    Write-Host 'No Core restart, app rebuild or app store refresh needed. Leave the existing 0.3.4 bridge running.'
}
Write-Host '3. Confirm sensor.msb_signs_version = 0.3.4, Connected, Controls Fresh, and no bridge errors.'
Write-Host '4. Confirm closure Dec 24 (5 AM to 10 PM sign rotation), final day Dec 31, normal show start 5 PM and the existing verified food sensor.'
Write-Host '5. Turn Sign Overlays Enabled back ON only when ready. Verify the physical displays during their normal scheduled window.'
Write-Host 'No helper initialization, calendar changes, firmware updates, or extra apps are required.'
Write-Host "Rollback: powershell -NoProfile -ExecutionPolicy Bypass -File `"$PSCommandPath`" -Restore `"$backup`" -ConfigRoot `"$ConfigRoot`" -AppRoot `"$AppRoot`""
