# Sign Bridge 0.3.4 scheduled closure and final-week countdown

Uses existing show calendar, shared closing-time sensor and verified all-source
food sensor; no new helpers, no slot reset, no traffic or counter changes.

- On the configured down date inside the season, run a dedicated continuous
  rotation continuously from 5:00 AM until 10:00 PM Central, replacing both
  morning and pre-show advertising, including the midday gap.
  Do not run ordinary advertising before or after that window on the closed day.
  Christmas Eve adds MERRY / CHRISTMAS!; all other scheduled closure dates
  omit that greeting. The Highway sign rotates closure, holiday greeting,
  explicit next opening date/time, thanks, food goal (if valid) and remaining
  nights (if in the last seven operating nights). Front Entrance shows only
  closure and reopening information. The 2026 closure is Dec 24.
- Countdown is inclusive of the current open night and the configured last
  night, excluding the configured down date. From Dec 24 through Dec 31
  the values are 7, 7, 6, 5, 4, 3, 2, FINAL NIGHT. The Highway receives
  the countdown alongside normal pre-show/public messages on open dates.
  It is suppressed during queue clearing and existing post-close messages.
- Food uses the existing sensor.msb_season_food_total goal_percent attribute
  from the reconciled Season History all-source total (park plus non-park),
  not park pounds alone. The existing 3:30 PM reporting-day guard is
  unchanged. If a reading is missing, stale or wrong-season, omit only
  that slide; never substitute a zero or an older number.
- Master disable, weather override, force-stop and stale MQTT controls retain
  their existing priority. A special event or clearing-queue flag cannot
  reopen the calendar down date in the sign scheduler. A previous night's
  legitimate overnight extension is not interrupted by the date change.

**Approval required before park deployment.** Pull the reviewed release into
the existing main checkout; no branch. Before applying to park HA, compare
its active signs package and installed bridge with the repository and back up
both outside active directories. Confirm the existing down date, season end,
show time, food sensor, host time zone, and configured advertising windows.
No helper initialization or operation-message loading is required.

**Windows installer:** from an up-to-date main checkout, run:
```powershell
git pull --ff-only origin main
powershell -NoProfile -ExecutionPolicy Bypass -File .\tools\Install-Signs.ps1 -Preview -AppRoot "\\192.168.3.20\local_apps\msb_sign_bridge"
powershell -NoProfile -ExecutionPolicy Bypass -File .\tools\Install-Signs.ps1 -Apply -AppRoot "\\192.168.3.20\local_apps\msb_sign_bridge"
```
The confirmed park app share is `\\192.168.3.20\local_apps\msb_sign_bridge`.
Specify it explicitly to avoid ambiguous SMB aliases. The installer checks the
exact reviewed file hashes, requires operator confirmation, verifies local
backup and each replacement, and restores the original files if the operator
does not confirm HA configuration validation. It leaves the HA configuration reload, Supervisor app update and
re-enabling overlays to the operator. The backup path and restore command
are printed. No source or runtime credentials are stored in the installer.

Use a non-show maintenance period: disable overlays; back up/replace only
config/packages/signs.yaml and the existing local bridge app's engine.py,
bridge.py and config.yaml (preserve app options and credentials); run HA
Check configuration; reload/restart Core as needed to load the new package.
A Core restart does NOT refresh the Supervisor app store.

### Update the existing local app (verified Dec 23, 2026)

1. Go to **Settings > Apps > Install app**. This is the App Store, not the
   installed app's Info/Controls screen.
2. In the App Store's top-right menu select **Check for updates**; refresh the
   page if necessary. Return to the existing MSB Sign Bridge app and select
   **Update** once the new version is offered. Wait for completion and start
   the app if stopped.
3. Do not use **Rebuild** as a substitute for **Update** when the version has
   changed. Rebuild alone left Supervisor reporting 0.3.3 despite the installed
   source being 0.3.4. Do not uninstall the app or reset its options.
