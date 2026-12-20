# Run in PowerShell on the Show PC, including an existing SSH session.
[CmdletBinding()]
param([switch]$Status, [switch]$DesktopWorker)
$ErrorActionPreference = 'Stop'
$name = 'MSB - Traffic setup'
$base = Join-Path $env:LOCALAPPDATA 'MSB-Show-Controls'
$log = Join-Path $base 'traffic-setup.log'
$user = [Security.Principal.WindowsIdentity]::GetCurrent().Name
$installer = Join-Path $PSScriptRoot 'Install-CounterSDBackup.ps1'

# Only the interactive user can reliably access a Drive for desktop mount.
if ($DesktopWorker) {
    try {
        & $installer -Mode Install *>&1 | ForEach-Object {
            Add-Content -LiteralPath $log -Encoding Unicode -Value "$_"
        }
        Add-Content -LiteralPath $log -Encoding Unicode -Value 'SETUP VERIFIED. HA originals retained.'
        exit 0
    } catch {
        Add-Content -LiteralPath $log -Encoding Unicode -Value ($_ | Out-String)
        exit 1
    }
}

function Watch-Setup {
    $last = ''
    $seen = Get-Date
    do {
        $task = Get-ScheduledTask -TaskName $name
        if (Test-Path -LiteralPath $log) {
            $line = Get-Content -LiteralPath $log -Tail 1
            if ($last -ne $line) {
                Write-Output $line
                $last = $line
                $seen = Get-Date
            } elseif (((Get-Date) - $seen).TotalSeconds -ge 20) {
                Write-Output "Task $($task.State), waiting for progress at $(Get-Date -Format T)"
                $seen = Get-Date
            }
        }
        if ($task.State -notin 'Running','Queued') { break }
        Start-Sleep -Seconds 5
    } while ($true)
    $info = Get-ScheduledTaskInfo -TaskName $name
    if (Test-Path -LiteralPath $log) { Get-Content -LiteralPath $log -Tail 18 }
    Write-Output "Setup exit code: $($info.LastTaskResult)"
    if ($info.LastTaskResult -ne 0 -or $last -notlike 'SETUP VERIFIED*') { throw 'Setup failed. Keep HA originals.' }
    $job = Get-ScheduledTask -TaskName 'MSB - Show PC traffic backups'
    $next = (Get-ScheduledTaskInfo -TaskName $job.TaskName).NextRunTime
    Write-Output "Nightly task: $($job.State) | $($job.Principal.UserId) | Next: $next"
}
if ($Status) { Watch-Setup; return }

Write-Output "Connected to $env:COMPUTERNAME as $user"
if (!(Get-Process -Name GoogleDriveFS -ErrorAction SilentlyContinue)) {
    throw 'Google Drive for desktop is not running on the Show PC.'
}
$existing = Get-ScheduledTask -TaskName $name -ErrorAction SilentlyContinue
if ($existing -and $existing.State -in 'Running','Queued') { throw 'Setup is active. Use -Status.' }
New-Item -ItemType Directory -Force -Path $base | Out-Null
$arguments = '-NoProfile -NonInteractive -WindowStyle Hidden -ExecutionPolicy Bypass -File "' + $PSCommandPath + '" -DesktopWorker'
$action = New-ScheduledTaskAction -Execute "$env:SystemRoot\System32\WindowsPowerShell\v1.0\powershell.exe" -Argument $arguments
$principal = New-ScheduledTaskPrincipal -UserId $user -LogonType Interactive -RunLevel Limited
$settings = New-ScheduledTaskSettingsSet -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Hours 12)
Register-ScheduledTask -TaskName $name -Principal $principal -Action $action -Settings $settings -Force | Out-Null
Set-Content -LiteralPath $log -Encoding Unicode -Value "Starting traffic setup"
$previous = (Get-ScheduledTaskInfo -TaskName $name).LastRunTime
Start-ScheduledTask -TaskName $name
$deadline = (Get-Date).AddSeconds(60)
while ((Get-ScheduledTaskInfo -TaskName $name).LastRunTime -le $previous) {
    if ((Get-Date) -gt $deadline) { throw 'Task did not start. Check the signed-in Show PC desktop account.' }
    Start-Sleep -Seconds 2
}
Write-Output "Setup started on $env:COMPUTERNAME. Log: $log"
Watch-Setup
