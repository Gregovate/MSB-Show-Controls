# Park Home Assistant install files

Pull the main branch on each computer before copying files. Run `git branch --show-current` and `git log -1 --oneline` to confirm both computers have the same revision.

| File or folder in this directory | Park HA destination |
| --- | --- |
| [Temporary camera comparison](dashboard/camera-comparison.md) | Run `tools/Install-CameraComparison.ps1` to compare ONVIF and Reolink Fluent in an isolated admin dashboard. |
| [Camera clock audit](node-red/camera-clock-audit/README.md) | Run `tools/Install-CameraClockAudit.ps1` for the park HAOS Node-RED app to compare camera clocks against HA using the live HA registries. |
| `automations.yaml` | `/config/automations.yaml` (complete park automation list) |
| `packages/signs.yaml` | `/config/packages/signs.yaml` |
| [`packages/audit_timing.yaml`](packages/audit_timing.yaml) | `/config/packages/audit_timing.yaml` (debug switch, passage event and accepted overlap) |
| [`dashboard/overview.yaml`](dashboard/overview.yaml) | Existing Overview dashboard raw configuration, including Car Count Audit |
| `packages/traffic_analytics.yaml` | `/config/packages/traffic_analytics.yaml` |
| `packages/sign2_queue_wait.yaml` | `/config/packages/sign2_queue_wait.yaml` |
| `dashboard/park-captain-kiosk.yaml` | Park Captain kiosk dashboard raw configuration (Cars in park includes Gate diagnostic) |
| [`dashboard/show-administration.yaml`](dashboard/show-administration.yaml) | Existing Show Administration dashboard → raw configuration editor (complete dashboard) |
| [`dashboard/volunteer-trailer-office.yaml`](dashboard/volunteer-trailer-office.yaml) | Volunteer trailer office tablet, landscape → existing dashboard raw configuration editor |
| `dashboard/signs-dashboard.yaml` | Existing Signs dashboard → raw configuration editor |
| [`www/msb-counter-timers.js`](www/msb-counter-timers.js) | [Install the timer cards](#counter-timer-cards) before using the updated Counts layouts |
| `www/msb-sign-message-grid.js` | `/config/www/msb-sign-message-grid.js` |
| `local_apps/msb_sign_bridge/` | Existing `/local_apps/msb_sign_bridge/` directory |

**Current sign release 0.3.4:** follow the [verified local app update procedure](../signs/UPGRADE.md#update-the-existing-local-app-verified-dec-23-2026). Use the App Store menu to discover a new version before selecting Update; Rebuild alone does not advance the installed version. The park SMB local app folder is `\\192.168.3.20\local_apps\msb_sign_bridge`.

**Already running bridge 0.3.1?** Follow the [warm-up update](../docs/warmup-extension.md) for the three files that changed. **Upgrading an older bridge?** Follow the [bridge and HA upgrade](../signs/UPGRADE.md).

For the November 25 occupancy change, copy `packages/traffic_analytics.yaml` to `/config/packages/traffic_analytics.yaml`, check the configuration and reload template entities or restart HA. Verify a numeric Gate reading and an unavailable input in the captain dashboard.

For the weather-closure override, merge the `msb_reset_days_running` automation from `ha/automations.yaml` into the park’s `/config/automations.yaml` and reload automations. If a local automation already publishes this command, replace that entry to keep one publisher.

Copy only the listed files required for the update. Keep the other park HA packages in place. Make configuration edits here and commit them. If an operator changes automation definitions directly in HA, bring the revised definitions back into this repository before the next deployment. Dashboard helper values such as tonight’s extension are live settings in HA.

The Car Counter supplies entrance data and the Gate Counter supplies exit data. Both consume HA operating settings and report what they applied. Follow the [two-way MQTT interface](../firmware-interface/expected_topics.md#follow-a-transaction-across-repositories) or go directly to the firmware MQTT contracts: [Car Counter](https://github.com/Gregovate/MSB-Car-Counter-2024/blob/main/docs/MQTT_Contract.md) · [Gate Counter](https://github.com/Gregovate/MSB-Gate-Counter-2025/blob/main/docs/MQTT_Contract.md).

[Three-repository main baseline and opening-night checks](../docs/friday-system-check.md).

### Live matrix previews (bridge 0.3.2)

Copy the updated signs package, bridge app files and existing JavaScript resource to their destinations above. Check the HA configuration and restart HA. Go to **Settings → Apps → Install app** to open the App Store. In the store’s top-right **⋮** menu choose **Check for updates**, then refresh the page. Under **Local apps**, open **MSB Sign Bridge**, update to **0.3.2**, and start it if stopped. Confirm `sensor.msb_signs_version` reads `0.3.2`. If the store still offers only 0.3.1, verify that the installed local source folder has `version: 0.3.2` in `config.yaml` immediately alongside `Dockerfile`, `bridge.py`, and `engine.py`. Check Supervisor logs for `msb_sign_bridge` if discovery still fails. Update the existing dashboard module URL to `/local/msb-sign-message-grid.js?v=10`, apply the two kiosk dashboards, and refresh both tablets.

During an HA overlay, Counts on the office tablet and Signs on the captain tablet show the two rendered 80 × 34 RGB frames. During a release they show “Light-O-Rama has control”. Confirm both signs during a normally scheduled rotation.

For the brighter laptop and tablet previews on an existing 0.3.2 installation, copy only the updated JavaScript resource, set its module URL to `/local/msb-sign-message-grid.js?v=10`, and reload the browser. The preview boosts low LED brightness values for readability while preserving pixel positions and RGB proportions.

### Overview cameras (GAL 2026-12-18)

The park uses Overview at `/lovelace` as its administration screen. Run `tools/Install-AdminCameras.ps1` from the park laptop with access to the HA config share. Sign in as admin. The installer validates the existing Cameras, Counts and Car Count Audit tabs, registers `/local/msb-vt-cameras.js`, backs up Overview under `~/MSB-Backups` before saving, and verifies the entire dashboard. Restore the saved JSON in the Overview raw editor if needed. No separate Show Administration dashboard is required.

Overview deliberately keeps its own higher-resolution stream selections. Cam to RA uses Clear on Overview and Fluent on the tablets. The installer matches known profiles to compare camera identity and preserves existing live cards, including their media settings. Two profiles for one camera in the same grid stop the update.

Refresh Overview → Cameras. Verify 12 traffic cameras with Cam to RA immediately before Igloo Volunteers, then Igloo LPR. Expand Volunteer Trailer - Security for Parking, Office and Common. Closing the card detaches those players. Dashboard layout alone does not restrict HA entity permissions. Neither tablet dashboard is a target.

### Shared traffic cameras (GAL 2026-12-18)

Run `tools/Install-TrafficViews.ps1` from the Windows checkout. Add `-Preview` for a read-only check. Authorize the park HA in the browser. The installer reports both live rosters and matches the 12 traffic feeds in the tracked order. It removes the dedicated trailer section, known VT and LPR cards from the traffic grid and exact repeats. It restores missing feeds from the other tablet or muted video-only defaults after checking HA. Unknown feeds, conflicting stream settings and other tab layout differences stop the update. Before writing, it saves both originals under `~/MSB-Backups`. Refresh both tablets and verify the same 12 feeds in the same order. For recovery, restore the affected dashboard object from the backup using its URL path as the key in the JSON file.

Keep both Cameras views identical when editing. The operator roster is curated independently of HA area labels. VT Office, VT Common and VT Parking stay in HA and the clock audit. Test with `python -m unittest discover -s tools -p test_traffic_views.py`.

### Volunteer Trailer Tablet (tablet-05)

Install [Kiosk Mode](https://github.com/NemesisRE/kiosk-mode) through HACS as a dashboard frontend resource. On the existing user-managed **Kiosk Dashboard**, open **Edit dashboard → ⋮ → Raw configuration editor**, apply the versioned volunteer trailer dashboard above, save, and refresh Fully on the tablet. Home Assistant ignores this configuration on automatically managed default dashboards.

Set Fully’s Start URL to `http://192.168.3.20:8123/kiosk-dashboard/show-control`. The dashboard rule matches the HA display name **Volunteer Trailer Tablet**. It removes the sidebar and global navigation controls while keeping the ShowData, cameras, and counts tabs. Review any Fully URL filtering against all three intended views.

On tablet-05, verify all three views, then check the left edge and Back navigation and repeat after a restart. Dashboard presentation settings leave the HA account’s permissions intact. If public use requires enforced denial of other dashboards or production controls, verify that separately before deployment.

### Park Captain Tablet (tablet-03)

Use a dedicated non-admin HA account with display name **Park Captain Tablet**. Apply `dashboard/park-captain-kiosk.yaml` to the existing **Park Captain Dashboard** through its raw configuration editor. On tablet-03, use the live URL copied from the captain dashboard’s show-control view as Fully’s Start URL. Reload and confirm the captain views and controls are accessible, the HA sidebar is hidden, and Back and a restart keep the tablet on the captain dashboard. The Kiosk Mode frontend resource used by tablet-05 serves both dashboards.

### Car Count Audit

The audit occupancy card shows **Occupancy unavailable** when the park balance cannot be validated. The badges show the last reported totals. Use `python .\tools\install_nightly_traffic.py --balance-only` from the Show Controls checkout to apply just that card, with backup and readback.

**Counter alarms.** From the park laptop, pull Show Controls `main` and run:

```powershell
Set-Location C:\MSB-GitHub\MSB-Show-Controls
git pull --ff-only origin main
if ($LASTEXITCODE -eq 0) { python .\tools\install_counter_alarms.py }
```

Authorize the installer in the laptop's default browser with your **park Home Assistant administrator account**. HA requires that permission for its configuration check. If that first check returns HTTP 401 or 403, sign in again at `http://192.168.3.20:8123` with the administrator account and rerun. The check takes place before phone selection and before the installer writes any files.

Choose Greg's phone from the registered Companion App actions. When the package changes, the installer backs up the previous file and validates the new file in HA before reloading. If that validation fails, it restores and verifies the original file. On success, it reloads input texts, saves the selected phone, reloads templates and automations, and verifies the running alarm monitor. Confirm the **MSB counter alarm test** arrives on the phone. A real warning appears on the audit view, both kiosks and in HA Notifications.

Both counters have a five-minute heartbeat alarm, including before opening. On a scheduled show day HA samples the displayed Gate exits in the minute before public opening plus the configured Gate offset. At 45 seconds into the reset minute HA raises an independent warning if it has no fresh evidence of zero. The notice includes the saved pre-reset value and latest reported exits. A dated Gate heartbeat reporting zero alongside a zero exit badge confirms the observation. A brief positive-to-zero badge transition during the reset minute also counts when bracketed by fresh Gate heartbeats, so a subsequent car may already have raised the count. When HA cannot witness a qualifying zero, including installation after the deadline, the warning says **unconfirmed**. Later traffic cannot prove what happened at opening. The ordinary heartbeat alarm clears on recovery; the opening warning survives later positive reports. Home Assistant reads MQTT only for these checks.

In Overview → Car Count Audit, **Entries** shows the Car Counter's live entry total and **Exits** shows the Gate Counter's live exit total. From this checkout on the park network, run `powershell -NoProfile -ExecutionPolicy Bypass -File .\tools\Install-NightlyTraffic.ps1 -BadgesOnly` to install just the two-badge row. The installer opens the HA login, backs up Overview before saving, and reads the dashboard back to verify it. Refresh the audit view afterward.

For the existing Overview audit view, pull `main` and run `powershell -NoProfile -ExecutionPolicy Bypass -File .\tools\Install-AuditWarningUpdate.ps1` from the repo root to remove the Gate comparison warning. It opens the park HA login in your browser, backs up Overview under your Windows user folder before saving, and verifies the dashboard after the update. Refresh Overview afterward. This dashboard-only update needs no HA restart.

Make dashboard and MQTT configuration changes in Show Controls. Include any new entities, their dashboard consumers, and installation steps in the same change. Identify existing live dependencies explicitly. Record a change as installed only after the operator verifies it on park HA. Firmware behavior and MQTT contracts belong in the respective Car and Gate repositories.

From an up-to-date Show Controls main checkout, install the tracked audit package with PowerShell:

```powershell
Copy-Item -LiteralPath .\ha\packages\audit_timing.yaml -Destination '\\192.168.3.20\config\packages\audit_timing.yaml' -Force -ErrorAction Stop
```

This package owns the MQTT definitions for `switch.car_passage_debug` and `sensor.car_last_passage`. The older Car firmware examples describe the same definitions. If either example was manually installed, reconcile its unique ID with this package so HA loads each definition once. The existing MQTT switch include directory requires no rename.

Check the HA configuration, then restart HA to load the MQTT entities. For an initial dashboard install, apply [overview.yaml](dashboard/overview.yaml) through Overview → Edit dashboard → Raw configuration editor. This file contains the full Overview. A package-only fix such as commit `5dcfc33` requires no dashboard edit if the audit view is already current.

The park traffic column uses [traffic_analytics.yaml](packages/traffic_analytics.yaml). The optional Sign 2 estimate uses [sign2_queue_wait.yaml](packages/sign2_queue_wait.yaml). Compare any live hotfixes before updating those separate packages.

Verify the switch appears beneath the entrance camera controls and stays on after the counter acknowledges it. On the next counted entrance, check the live entry increment and all three timings under the camera. A configuration check or Git pull alone does not verify a physical passage.

### Sensor and switch identities

Assign a stable `unique_id` to each packaged MQTT, template or platform sensor, binary sensor and switch. Preserve that value across edits and moves. Verify existing device entities and live entity IDs before adding a second definition for the same signal. Dashboard references must follow the installed entity registry, including the confirmed Car and Gate status IDs ending in `_2`.

Run `python -m unittest discover -s signs/tests -p test_ha_entity_ids.py` from the repository root to check the package definitions for missing or repeated IDs.

### Apply an entrance season total

In Show Administration or the Overview Counts view, Show Time Setup is blue and Admin / Danger Zone is red. The number field stages an absolute entrance season total. Enable Allow Calendar Reset to reveal **Apply entrance season total**, check the staged and reported numbers, then confirm Apply. The existing automation validates the enable switch and the whole-number range, and sends the current local timestamp with a non-retained Car Counter correction. Check the reported entrance season total after a real correction. Disable Allow Calendar Reset when finished. The other calendar overrides keep their existing behavior.

From the Show Controls repository on the operator PC, install the updated rule by its existing HA automation ID. The installer backs up the live file and replaces only that rule.

```powershell
git pull --ff-only origin main
if ($LASTEXITCODE -eq 0) {
    python .\tools\install_enter_show_total.py '\\192.168.3.20\config\automations.yaml'
}
```

Check configuration and reload Automations before updating the dashboards. For Overview, copy `ha/dashboard/overview.yaml` to the Overview raw editor. For the separate Show Administration dashboard, use `ha/dashboard/show-administration.yaml`. The button targets the existing entity `automation.reset_enter_show_total`. Verify the reported value without applying a correction when the season total is already correct.

The [current-season SD backup](../docs/counter-sd-backup.md) saves verified, dated ZIP files for both counters in Seasonal Files on the Show PC G: drive. See the migration runbook before retiring the two HA package schedules.

### Counter timer cards

The **Car timers** and **Gate timers** cards on **Counts** show the current Home Assistant helper values as locked numbers. The cards protect against accidental dashboard edits. Other dashboards, direct helper changes and automations still have their normal access.

| Setting | Car | Gate | Unit |
| --- | --- | --- | --- |
| Beam A detect time | `input_number.enter_cardetectms` | `input_number.exit_cardetectms` | ms |
| Stuck beam alarm | `input_number.enter_stuck_timeout_s` | `input_number.gate_stuck_timeout_s` | s |

From a park PC with access to the HA configuration share, run this in PowerShell.

```powershell
$repo = 'C:\MSB-GitHub\MSB-Show-Controls'
git -C $repo pull --ff-only origin main
if ($LASTEXITCODE -eq 0) {
    powershell -NoProfile -ExecutionPolicy Bypass -File "$repo\tools\Install-CounterTimers.ps1"
}
```

Windows first checks access to `\\192.168.3.20\config\www`. If prompted by Windows, enter the credentials configured in the park's **Samba share** app. The installer requests a temporary connection. Windows handles the password. If Windows reports error 1326, check that you can open that folder in File Explorer under the same Windows account. If another account is already connected, leave the active shares alone and use a PC that has access. One successful installation covers all PCs using that dashboard.

Then sign in as a park Home Assistant administrator in the browser. The installer verifies the module served by HA, registers it and updates the existing timer cards on Overview and Show Administration where present. It saves each changed dashboard as a dated JSON file in your Windows profile and verifies the saved dashboard. It leaves helper values, ranges, steps, daily resets and automations alone. A missing or mixed pair of controls stops the upgrade for review. Repeating the same install is safe.

Refresh each open Counts tab with **Ctrl+F5**. Check both **Locked** labels and compare all four values with the previous display. Test **Edit → Cancel** without changing a setting. No HA restart or firmware update is required.

To make an intentional change, an administrator selects **Edit** beside one number, types a whole number within the displayed range and step, then selects **Review**. Check the counter, units and old and new values before pressing **Confirm change**. The card relocks immediately. Cancel, Escape, switching tabs, losing the connection, a change to the selected helper or 60 seconds from Edit discards an unconfirmed draft.

Confirmation writes one helper once. The existing settings automation sends that counter's settings. The numbers here show HA's requested settings. Verify the counter's reported settings separately when adjusting a timer. If a request is unconfirmed, check the actual helper value before retrying.

### Review a counter SD recovery

On the park laptop, pull Show Controls main and run the installer from the repository root.

```powershell
git pull --ff-only origin main
if ($LASTEXITCODE -eq 0) { powershell -NoProfile -ExecutionPolicy Bypass -File .\tools\Install-CounterRecovery.ps1 }
```

Sign in with the park HA administrator account. The installer copies one dashboard module to the config share, registers it and adds one card to the existing Show Administration Counts view. It also updates the same administration view on Overview when present. It backs up each changed dashboard and reads back the saved configuration. Refresh the browser to load the card. Installation takes effect without restarting HA or either counter.

Open **Show Administration → Counts → Device Health → Counter SD recovery**. Each counter reports its own reason and free journal records. The card listens while it is open. Allow one heartbeat interval for a live report. For a held incident, inspect the card and back up the affected passage CSV, show summaries and closing snapshot. Overnight verification runs from midnight to 6 a.m. park time. After reviewing the evidence, select **Acknowledge Gate recovery** or **Acknowledge Car recovery**, then **Confirm**. Home Assistant sends that counter’s current acknowledgement once with QoS 0 and retain off. The card reports success after the device reports that its recovery reason has cleared. It shows a timeout if confirmation never arrives. Journal space returns during eligible overnight cleanup. Existing HA storage notifications remain available when this dashboard is closed.

### Car Count Audit occupancy and video — December 18

Run `python tools/install_audit_occupancy.py` with PyYAML and websocket-client on the park network. Browser sign-in, a local Overview backup and readback verification use the existing audit installer. Refresh Overview after installation. No HA restart or firmware change is required.

The installer upgrades the original rolling graph, using the park config share to register msb-show-occupancy.js. Hard-refresh after installation. The chart switches to today at 5 PM Wisconsin time, refreshes every 30 seconds until 10 PM and retains that evening until the following opening. Its fixed axis only changes what is displayed. The graph uses Recorder history for the same live Gate-validated balance shown above it, including drain time. Missing history cannot be reconstructed by the card. The muted video-only Igloo → RA feed uses the Park Captain Cam to RA fluent stream below Gate diagnostics. This update leaves the closing-time rate and trip logic unchanged.