4. If the App Store cannot discover the update, the confirmed fallback is to
   use the park HA Terminal & SSH app (not Windows PowerShell):
   ```bash
   ha store reload
   ha apps info local_msb_sign_bridge | grep -E '^(version|version_latest|update_available|state):'
   ```
   Wait until `version_latest: 0.3.4` and `update_available: true`, then return
   to the UI and update, or run `ha apps update local_msb_sign_bridge`.
   The filtered info output avoids exposing MQTT credentials. No additional
   Core restart is needed for this app update.
5. Verify installed/latest version 0.3.4 and the Signs dashboard's
   `sensor.msb_signs_version` independently reports 0.3.4, Connected,
   Controls Fresh on and no bridge error. Leave Automatic admission, weather
   closure off, force-close off and Sign Overlays Enabled on when ready.

### December 23 follow-up: extended holiday sign hours (HA package only)

The operator requested the holiday rotation replace morning advertising too:
5 AM to 10 PM Central continuously. The previously installed 0.3.4 bridge is
unchanged. Pull main and rerun the installer with the established app path;
it recognizes both the original 0.3.4 package and the new package. If only
`signs.yaml` needs replacement, disable overlays, verify the backup and HA
configuration, then reload Automations in Developer Tools > YAML. The running
0.3.4 bridge does not require an app update, rebuild or Core restart. Confirm
controls are fresh and re-enable overlays. No clock, calendar, public show
hours, firmware, or food configuration change is needed.

### Christmas Eve acceptance

The park dashboard confirmed version 0.3.4, both health indicators, no error,
Automatic mode and correct calendar dates on Dec 23 after updating. Physical
holiday message rotation remained pending the Dec 24 scheduled window.
Confirm `sensor.msb_season_food_total` reports numeric pounds and its
`goal_percent` and `reporting_day` attributes are valid. The old Food pounds
entity helper is not used by the holiday logic. Do not edit normal show hours: the dedicated closure rotation has its own
5 AM start and 10 PM cutoff.
The normal editable grid is retained. Its old slot 11 static CLOSED /
CHRISTMAS EVE advertisement may be disabled if no longer needed; the
automatic holiday rotation does not depend on it.

Before 5 AM Dec 24, both signs should be released to LOR. Verify the physical
Christmas Eve rotation continuously from 5 AM to 10 PM, then the normal Dec 25 messages
and countdown. Do not change the real calendar to simulate dates in production.

Rollback: disable overlays, restore the backed-up package and bridge files,
check configuration and reload/rebuild the prior app, then re-enable only
after checking its status. Legacy schema-3 snapshots remain valid with 0.3.4;
however both package and app are needed for the holiday rotation. Existing
production schedule, LOR, counters, source spreadsheet and goal-cart alerts
are independent and not changed by this patch.

# Sign Bridge 0.3.3 automatic closing update

For an installed 0.3.2 system, back up the active signs and traffic analytics packages
and local bridge folder. Copy the reviewed packages and bridge source to their existing
locations. Check the HA configuration, reload the affected templates and automations
(or restart HA), then rescan the local app store and update/rebuild the bridge.
Keep existing app options, credentials, dashboard and message slots. Verify version
0.3.3, Connected, Controls Fresh, overlays enabled, and Automatic admission mode.
At cutoff verify both physical signs, then check again at +30 and +60 minutes.
For rollback, restore the backed-up packages and bridge and repeat reload/rebuild.

## Historical upgrade from installed 0.2.2 to HA-owned signs 0.3.1

Do not install the superseded chat 0.3.0 manual-wait package. This release is maintained
in Show Controls signs/. It is source-tested, not live park acceptance.

1. Back up the active signs package, app, dashboard and www resource outside active
   directories. Turn Sign Overlays Enabled OFF and stop MSB Sign Bridge.
2. Copy the four files in ha/local_apps/msb_sign_bridge into the existing HA local
   app directory. Preserve app options, MQTT credentials and lighting interface IP.
3. Replace config/packages/signs.yaml with ha/packages/signs.yaml.
   Keep one signs package only. Also replace config/packages/traffic_analytics.yaml with
   ha/packages/traffic_analytics.yaml and add ha/packages/sign2_queue_wait.yaml there.
   These filenames must each exist only once under packages. Do not replace configuration.yaml.
