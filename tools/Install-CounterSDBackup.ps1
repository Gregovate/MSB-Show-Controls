# Run from Windows PowerShell as the signed-in Drive user on the Show PC, in Central time.
[CmdletBinding()]
param([Parameter(Mandatory)][ValidateSet('Install','MoveFromHA','Check')][string]$Mode)
$ErrorActionPreference = 'Stop'
$settingsDir = Join-Path $env:LOCALAPPDATA 'MSB-Show-Controls'
$marker = Join-Path $settingsDir 'traffic-host.txt'
$name = 'MSB - Show PC traffic backups'
$worker = Join-Path $PSScriptRoot 'show_pc_traffic.py'
$python = Join-Path $env:USERPROFILE '.platformio\python3\python.exe'
if (!(Test-Path -LiteralPath $python)) { $python = (Get-Command python -ErrorAction Stop).Source }
if ((Get-TimeZone).Id -ne 'Central Standard Time') { throw 'Show PC must use US Central time.' }

function Invoke-TrafficWorker([string]$Command) {
    & $python $worker $Command
    if ($LASTEXITCODE -ne 0) { throw "Traffic worker failed: $Command" }
}

if ($Mode -eq 'Install') {
    New-Item -ItemType Directory -Force -Path $settingsDir | Out-Null
    if (!(Test-Path -LiteralPath $marker)) {
        Set-Content -LiteralPath $marker -Value $env:COMPUTERNAME -Encoding ASCII
    }
    $root = Invoke-TrafficWorker check
    Write-Host "Traffic storage: $root"
    # Drive for desktop mounts G: in the signed-in user's session.
    $user = [Security.Principal.WindowsIdentity]::GetCurrent().Name
    $principal = New-ScheduledTaskPrincipal -UserId $user -LogonType Interactive -RunLevel Limited
    $action = New-ScheduledTaskAction -Execute $python -Argument ('"' + $worker + '" nightly')
    $triggers = foreach ($at in '00:15','00:45','02:45','03:15','05:15','05:45','06:05') {
        New-ScheduledTaskTrigger -Daily -At ([datetime]::Today.Add([timespan]::Parse($at)))
    }
    $triggers += New-ScheduledTaskTrigger -AtLogOn -User $user
    $settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Minutes 25)
    Register-ScheduledTask -TaskName $name -Action $action -Trigger $triggers -Principal $principal -Settings $settings -Force | Out-Null
    # Probe the actual scheduler context before changing any HA files.
    $before = (Get-ScheduledTaskInfo -TaskName $name).LastRunTime
    $probe = Join-Path $settingsDir 'traffic-host.probe'
    Set-Content -LiteralPath $probe -Value 'check' -Encoding ASCII
    Start-ScheduledTask -TaskName $name
    $until = (Get-Date).AddMinutes(10)
    Write-Host "Checking scheduled task access to both counters. This can take up to 10 minutes."
    do {
        Start-Sleep -Seconds 2
        $info = Get-ScheduledTaskInfo -TaskName $name
        $state = (Get-ScheduledTask -TaskName $name).State
        if ((Get-Date) -gt $until) { throw 'Task check timed out. HA unchanged.' }
    } until ($info.LastRunTime -gt $before -and $state -eq 'Ready')
    # A successful probe checks both devices without requiring a previous archive.
    if (($info.LastTaskResult -ne 0) -or (Test-Path -LiteralPath $probe)) { throw "Task check failed. See $root\backup.log. HA unchanged." }
    Invoke-TrafficWorker copy-ha
    Invoke-TrafficWorker retire-ha
    Write-Host 'Copied and verified. Check HA configuration and restart HA Core before MoveFromHA.'
} elseif ($Mode -eq 'MoveFromHA') {
    if ((Get-ScheduledTask -TaskName $name).State -ne 'Ready') { throw 'Check scheduled task first.' }
    if ((Read-Host 'Confirm HA restarted and Google Drive sync verified. Type SYNCED') -cne 'SYNCED') { throw 'HA files retained.' }
    Invoke-TrafficWorker move-ha
} else {
    $root = Invoke-TrafficWorker check
    Get-ScheduledTaskInfo -TaskName $name
    Get-Content -LiteralPath "$root\backup.log" -Tail 16
}
