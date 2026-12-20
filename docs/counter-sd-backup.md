# Current-season counter SD backups

Home Assistant keeps a separate ZIP for each park counter under
`/config/msb-traffic-backups/season-files/CarCounter/` and
`/config/msb-traffic-backups/season-files/GateCounter/`. The date identifies the show night that just closed. The manual tool names manual captures with the local date and time.

The backup selects the active production folder reported by the device. It copies the files directly in that folder, including the passage CSV, hourly data, both summary reports, daily and season totals, count checkpoints and closed nights. It also copies the root operating settings and recording calendar and reads the single production card marker identified by the firmware. The controller checks that marker when accepting a replacement SD. The worker never lists TrafficJournal, prior years, test seasons, system folders or web assets. An open storage incident can require separate journal evidence. Keep the original failing card.

Each file is streamed once per capture, including passage logs longer than 20,000 records. The worker checks device identity, listed sizes, start/end listings and count status, then reads the ZIP back against its SHA-256 manifest on the backup computer. A vehicle or a changed file during the copy can cause a retry. Verified older dates survive a failed run. This is a backup of production data; a controller's internal flash and firmware are separate. A physical restore or season correction is a separate operator action.

## Install on park Home Assistant

From the supplied bundle or this branch on the park laptop, run:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\tools\Install-CounterSDBackup.ps1
```

The installer uses the existing park configuration share at `\\192.168.3.20\config`. It verifies the copied integration and package. In Home Assistant, open Developer tools → YAML → Check configuration. After it passes, restart Home Assistant when convenient. The park configuration includes packages from `/config/packages`. The automation appears as **Traffic - Back up both counter SD cards**. Previously installed bucket-row backups continue independently.

At 12:45 a.m. park time HA reads Car and Gate in turn. At 2:45 a.m. and 5:15 a.m. it retries a missing or invalid ZIP for either counter. A verified ZIP for that night is checked locally. Restarting HA within the window also runs the check. At 6:05 a.m. and on daytime startup HA checks only its own copies. A failure raises a separate persistent notification naming the device and reason. A verified snapshot for that device clears its warning. The automation runs on the park HA host with the laptop shut down. A January 1 run requires the closed season still be available as the active production season; a year mismatch raises a warning. The job keeps dated copies on HA; include the backup directory when moving HA backups off the host.

## Manual capture from the Show PC

From the same folder, select one device, or use Both. The file manager shares its selected directory with other clients; close its browser tab while collecting. Each ZIP is written on HA under `\\192.168.3.20\config\msb-traffic-backups\manual` by default, and its full path is printed.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\tools\Backup-CounterSD.ps1 -Counter Gate
powershell -NoProfile -ExecutionPolicy Bypass -File .\tools\Backup-CounterSD.ps1 -Counter Car
```

For a Gate season correction, capture and review the current production files first. The Gate incident record governs that correction. The backup scripts issue file reads only.

## Trip analysis from the Show PC

Run from the Show Controls checkout with Python 3.10+ and the HA config share available.
No Downloads folder or laptop is required for new captures or reports.

```powershell
python .\tools\measure_counter_trips.py 2026-12-19
```

For one-time migration on the laptop, append `--import-manual` to copy the latest manual ZIP for each counter on that date from LocalAppData\MSB-Recovery. Verify both destination paths before cleaning up any original. This never deletes the originals. A conflicting or incomplete destination stops the import. Inspect it before retrying.

The tool prefers a complete nightly pair, otherwise a complete manual pair. It checks manifests and writes pairs.csv and summary.csv under the HA backup root in analysis\YEAR\Trips-YYYY-MM-DD. Rerunning replaces those reports. Pairing by daily ordinal assumes approximate FIFO. Missing sequence numbers remain gaps. Staff, reordered vehicles and unmatched events can bias estimates. Offset columns test sensitivity only.

To use a dedicated Show PC data directory instead, supply the absolute backup root to Python with `--root` and its manual subdirectory to Backup-CounterSD.ps1 with `-Destination`. The HA nightly job remains on HA.

## Move the complete legacy laptop recovery folder

Close any active recovery tools. From the Windows laptop checkout run
`python .\tools\move_msb_recovery.py --move`. Omit `--move` for copy only.
This preserves the relative paths under `msb-traffic-backups/historical-recovery`
on HA. Standard timestamped Car and Gate manual ZIPs also go under `manual`
for analysis. Existing files must match. SHA-256 verification covers the
entire source set before cleanup, with an additional check per deletion.
A locked file or share failure can interrupt cleanup. Resolve that issue
and rerun for remaining files. No changes are made to Downloads or Git bundles.