4. Run HA Check configuration. Restart HA only if it passes.
5. Replace config/www/msb-sign-message-grid.js with ha/www/msb-sign-message-grid.js.
   Edit the existing resource URL to /local/msb-sign-message-grid.js?v=7, type Module.
6. Replace the Signs dashboard raw YAML with ha/dashboard/signs-dashboard.yaml and
   Ctrl+F5. Confirm Advertising grid, Message grid and Colors load.
7. If the initializer is visible, press Add operational messages once. It initializes slots 12–17 and retires slot 4;
   existing other slot edits/orders stay intact. A guard prevents later accidental reloads.
   The initializer disappears after setup.
8. Check HA's existing start/end time and extension controls. End time must be the intended
   public cutoff (normally 9 PM); a stale 6 PM test time remains 6 PM until you change it.
   Sign opening date remains Nov 27 independently; no counter season date is written.
9. Update/rebuild the local bridge app to 0.3.1, then start it. Copying source alone does
   not rebuild a running app. Confirm reported version 0.3.1, Connected, Controls Fresh
   and no error, then enable overlays. Old schema-2 snapshots are deliberately rejected.
10. During a sign window, physically check both signs. Wednesday must advertise even if
    the counter's season start is temporarily earlier; Thursday/Friday change automatically.

## HA sources

Tonight/season counts use the established entities directly. No source entry is needed.
Traffic uses sensor.msb_traffic_status without a bridge formula or raw-rate fallback.
The updated analytics package makes public/analytics windows honor the existing extension,
while preserving every original traffic calculation. Signs and analytics use the same
sensor.msb_effective_entry_closing_time.
Weather and explicit admission controls are on the first dashboard tab. Weather is a
real public closure command, not a harmless visual test; do not enable on live signs just
for inspection. Missing/invalid/offline live count/traffic inputs suppress those messages.

Sign 2 queue wait is calculated in the new HA sign2_queue_wait package, not entered by
hand. Add operational messages once also initializes its model parameters once. The
source is sensor.msb_sign2_queue_wait_minutes and slot 14 is Highway-only. Enable the
experimental estimator on Control to publish its results. It starts OFF because its
26.4 ft vehicle pitch and full-segment two-lane assumption are planning approximations,
not measured 2025 calibration. See docs/signs.md for the exact formula and limitations.
Run actual Sign-2-to-entry timing checks before relying on the public number. Counter
outages, stalled loaded traffic or missing inputs suppress the message. No bridge-side
fallback or in-park travel-time substitution exists.
For current food data and installed slot 17, use the [season food runbook](../docs/season-food.md).

## Extensions / admissions

Use the existing show_end_extension_min workflow, which also qualifies the extension
with msb_traffic_extension_date. The sign deadline changes on the next HA snapshot.
Confirm the date is today's show date if a saved extension does not apply. Last night's
extension expires. Coordinate LOR separately using the existing operational procedure.

Automatic on both signs shows ENTRY CLOSED / THANK YOU for the first 30 minutes
from HA's effective admission cutoff (including the operating day's extension).
For the next 30 minutes it shows the next scheduled opening, skipping the down date,
or a season farewell after the final show. Both phases run continuously without LOR
gaps. At +60 minutes normal sign scheduling resumes. Clearing queue keeps its
admission wording until the operator changes it. Returning to Automatic resumes
the phase for the current time. Explicit Closed and weather closure retain priority.
Show Force Close suppresses regular
signs/advertising; Weather closure still overrides with red while master overlays are on.

## Validation / rollback

37 Python tests execute real package Jinja, validate schema 3 and test output behavior.
DOM tests cover grid events/persistence/rollback and palette retention. Run commands in
README.md. Native browser gestures, current HA registry/config validity and physical
outputs still need installation checks. No device firmware or count data is modified.

Rollback: disable overlays and stop bridge; restore backed-up matching package, app,
dashboard and JavaScript, check HA configuration and rebuild the old app. A mixed schema
version must not be left running. All counter season dates and recorded totals remain intact.

For the subsequent daily warm-up and extension update, follow [Daily warm-up and show extensions](../docs/warmup-extension.md).
