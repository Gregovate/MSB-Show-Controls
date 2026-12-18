# Camera clocks relative to park Home Assistant

GAL • 2026-12-18 • 3.2.0

The park Home Assistant OS Node-RED app runs this manual check. It shares the
HA host clock. The Show PC can be off. Compare its Windows clock separately
when investigating the Light-O-Rama player or control panel.

## Install once

Run from the Show Controls checkout in Windows PowerShell on a computer with
browser access to park HA. Save any pending Node-RED editor changes first.

```powershell
# GAL | Install on the park HAOS Node-RED app via Home Assistant login.
powershell -NoProfile -ExecutionPolicy Bypass -File .\tools\Install-CameraClockAudit.ps1
```

Append `-Preview` to check access and inspect the plan without deploying.
Use the park administrator login in the browser. The installer uses the same
browser login helper as the audit dashboard installer and requires Python
and websocket-client. It selects the existing HA add-on connection, saves
a private flow snapshot under `%USERPROFILE%\MSB-Backups`, adds the tracked
[camera-clock-audit.json](camera-clock-audit.json) with a revision check,
and verifies the live flows. The snapshot excludes credential secrets and
does not replace a full HA backup. A second run leaves matching flows alone.
Rerun the same installer to upgrade 3.0.0 in place. It checks the old
inventory function against the released source before replacing that code.
Local function edits stop the upgrade. Existing positions and wires are kept.
It also reconnects the two known registry readers with blank or dangling
links to the single existing HA add-on server. It preserves all other fields.
The installer stops on ambiguous connections or a different selected server.
Changes that exist only in an editor session are invisible to the installer.
If there are unsaved edits, preserve them before refreshing the editor.
A successful readback confirms the saved configuration. Check all API node
properties in the editor if validation warnings persist. It requests a modified-flows deployment only.

Refresh the Node-RED editor after installation. Click **Audit now** once.
Watch Debug for the summary and the saved file path. Allow about a minute.
Verify the Front Entrance and Car Counter rows against the camera names.
Confirm that streams with the same HA device ID appear together.
Check any missing devices in HA before using the report as evidence.

After installation, no PC launcher, inventory CSV, inbound HTTP endpoint, manual token, or
clock changes are required. If installed, the earlier standalone MSB Clock
Audit endpoint tab is unnecessary for this flow. Retire it only after checking
for other users. To roll back, remove the MSB Camera Clock Audit tab and
deploy modified flows. Saved reports stay in /share/msb-clock-audit/.

## Inventory and interpretation

Each run groups enabled camera entities by HA device, then combines records
with the same private IPv4 address for a single clock measurement. Device
IDs and entities stay in the local CSV. This groups endpoints, not
physical channels. Camera streams behind a recorder can share its clock.
Separate unaddressed devices stay separate. Registered enabled recorder
models starting with NVR and a digit, space or hyphen are included even
without a camera entity. Unregistered equipment cannot be inferred.
ESP32 counters are separate from cameras.

The flow reads the host from HTTP and HTTPS management URLs. Time queries
use credential-free ONVIF HTTP on the registered ONVIF HTTP port or ports
80 and 8000. It does not send requests to a management HTTPS port. No
redirects, discovery or logins. For missing HA configuration URLs, hostname
URLs or unsupported integrations, check the HA device and its ONVIF entry.
An unresolved address does not establish that a camera is offline.

Each timestamped CSV records device minus HA UTC. Positive is ahead.
For five successful samples the interval accounts for the request duration
and whole-second truncation or rounding. WITHIN 1s means the entire estimated
range fits. FAST or SLOW means the range falls outside. BORDERLINE crosses
a boundary. LIMITED, INCONSISTENT and unreadable clocks need investigation.
Assumes fresh readings and stable clocks. This does not measure video delay,
MQTT delivery, or HA automation execution time. Keep reports private.
Older Windows reports used a different reference.

## Validation and revision history

Run `node test.cjs` here. Tested offline with simulated registry data and
clock replies. Verify live registry access and addressing after deployment.

- 2026-12-18 • 3.1.0 • Combine shared addresses, support HTTPS management URLs and report unresolved addresses. Upgrade existing tabs in place.

- 2026-12-18 • Added in-place repair and regression tests for missing HA API server links.
- 2026-12-18 • Added the browser-login PowerShell installer, preview, backup and verification.
- 2026-12-18 • 3.0.0 • Moved camera audit to HAOS Node-RED, refreshed the
  inventory from HA on demand, and separated LOR timing from camera checks.

