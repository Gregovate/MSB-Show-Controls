# Season food, both signs and the Goal Grocery Cart

## December 3 review

Greg confirmed Sign Manager slot 17 contained two literal lines, `4,505 LBS` and `3.1% OF GOAL`. Its target was Both, its condition Public operation and its duration seven seconds. Static text renders even if a weight sensor is missing. The old food-source selector returned unknown. Main supported the pounds token only. The similarly named camera entities measure crossings.

The [production workbook](https://docs.google.com/spreadsheets/d/1mcr-l7yX5TYO5tNqYIZwlm0_5AZgAX36NpHxjfmq5MQ/edit) already reconciled. These are point-in-time observations.

| Source in the workbook | Reading |
| --- | ---: |
| Food Collection responses for six show dates, rolled up in Park Data 2026 V43 | 12,928 lb |
| Non-park records, 54 and 837, rolled up in T53 | 891 lb |
| Season History, 2026 row, Food incl. non-park | 13,819 lb |
| Season History, 2026 row, Food goal, from Park Data T58 | 145,000 lb |
| Combined share, displayed to one decimal | 9.5% |

The reader selects the unique Season History row for the configured park season. It uses the workbook's combined figure and checks that it equals the park and additional figures. The report count distinguishes an unreported park total from a confirmed zero. Form corrections flow through the workbook's date lookups. The selectable Season Summary comparison year and park-only percentages are unsuitable sources for the public combined percentage.

## Operating behavior

- At **HA startup** and **3:30 PM America/Chicago**, read the production workbook through `msb_show_sheet`. If the season-end helper loads late, its arrival triggers the read. A successful startup read at the 3:30 boundary also satisfies the scheduled read. All dashboards share `sensor.msb_season_food_total` and its `park_lbs`, `additional_lbs`, `goal_lbs`, `goal_percent`, `park_reports`, `season`, `reporting_day` and `verified_at` attributes.
- The reporting day changes at 3:30 PM. A morning restart uses yesterday's reporting date and a fresh verification time. A failed read or validation makes the sensor unavailable, skips dynamic food messages and posts **MSB food total unavailable** in HA Notifications. The reader retries every five minutes and clears the failure notice after recovery.
- At **9.5%, 19.5%, 29.5%** and subsequent ten-percent milestones, request the corresponding Goal Grocery Cart change. Compare unrounded pounds against the goal. A large one-day gain requests the highest applicable mark once. Repeated readings and restarts reuse the saved milestone. A new season or workbook starts a new set.
- Send one milestone email to **Programmers@sheboyganlights.org** with the subject **Change Goal sign to 10 %**, substituting the applicable milestone. Include the selected organizational Google Mail account directly on the same message because Gmail can suppress the sender's group copy. An explicit action without a matching organizational entry retains group-only delivery.
- Before 4:30 PM, set the Goal Grocery Cart background animation in **both the main show and the warmup show** to the named sequence, for example `2020 GOAL Sign 20%.loredit`. The last sequence is `2020 GOAL Sign 100%.loredit`. After updating both shows, dismiss the reminder in HA Notifications. Email submission leaves this reminder visible. A restart restores an outstanding instruction for the current milestone without resending a previously submitted email. A higher milestone replaces the instruction. A failed food read produces a panel alert only.
- The reader reuses the sole registered Google Mail notification action named for a sheboyganlights.org account. If sender selection is ambiguous, set `cart_email_action` to the verified Google Mail `notify.<sender>` action under the food platform in `packages/show_food.yaml`. Without a sender the cart request stays in HA Notifications. A provider error leaves a delivery-unconfirmed notice. Check the sending mailbox before manually resending. HA records the outgoing attempt to avoid duplicate group instructions. Group delivery requires verification at the park.
- For the annual rollover, set the workbook ID in the food platform if a new workbook is used. Set the park season end through the normal Show Administration workflow. The annual workbook needs its matching Park Data tab and one Season History row. A mismatch or missing report suppresses numeric output. The food reader only reads Sheets and uses its own local HA cache.

If park HA has no Google Mail integration, enable the Gmail API for the organizational project and authorize an organizational sender in **Settings → Devices & services → Add integration → Google Mail**. The vehicle uploader's Sheets scope grants spreadsheet access. Google Mail uses its own mail authorization. Confirm in Developer Tools → Actions that the sender's notify action exists. [Home Assistant Google Mail setup](https://www.home-assistant.io/integrations/google_mail/)

## Files and ownership

| Repository location | Change or existing responsibility |
| --- | --- |
| `ha/custom_components/msb_show_sheet/{car_sheet.py,food.py,sensor.py,manifest.json}` | Reuse the existing Google client, workbook, credential and gspread dependency. Add a read-only food platform, local snapshot and notifications. The shared client also accepts the existing verified Workspace OAuth format. |
| `ha/packages/show_food.yaml` | Configure the platform once with unique ID `msb_season_food_total`. |
| `signs/tools/ha_context.jinja2`, `signs/tools/build_package.py`, `ha/packages/signs.yaml` | Resolve both tokens in the HA snapshot. Missing food disables only token-dependent messages. Initialize slot 17 with both lines for new setups. Preserve its existing operator settings at cutover. |
| `ha/dashboard/signs-dashboard.yaml` | Replace the obsolete configurable food source row with the canonical sensor in the tracked dashboard. |
| `tools/Install-SeasonFood.ps1`, `tools/install_season_food.py`, `tools/update_food_slot.py` | Read-only preflight, scoped file install and rollback, and separate backed-up two-field Sign Manager cutover. |
| `signs/tests/test_food_slot.py`, `signs/tests/test_signs.py`, `park/season-sheet/tests/{test_food.py,test_food_install.py,ha_food_smoke.py}` | Workbook contract, both physical-frame renderers offline, installation and HA runtime checks. |
| `ha/local_apps/msb_sign_bridge/`, `ha/www/` | Existing bridge 0.3.3, rendering and preview resource. The food change runs in HA. |
| `ha/cash-entry/`, `ha/dashboard/`, `ha/packages/`, `ha/automations.yaml`, `firmware-interface/` | Existing cash setup, dashboards, scheduling, traffic, HA automations and MQTT contracts. Firmware remains with the two counter projects. |

The spreadsheet, Forms and operating records live in Workspace. Show Controls owns the integration code and its installation instructions. The source tree includes the cash Apps Script and vehicle importer. The production food response tab and workbook formulas were verified in Workspace. A food-form provisioning script was not found on main.

Main reviewed at `c53d85b`. The `verify-car-upload` branch contains the Workspace OAuth uploader, the alternate credential directory and a rehearsal checkpoint. Keep a working installation of that uploader. Installing a full main component directory over it could regress the vehicle upload. Other review branches cover traffic or dashboard work. The camera-tab and Overview installers have separate targets. Two actions in main's **Car Counter Beam Alarm** still reference Dave's retired iPhone (alarm and clear). The audited source does not establish that those calls are active on park HA.

## Closing-fix status

Commit [461ce71](https://github.com/Gregovate/MSB-Show-Controls/commit/461ce71) already supplies the two 30-minute phases, continuous ownership across phases, dated extensions, queue override, closures and season farewell. Greg read **0.3.3** from `sensor.msb_signs_version` on park HA. Older documents refer to 0.3.1 or the historical 0.3.2 preview upgrade. The read-only preflight compares the installed signs package with the reviewed version. The live package and physical cutoff/+30/+60 observations are still pending. During a normal close observe the two signs and releases at the expected times. The food update requires no bridge rebuild or change to admissions.

## Upgrade an installed food sensor

From the updated food checkout, audit the existing sensor and then apply the one-file upgrade.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\tools\Install-SeasonFood.ps1 -SensorOnly
powershell -NoProfile -ExecutionPolicy Bypass -File .\tools\Install-SeasonFood.ps1 -SensorOnly -Apply
```

The installer recognizes the released sensor, saves its original bytes on the laptop and prints the backup path. It stops on a missing or locally edited sensor. For rollback use `-RestoreFiles` with that backup directory. The existing food entity, its milestone history and slot 17 require no setup. Run **Check configuration** and restart HA Core during a maintenance window after the show and the normal vehicle upload. Quick Reload does not load updated Python code. At the next new milestone, verify the filename and both show names in the notification.

On upgrade, an earlier successful send can have no corresponding panel dismissal. The current reminder will appear once for the operator to review. Use **Developer Tools → Template** to check the saved milestones. Zero means no recorded event this season. A successful mail action records submission only. Check Gmail for delivery.

```jinja
{% set food = 'sensor.msb_season_food_total' %}
{% set verified = as_datetime(state_attr(food, 'verified_at'), none) %}
Food sensor: {{ states(food) }}
Reporting day: {{ state_attr(food, 'reporting_day') or 'none' }}
Workbook verified (park time): {{ as_local(verified) if verified else 'none' }}
{% if state_attr(food, 'cart_mail_accepted') is not none %}
Last email attempted: {{ state_attr(food, 'cart_mail_attempted') }}%
Last email submitted: {{ state_attr(food, 'cart_mail_accepted') }}%
Last panel dismissal: {{ state_attr(food, 'cart_dismissed') }}%
{% else %}
Milestone history unavailable. Check the food sensor state and installed version.
{% endif %}
```

## Deployment after approval

From the reviewed repository root on the park laptop, run the read-only comparison first. It checks the active package, existing uploader, credential file presence and food registry identity. An unrecognized live file stops the copy for reconciliation. The preflight does not print credentials or contact the signs.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\tools\Install-SeasonFood.ps1
```

1. Use an approved maintenance window. Capture slot 17's two live text fields, target, condition, duration and colors. In HA check the current version, service and entity IDs. Confirm which Google Mail action is available and that its sender can post to the Programmers group. Confirm the local HA timezone.
2. After approval, copy only the food files. The installer prints the backup directory on the laptop and verifies the copied bytes. A recognized OAuth uploader stays in place. Existing apps, complete dashboards and the main automations file are outside this copy.
3. Run HA **Check configuration**. The existing vehicle upload can run at HA startup. To keep this maintenance independent of official counts, do it after the normal close upload, record the vehicle-upload automation's enabled state and temporarily disable that specific startup automation through the restart. Restore its prior state afterward. Apply the same precaution on rollback.
4. After restart, check the startup verification time, reporting date, park/additional/goal attributes and unique entity ID. The suggested edit to the Signs dashboard is one row in the HA sources card. The sensor is available to every dashboard without replacing a kiosk or Overview view.
5. Run the slot command below in the approved window. Sign in to park HA as an administrator in the browser opened by the existing installer login. The command renders the loaded sign publisher in HA to check its food data and percentage token. It saves the two current text values to a timestamped JSON file on the laptop, writes **`{food_lbs} LBS`** and **`{food_goal_pct}% OF GOAL`**, then reads back both values. Target, condition, duration, colors and all other rows keep their current settings. The sign publisher picks up the text changes automatically. Verify both previews and then the signs during normal public operation. Confirm the first actual milestone email reached the group.

First activation requires an HA Core restart after the show. In an isolated HA 2026.11.1 instance starting with the existing uploader, Quick Reload completed after copying the new platform and YAML but the new sensor was still absent. The launcher never restarts or reloads HA. Its default audit only reads the config share.

**File installation after approval**

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\tools\Install-SeasonFood.ps1 -Apply
```

**Slot 17 after the sensor is ready**

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\tools\Install-SeasonFood.ps1 -UpdateSlot17
```

## Rollback

In the approved window, restore the two text fields with the JSON backup printed by `-UpdateSlot17`. The launcher checks for subsequent operator edits before restoring. Disable slot 17 if the restored literal text is outdated.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\tools\Install-SeasonFood.ps1 -RestoreSlot17 "$HOME\MSB-food-slot17-<printed-timestamp>.json"
```

With the printed backup directory, run the command below. It restores prior bytes and removes only newly installed files. It stops if a later edit would be overwritten. Check HA configuration and restart. If you changed the dashboard source row, restore that one row. The reader's HA storage entry is inert after the food platform is removed.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\tools\Install-SeasonFood.ps1 -RestoreFiles "$HOME\MSB-food-before-<printed-timestamp>"
```

## Verification

The production workbook read reproduced the December 3 reference values. Offline coverage includes the exact 9.5% threshold, a jump past a mark, source corrections and errors, recorded zero, invalid season, both sign playlists and pixels, preserved message settings, installer drift and rollback. The HA runtime tests exercise startup, a late season helper, corrected records, 3:30 PM refresh, five-minute retries, the group and direct email recipients, panel persistence and manual dismissal. The tests capture mail locally.

```powershell
python -m unittest discover -s park/season-sheet/tests
python -m unittest discover -s signs/tests
node .\signs\tests\test_grid.cjs
```

Use the dependencies listed in `signs/requirements-test.txt` and `signs/package.json`. The isolated runtime check uses an environment with HA Core 2026.11.3 and gspread 6.2.1 and runs `python park/season-sheet/tests/ha_food_smoke.py`.

Main had 53 passes and two failures in 55 sign tests. The proposal had 56 passes and the same two failures in 58 sign tests. The failures are the travel-time availability assertion and the stored occupancy-band definition digest. All fifteen season-sheet/installer tests and the sign-grid JavaScript suite passed. No counter firmware or official statistics changes are part of the proposal.

For the reminder update, all 17 season-sheet and installer tests passed. An isolated HA Core 2026.11.1 run checked the email and panel wording, reuse of the saved milestone and the final 100% sequence when food reaches 115% of goal. A PowerShell rehearsal upgraded the released sensor with Windows line endings and restored its original bytes from the backup.
