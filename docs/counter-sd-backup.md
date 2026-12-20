# Show PC traffic backups for 2026

Use [Seasonal Files / 2026 / Traffic](https://drive.google.com/drive/folders/1N5QJDqoFyrmMejB6VW17yJMGc2WYUmrP).
The Show PC uses `G:\Sesonal Files\yyyy\Traffic`. The installer also recognizes Seasonal Files directly on G: or under Shared drives. It requires exactly one existing year folder. Only Traffic and its contents are created. Keep the Windows user signed in with Drive running and the PC awake. The task uses that user's interactive session. Check shared-drive access before placing private recovery files here. No change to HA's own backup settings is required.

## Cutover from HA

1. Wait for the laptop transfer to finish. Open PowerShell on the Show PC with the Google Drive account active. Confirm the folder above is accessible, the PC uses Central time and Python 3.10+ is installed. Use the Show Controls checkout on main.
2. Run `powershell -NoProfile -ExecutionPolicy Bypass -File .\tools\Install-CounterSDBackup.ps1 -Mode Install`. The task checks both counters. The installer copies the legacy traffic tree from the HA config share, verifies SHA-256 hashes, then renames the two known legacy backup packages to .yaml.disabled. Customized packages stop retirement. The old jobs may still run until HA restarts. Inspect backup.log for errors.
3. Run `ha core check` in the HA terminal. If successful, restart HA Core during downtime. Confirm both legacy backup automations are gone. Wait for Drive sync to complete with no errors. Confirm the historical-recovery and manual folders in the Drive web interface. If sync fails, retain the HA originals.
4. Run `powershell -NoProfile -ExecutionPolicy Bypass -File .\tools\Install-CounterSDBackup.ps1 -Mode MoveFromHA` only after confirming sync. The cleanup verifies all copies again and removes only matching originals under the legacy traffic tree. New or changed content must be copied and synced before removal. No unrelated HA files are removed. Prior HA backup archives are untouched.

## Routine operation

Task Scheduler runs MSB - Show PC traffic backups. Bucket reports begin at 12:15 AM. Counter ZIPs begin at 12:45 AM for the preceding show date. Further checks run at 2:45, 3:15, 5:15 and 5:45 AM. Existing valid ZIPs are reused. The 6:05 AM check reads ZIPs only. Logon also triggers a check. Check the task result and backup.log with the installer in Check mode. Failure reporting now uses the scheduled task and BACKUP-FAILED.txt instead of HA notifications. If G: is disconnected, check Task Scheduler directly. The job requires the Show PC online. Create each year folder before the season. January 1 collects December 31 in the previous year. The legacy migration specifically targets 2026.

Run `powershell -NoProfile -ExecutionPolicy Bypass -File .\tools\Backup-CounterSD.ps1 -Counter Both` for a separate manual capture. Close the counter file managers first. Run `python .\tools\measure_counter_trips.py 2026-12-19` for offline FIFO estimates. The analysis prefers paired nightly ZIPs and otherwise reads paired manual captures. Missing ordinals remain gaps. Volunteer traffic and reordering can shift pairs.

Each archive includes current production season files, settings, calendar and the production card marker. It excludes firmware and the full journal. Preserve original failing media. Google Drive sync can propagate deletions. Keep an independent recovery copy where required.

## Transfer progress and sleep

The Show PC migration requests Windows idle sleep protection during the transfer. Keep power connected and the lid open. Progress is per phase, with periodic updates during slow operations. A stalled count does not confirm failure. The archive can contain many years of records. Preserve the original folder tree and dates in filenames. The 2026 folder identifies this migration batch.

To watch a previously started migration, run `python tools/traffic_progress.py` in another terminal on the same PC. It holds an idle sleep request while the original transfer process runs. Changes in read/write totals show process activity only. Verify success in the original terminal. Do not start a second copy concurrently.

### Starting from an existing Show PC SSH session

Use the account signed into the Drive desktop session. From the updated Show Controls checkout run
`powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\tools\Start-ShowPCTraffic.ps1`.
This registers a separate on-demand setup task, starts it in the interactive session and tails its local log.
The copy continues after SSH disconnects. Reconnect and append `-Status` to the same command to monitor it.
The setup job checks the prior show date for both manual and automatic archives. A missing ZIP is reported separately from transfer success.
Confirm the Google Drive web copies before the separate cleanup step. The setup task never removes the HA originals.
