# Camera stream comparison

Run this test from a park administrator workstation before migrating any
production card. The temporary dashboard is admin-only and hidden from the
sidebar. It uses the existing WebRTC card. The Show PC is not required.

## Install and open

From the Show Controls checkout containing this revision, run in PowerShell.

```powershell
# GAL | Browser login, entity check, create and verify the temporary dashboard.
powershell -NoProfile -ExecutionPolicy Bypass -File .\tools\Install-CameraComparison.ps1
```

Use the park administrator login. The installer opens the North view and
prints its local URL. Append `-Preview` to check availability without writing.
A missing or unavailable source stops installation. The script refuses to
overwrite a dashboard at the same path. For an interrupted install, inspect
the comparison in Settings > Dashboards before retrying.

## Field checks

Use landscape mode. Select North, South and Stars in turn. The left feed is
the current ONVIF entity. The right feed is Reolink Fluent. Both cards request
WebRTC video only and start muted. This tests the two entities under matching
settings. Existing production cards may use automatic transport selection.

| Check | Record for each camera |
| --- | --- |
| Moving traffic | Which side shows the same vehicle crossing a fixed point first |
| Continuity | Freezes, blank frames or buffering over one minute |
| Reconnect | Both streams return after switching away and back |
| Audio | Neither side plays sound |
| Image | Detail is sufficient to identify traffic and direction |

A shared camera overlay cannot establish absolute delay relative to HA.
If no movement occurs, leave the timing comparison open. If WebRTC fails on
both sides, check the local network and card before attributing it to Reolink.
Keep production cards and both integrations until stream quality and other
automation, recording and dashboard dependencies have been verified.

## Remove the trial

Run the same command with `-Remove` to back up and remove only the exact
unchanged trial. The backup is saved under the Windows user's MSB-Backups
folder. Production dashboard configurations are never saved by this installer.

## Revision history

- 2026-12-18 GAL v1.0.0. Added the three isolated video-only comparisons,
  browser-login installer, readback verification, preview and guarded removal.