## Overview · Clock Health with dashboard button

From the repository root, save outstanding editor changes and run

```powershell
.\tools\Install-CameraClockAudit.ps1 -ClockHealth
```

Use -Preview for a dry run. Browser approval covers the flow and the optional
Overview tab. The installer backs up each changed component in MSB-Backups.
If the flow succeeds but the view fails, resolve the reported conflict and
rerun. For rollback remove only the added view and restore only this audit
tab from the matching snapshot, preserving later edits elsewhere.

Refresh /lovelace/clock-health and tap **Check cameras and system clocks**. The installer
creates input_button.msb_check_camera_clocks through HA browser authorization.
No restart is required for the button. Node-RED ignores repeat presses while
the check runs. After three minutes without a report, the dashboard offers
a retry. The original Node-RED inject remains available for diagnostics.
During rollback, remove the new helper only if unused elsewhere.
The third API node posts sensor.msb_camera_clock_health to HA after each
manual run. This is a temporary state. Run again after HA restarts.
If the view remains empty check Node-RED errors and HA Developer Tools
for the sensor. CSV output remains independent. Expected inventory is
16 cameras and 36 streams. NTP settings are a reference for configuring
clients manually. No time source, device setting or schedule changes.

### Counter clocks after flashing

Copy `ha/packages/counter_clocks.yaml` to `/config/packages/counter_clocks.yaml`
on park HA. Check the configuration and restart HA outside show hours.
Run the PowerShell installer above with -ClockHealth. It can also upgrade
the unedited 3.2.0 view in place. Tap Check cameras and system clocks again after HA restarts.

Check sensor.msb_car_counter_time_status and sensor.msb_gate_counter_time_status
in Developer Tools. Each shows the last firmware health and the original JSON
attributes. Compare system time with park time before relying on a retained
report. Firmware 2026.12.18.3 publishes every 30 seconds. Sensors expire after 120 seconds. The view also checks the Wisconsin system timestamp against park HA to flag old retained data or an incorrect clock. Use the linked device pages to change time servers. These subscriptions send no commands.

## Vehicle recording clocks · firmware 2026.12.18.6

For an existing Clock Health installation with the counter MQTT package, run
`powershell -NoProfile -ExecutionPolicy Bypass -File .\tools\Install-CameraClockAudit.ps1 -ViewOnly`.
The first card updates independently from the manual audit. Each firmware
report supplies the RTC offset and uncertainty only while the measurement
is fresh. At each render the dashboard also requires the report to be under
60 seconds old by park time, allowing up to two seconds of clock lead.
The regular MQTT period is 30 seconds. Updates follow entity changes and
Home Assistant minute ticks.

Both RTCs must be Aligned and using the same confirmed active NTP server.
The absolute offset difference plus both uncertainties must be strictly
below 1000 ms. Missing evidence yields UNVERIFIED. A FAIL means the bound
does not meet the requirement. The actual difference could be smaller.
Last adjustment and correction are historical, independent of the test.

## Manual clock check · GAL 2026-12-18

The legacy RTC estimate below remains in the diagnostic CSV. The dashboard
excludes it and the legacy aggregate from the recording clock decision.

Run the installer with -ClockHealth to upgrade both the existing audit and
Overview. Use Check cameras and system clocks. Allow the previous pass to finish first.

After ONVIF, the flow issues 12 sequential read-only GET /timeStatus requests
per counter, spaced about 91 ms apart. Each CSV now includes four extra rows
for two RTCs and two system clocks, alongside the 16 camera rows. Use the device
ID and row name to distinguish clocks sharing an address. MQTT remains separate.

BeamCapture countEventTime reads the hardware RTC. TrafficJournal records its
whole-second epoch. The firmware adjusts the system clock separately. For an
RTC stamp T and sample age A, the estimated offset window is T+A minus receive
time through T+A+2 seconds minus send time. Both fields truncate to seconds.
The estimate assumes a steady clock and negligible RTC read latency. Repeated
cached RTC readings may leave a wide range. Age 15 s or greater, invalid
timestamps, ambiguous local DST hours and inconsistent data do not qualify.

For ranges [L1,H1] and [L2,H2], the difference is [L1-H2,H1-L2]. A positive
Car minus Gate makes a departure minus arrival duration too short by that
clock difference if it persists. A snapshot cannot establish historical drift,
event capture delay or vehicle identity. The one-second threshold is diagnostic.
Never correct recorded data based on this estimate.
