# Sign system engineering design and checkpoint

**2026-12-23 · MSB Show Controls · Design requirements for post-season development**

Status: documented design direction, not an implemented or approved production upgrade. Continue on `main` only. Do not change park HA, LOR, firmware, counters or public signs without Greg's explicit deployment approval.

## Checkpoint: 2026 season, before scalable sign redesign

| Item | State |
|---|---|
| Repository source checkpoint | [b27a35e](https://github.com/Gregovate/MSB-Show-Controls/commit/b27a35e025bd6984e0a2291dd81946b87f2f7f2e) |
| Sign Bridge version | 0.3.4; HA-owned schema 3 |
| Confirmed installed bridge | 0.3.4, Connected, Controls Fresh, no reported error on Dec 23 |
| First holiday release | [77a9a20](https://github.com/Gregovate/MSB-Show-Controls/commit/77a9a20fd138417e6517969d503f65bcd8e5a33c) |
| Follow-up source checkpoint | 5 AM–10 PM Christmas Eve HA-only correction; installation not confirmed; bridge unchanged |
| Field acceptance | Dec 24 rotation and Dec 25 return to normal still pending at this checkpoint |
| Existing data plane | Car/Gate counters, shared operating calendar, all-source season food sensor, no resets or firmware changes |

This is an immutable **source** checkpoint, not a backup of live HA values or app options. Git commit: `b27a35e025bd6984e0a2291dd81946b87f2f7f2e`. Before any later deployment verify the active source files, actual app version, live configuration and local backups; do not assume source main and park runtime match. The previous installation created a dated backup outside the active HA directories; verify its manifest and existence before relying on it. A full checkpoint of site state should also capture the current HA dashboard/resource, message helper values/order/colors, relevant calendar and override settings, and local app options securely (not credentials in Git). Keep the site backup outside the repo. Do not overwrite or roll back unrelated traffic, food or show controls.

Reference [current operating contract](../docs/signs.md), [installation and rollback](../signs/UPGRADE.md), [validation](../signs/VALIDATION.md), and [install script](../tools/Install-Signs.ps1). For source inspection use `git show b27a35e025bd6984e0a2291dd81946b87f2f7f2e:ha/packages/signs.yaml` after fetching main. Do not reset main or run an installation simply to make a checkpoint. Restore only the matching sign files, using a verified operator-approved backup/installer restore and HA configuration validation. Reload affected configuration / update the existing app when required, verify bridge health before enabling overlays, and verify the physical displays. Do not uninstall or recreate the existing app.

## 1. Architecture and expansion

The 2026 setup has two sign destinations. Plan for approximately four additional Highway 42 signs toward the bridge (five highway signs total plus the front entrance); exact future locations and controller assignments are TBD. Do not cap the software at six signs. Create one reusable message catalog, one set of operating modes/calendar rules, and dynamic sign groups. Initial groups:

- Highway 42: existing roadside sign plus future queue-line signs.
- Front Entrance: existing sign and entrance-specific messaging.

A physical sign inherits its group's playlist. Group membership, enable state, position and supported overrides are data, not separate copies of logic. Adding a compatible sign should require only configuration and field acceptance, not edits to the planner or another engine release. Preserve existing output mappings in [docs/signs.md](../docs/signs.md), sACN priority 150, correct LOR handoff and existing controller/network configuration. Check for channel/universe collisions, address conflicts, bandwidth and controller support before commissioning. Do not assign unsurveyed locations or unallocated universes.

Per-sign configuration: stable ID and operator-facing name, group, enabled/maintenance status, approach direction, physical sequence order, surveyed location and driving-path distance to Car Counter, controller destination, universe mapping, matrix geometry/orientation, per-device brightness settings if supported, optional rotation offset, estimated-wait eligibility, and communication/output health where measurable. Distinguish sender health from verified physical display. Store the definitions once; don't generate a fixed number of duplicated HA helper sets. Existing data must migrate without losing operator edits.

Support three group rotation modes:
- Synchronized: the same content and timing across the group.
- Staggered: same eligible message rotation with per-sign phase offsets.
- Sequential: distinct coordinated messages in physical order (Burma-Shave-style roadside storytelling); validate readability, standalone meaning and approach direction. Guests may see only one sign.

Urgent closure/admission messages override all phases, with no conflicting open/entry invitations. A sign-specific wait value may differ even if a group is synchronized. Normal rotations must resume automatically when an override is cleared, subject to schedule and validity.

## 2. Operator interface

Replace the confusing flat numbered-slot grid with four organized tabs:
1. **Sign Control:** current mode, active message/preview per group and sign, connectivity/freshness/errors, master overlays, overrides and all schedule settings on one page. Show why a message is hidden or output released to LOR.
2. **Sign Planner:** color-coded mode sections with a simple matrix of reusable messages versus sign groups. Select inclusion, order and optional group overrides. No need to duplicate a food goal message for every mode. Show available vs suppressed items and current resolved previews.
3. **Message Editor:** reusable message definition, wording/allowed substitutions, duration, text/background colors, and optional advanced custom messages. Keep stable IDs independent of display order.
4. **Sign Configuration:** physical sign list, group membership, location and hardware settings, rotation policy, brightness, enable/maintenance and health.

Use blue daytime advertising, amber pre-show, green show open, orange clearing queue, gray after closing, purple scheduled closure and red emergency closure. Include mode labels, not color alone. Default view should be easy for a human to understand; hide technical details under advanced controls. Do not require rewriting YAML or numbered slot lists for ordinary message edits.

## 3. Scheduling and message eligibility

HA remains the owner of calendar, admission times, date-qualified extensions, emergency state and public data. Bridge consumes fresh resolved context, renders and owns output timing only. Keep the existing public-start/end/down dates, show start/end times, effective entry closing sensor and warm-up source. Do not introduce a parallel show calendar or reset counter season settings. Use America/Chicago and operating date, including midnight/overnight extension handling.

Longer daylight sign use is requested because the new displays are sufficiently bright. Provide editable sign hours on Sign Control, with shared settings rather than hardcoded annual times. Initial discussion: normal advertising starts 5 AM and may run continuously to pre-show warm-up; current warm-up begins 4:30 PM, show 5–9 PM, with existing date-qualified extension and two 30-minute post-close phases. Preserve afternoon opening countdown. The exact normal ad windows and any independent scheduled-closure end-hour control remain to be agreed; reuse existing time entities where possible and migrate obsolete helpers rather than duplicate them. Scheduled closure should use the existing configured down date; initial intended closure window 5 AM–10 PM. Christmas Eve wording applies to Dec 24, not an arbitrary closure date or every year-specific hardcoded timestamp. Do not adjust production hours to run signs longer.

| Mode | Message selection direction |
|---|---|
| Daytime advertising | Show promotion/hours, food goal (valid), final-week countdown when appropriate; no live or season car counts, traffic or wait claims |
| Pre-show | Opening countdown / actual start, promotion, food goal, remaining nights; no car counts, traffic or wait claims before admission |
| Public show | Entry hours, eligible traffic/tonight/season counts, validated location-specific waits, food goal and final-week countdown |
| Clearing queue | Prioritize instructions for guests already in line; hide traffic/count/wait claims and conflicting "gates open" messages; food goal optional when it cannot dilute instructions |
| After closing | Entry closed, thanks, next scheduled opening or final farewell; include valid food goal; no car counts/traffic/wait or invitations to enter now |
| Scheduled closure | Closed tonight, merry Christmas when appropriate, actual next opening date/time, thanks, valid food goal, remaining operating nights; no normal ads, gates open or traffic/count/wait. Existing entrance closure/reopen-only behavior is the baseline; additional selections are a future operator decision |
| Emergency closure | Reason-specific warning first (weather or another approved reason); no invitation to enter or misleading next-opening claim. User wants valid food goal probably included; allow only an explicitly reviewed secondary slide that does not obscure the closure. Preserve exclusive weather warning until that exception is approved and tested |

Priority: master disable/stop or invalid/stale controls releases to LOR as implemented; explicit urgent weather/closure takes precedence over normal scheduling, and weather currently bypasses force-close with master enabled. Preserve the distinction between force-close (regular overlays suppressed) and a public emergency announcement. An annual scheduled closure cannot be reopened by clearing-queue or gates-open flags. Do not bypass the existing overnight extension handling. Define other emergency reasons and override expiry/clear behavior explicitly before implementation. Emergency warnings should be immediately selected across all active signs, not staggered. No sign changes actual gate position or LOR schedule.

Food source: use `sensor.msb_season_food_total` and its `goal_percent`, `reporting_day` and season metadata, calculated from all park and non-park sources in the reconciled Show Stats Season History. Daily snapshot / 3:30 PM reporting guard; omit invalid/stale/wrong-season numbers, never fabricate zero. Do not publish private donation dollars. See [season food](../docs/season-food.md). Use the same public source for website integration if later approved. Remaining nights include open nights through Dec 31 inclusive, excluding configured closure date; current final-week examples Dec 24/25 = 7, then 6, 5, 4, 3, 2, FINAL NIGHT on Dec 31. Derive from calendar rather than manually updating the message.

## 4. Location-specific queue waiting time

Preserve existing surveyed distances from [the sign operating contract](../docs/signs.md):

| Reference point | Distance from bridge (ft) | Arithmetic remaining distance to Car Counter (ft) |
|---|---:|---:|
| Bridge | 0 | 2598 |
| 15-minute sign | 797 | 1801 |
| Highway Sign 2 visibility edge | 1445 | 1153 |
| Highway Sign 2 | 1791 | 807 |
| Sign 1 visibility boundary | 1890 | 708 |
| Sign 1 midpoint | 2021 | 577 |
| Drive end | 2060 | 538 |
| Gate leaves | 2165 | 433 |
| Car Counter | 2598 | 0 |

These are the existing documented survey reference points, not new sign placement commitments. Arithmetic differences assume the same measured route; verify exact approach/path and sightlines for each new sign. Preserve direction and location in feet with a common reference; don't use straight-line distance or assume all signs share one queue. Front Entrance is not automatically an eligible queue estimate.

One definition `EST WAIT TIME / {wait_minutes} MIN` can render different values per sign. Goal is the estimated wait from that sign to Car Counter (entry), not from the queue tail or time spent in the park. HA should calculate per-location data and publish resolved, timestamped values keyed by stable sign ID; the bridge should not independently calculate traffic or substitute another sign's estimate. Keep the existing experimental `sensor.msb_sign2_queue_wait_minutes` and its enable guard until a validated replacement/migration; do not create one-off competing models for each new sign.

Conceptual model: split driving route into observed queued and free-flowing segments; queued vehicle equivalents = sum of queued length × effective lanes / calibrated vehicle pitch. Queued time = vehicles ahead / observed sustainable service rate (cars/min); add free-travel time only for disjoint unqueued segments. Do not count the same distance twice. Use measured lane split geometry, rather than assume Lane 2 serves the whole highway. Use actual Lane 2 relay state and entrance/exit flow, downstream occupancy, congestion, merge/direction mix, and fresh evidence of queue extent from available highway/park cameras or other validated measurement. Camera coverage beyond bridge is limited; if queue-tail location is uncertain, don't manufacture its extent. Counts alone cannot locate an external queue. Avoid double-counting vehicles already ahead of the sign or in the park.

Existing planning values are 26.4 ft vehicle pitch and 5 mph free-flow, not calibrated facts. Existing 807 ft single-lane continuous-queue scenario at 300 cars/hour (5/min) gives about 31 vehicles and 7 min rounded up; that is an illustration, NOT an observed wait. A near-mile queue reportedly disappeared in about ten minutes on a busy December night; investigate changing demand, queues and throughput rather than treating a long queue as stationary. Current estimator's all-segment two-lane assumption is upper-biased and must not be propagated to the redesigned network. No manual wait entry, guessed fallback or in-park travel-time substitution.

Before public use, measure sign-to-entry elapsed times at multiple actual locations, both approaches where relevant, one/two-lane and light/heavy/rapidly clearing conditions. Compare predicted versus measured values, document error and choose acceptable bounds and smoothing/expiry thresholds from evidence. Validate minute-unit conversion and monotonic distances for a common continuously queued approach; across independent approaches the relationship may differ. Hide numeric wait when disabled, closed, stale, counter/queue inputs invalid, stalled without defensible throughput, insufficient evidence or outside calibrated conditions. A genuine free-flow estimate requires evidence, not an assumed queue-free road. Mark diagnostics separately from public messages.

## 5. Implementation sequence and acceptance gates

- [x] Record December 23 source checkpoint, current/pending deployment distinction and design requirements in repository.
- [ ] Complete Dec 24/25 and Dec 31 operating acceptance of the existing release; do not simulate by changing the live calendar.
- [ ] Review and agree schedule controls, emergency wording/secondary content, normal ad windows, message inheritance and migration design. Inventory current sign/helper settings and securely checkpoint site configuration.
- [ ] Build one generic sign registry/group and mode model on main after the show; document commented config/schema, migration and reversible deployment. No branch proliferation.
- [ ] Build the colored planner and shared editor. Preserve existing message values, order, existing slots until migrated, and calendar entities; validate per-sign override precedence and preview without writing to real HA.
- [ ] Extend bridge with configurable destinations, shared playlist modes, per-sign rendering, validated hardware mapping and robust stale/failure isolation. Ensure disabled/maintenance outputs release correctly and urgent messages interrupt normal rotations.
- [ ] Add location-aware HA estimator in shadow mode, calibrate with field logs and timed observations before enabling public numbers.
- [ ] Test offline with two, six and additional simulated signs: synchronized/staggered/sequential, per-location waits/missing values, duplicate IDs/universe conflicts, individual enable/disable, disconnected controller, stale snapshots, LOR handoff, every operating mode, both closing phases, weather priority, overrides cleared, day rollover/overnight extensions, all-source food validity, annual closure/next opening/countdown including final night, preserved helpers and migration/rollback. Verify no effects on traffic records, counters or production outputs. Run existing Python and DOM tests plus new regressions.
- [ ] Test installer preview and rollback before production; keep GUI update path in [UPGRADE.md](../signs/UPGRADE.md) primary (the Supervisor store rescan is a fallback only). Explore safe authenticated update automation separately; do not bake credentials into scripts.
- [ ] Review physical readability and controller outputs in an approved maintenance window; verify new sign positions, configuration, display agreement and status before public activation. Require operator approval; record actual deployed version/commit and results.

This checkpoint preserves the 2026 source contract. Future design decisions belong here or in explicitly linked engineering documents, not only in chat.
