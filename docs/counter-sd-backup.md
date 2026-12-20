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

## Historical seasons preserved December 20, 2026

Each year has Traffic/season-archive/CarCounter and GateCounter in Seasonal Files.
The historical-exports ZIPs preserve file bytes and include a SHA-256 manifest with
source paths. These are collections of recovered exports. They are not full card
images. Both recovered Gate ZIPs are preserved independently under their original
names. All six ZIPs were downloaded from Drive, byte-compared and CRC checked.

| Season | Data available | Coverage caveats |
| --- | --- | --- |
| 2024 | Entry, Gate, hourly and summary files from Show Stats, plus GC2024.zip from the December 4 Gate evidence | EnterLog reaches December 31. Both available GateLog copies finish their 2024 observations on December 28. The ZIP also contains 2025 events. |
| 2025 | TrafficCounters original, edited, raw and cleaned logs, Car summaries, and Gate reports and logs from the December 4 snapshot, plus GC2025.zip | GC2025.zip ends November 28. Separate EnterLog and ExitLog exports contain December 31 records and January spillover. |
| 2026 | December 19 manual and nightly Car and Gate archives in the current season folders | Treat the December 18 clock update as a measurement change. Check clock health for each interval. |

On the Show PC, close both counter file managers, avoid simultaneous backups and run
`python .\tools\archive_counter_seasons.py`. It checks each card root, its CC or GC
directory and immediate 2024 and 2025 folders. It restores the active directory
and makes no SD content changes. It preserves same-name variants separately.
Review unclassified names, pre-show snapshots and missing archives before cleanup.
A verified ZIP only establishes readable copied data. Check contents for completeness
and confirm cloud sync before any deletion.

Keep prior-year timestamps unchanged. Parse both month/day/year and ISO-style dates.
Do not combine overlapping raw and cleaned logs as independent events. Compare daily
and hourly totals, headway within each counter and counts by interval first. Assess
offset, drift, duplicate times, timestamp precision, missing records and daily resets
before comparing FIFO travel estimates across devices or seasons.

### Follow-up for missing Car archives

With both SD file managers closed and no concurrent backup, run
`python .\tools\recover_counter_history.py` on the Show PC. This preserves
direct files in the 2024/2025 CC and GC directories as separate ZIPs with
SHA256SUMS under each season's Traffic/season-archive. Subfolders are
reported and skipped. The undated-by-season CC261123.zip stays intact under
2026/Traffic/historical-recovery/CarCounter pending review. The report shows
date strings found in CSVs and lists nested ZIPs without extracting them.
These dates may include non-event fields. No SD files are removed.

### December 2026 SD root cleanup

Run outside the show with both counter file managers closed and no other jobs
accessing the SD cards. The firmware shares its current folder across clients.
Preview with `python .\tools\cleanup_counter_zips.py`. Adding `--apply` repeats
verification and removes only root CC261123.zip, GC2024.zip and GC2025.zip.
Each must match its archived G: copy and independently verified cloud SHA-256.
A failure can leave a partial cleanup. Inspect and preview again before retrying.

### Test data boundary

Exclude both 2026-TEST trees from all production counts, travel time analysis
and production backups. They hold initial journal tests. Firmware 2026.12.18.6
renames the test folder during cutover. Once production is active the transition
routine returns immediately. Card validation reads the session marker from
the active 2026/TrafficJournal folder. The Dec 20 inventory reported production
floors of 15 for Car and 34 for Gate. The marker itself is not a vehicle.

The archive worker can still look for retained pre-cutover sequences in -TEST.
The inventory does not establish whether any remain in flash. Treat test
folders as separate offline cleanup candidates after checking retained records.
The web file manager protects these paths and prior years. Preserve root logs,
archive folders, settings, checkpoints, closed counts and active season data.
