# Camera clocks relative to park Home Assistant

GAL • 2026-12-18 • 3.0.0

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
For a deployed tab with missing server references, rerun the installer.
It reconnects only the two known registry readers with blank or dangling
links to the single existing HA add-on server. It preserves all other fields.
The installer stops on ambiguous connections or a different selected server.
Changes that exist only in an editor session are invisible to the installer.
If there are unsaved edits, preserve them before refreshing the editor.
A successful readback confirms the saved configuration. Check both node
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

Every run reads enabled camera entities from the two HA registries and groups
them by HA device ID. Unavailable entities remain eligible. Disabled entities
and unregistered streams are outside scope. Separate HA device IDs remain
separate. An NVR appears only if represented by an eligible camera entity.
An NVR channel measures the responding endpoint, which may be the recorder.
The ESP32 counters are separate from the cameras.

The flow accepts private IPv4 HTTP configuration URLs for ONVIF and Reolink.
It tries the registered ONVIF port and common HTTP ONVIF ports 80 and 8000,
without credentials or redirects. It stops on an authentication refusal.
NO ONVIF ADDRESS includes HTTPS-only URLs, hostnames, missing device links
and unsupported integrations. Add or correct the ONVIF integration in HA
where appropriate. Never enter camera passwords in this flow.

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

- 2026-12-18 • Added in-place repair and regression tests for missing HA API server links.
- 2026-12-18 • Added the browser-login PowerShell installer, preview, backup and verification.
- 2026-12-18 • 3.0.0 • Moved camera audit to HAOS Node-RED, refreshed the
  inventory from HA on demand, and separated LOR timing from camera checks.
