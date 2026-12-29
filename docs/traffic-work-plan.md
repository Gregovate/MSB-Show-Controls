# Traffic prediction work plan

December 20, 2026 · MSB Show Controls · [Design, source evidence and operating assumptions](traffic-flow-analysis.md)

**Priorities** — Review LOR extension independently of admissions, then support the Park Captain with Igloo staffing and straggler checks. Keep both decisions manual.

### December 28 checkpoint at 21:02:31 CST

The dashboard showed 687 entries and 680 exits, a signed balance of +7. Gate sample 21:02:03, both MQTT indicators online, both beam alarms clear, Lane 2 off. The last exit change at 20:56:57 was 5 min 34 s earlier. The last entry change at 20:59:58 was only 2 min 33 s earlier. Separate the 2 min 31 s since scheduled closing from the full gap spanning cutoff.

The card correctly paused its flow ETA. The exit change exceeded 120 s and preceded both the last entry and cutoff. A fresh Gate sample does not imply fresh departures. For comparison only, a 15-minute trip from the latest entry change gives 21:14:58 with 15 min 02 s to the 21:30 target. This assumes a guest and no later admissions. It cannot establish clearance or a blockage. Check the next Gate crossing and last guest radio confirmation separately. Preserve this as a low-volume test case for the paused ETA.

### December 26 highway queue and arrival demand

Greg observed no highway queue from about 18:30 CST onward and confirmed declining demand. This approximate field observation does not establish an exact change in arrival rate or Lane 2 status. At 20:03 the five-minute intake was still 5.18/min with 137 inside. By 20:51:17 intake was 1.06/min with 24 inside. Over those 48 min 17 s, 119 entered and 232 exited. Admission continued well after the line cleared.

- [ ] Replay this interval as a test of declining demand. Compare actual Gate departures with the expected arrival of earlier entrants at the exit, allowing for a range of in-park trip times. Test whether a sustained shortfall coincides with vehicles waiting upstream of the Gate. Do not use highway queue absence alone to suppress an internal slowdown alert. Keep the last admission's remaining travel time in the clearance estimate.

### December 26 audit at 20:03 CST

910 entries − 773 exits = 137. The displayed five-minute rates give 137 + 57 × (5.18 − 5.09) = 142.13 at the assumed 21:00 cutoff. At 5.09 exits/min this projects 21:27:55, displayed as 21:28. The 27 min trip model uses the current balance (137 / 5.09). The resulting two whole minutes before 21:30 Lights Out match Prepare to extend.

If intake stays at 5.18/min until cutoff, the break-even exit average from 20:03 through 21:30 is (137 + 57 × 5.18) / 87 ≈ 4.97/min. At 4.90/min throughout, the ETA moves to about 21:31:13. If 142 remain at cutoff, only the final 30 minutes matter and the required rate is 4.73 repeating. These scenarios exclude late admissions and assume steady throughput. Reassess near cutoff and compare against the last guest separately from later Gate movements.

### December 26 audit at 20:24:51 CST

984 in and 882 out leave 102. Since 20:03, 74 entered and 109 exited in 21 min 51 s. The balance fell by 1.60 cars/min, close to the latest five-minute decrease of 4.57 − 2.88 = 1.69/min. Intake slowed more than exits. The observed longer trend projects about 46 cars at 21:00. The card showed 42 (about 43 using rounded rates and the screenshot clock). Its 21:10 ETA assumes steady exit throughput through clearance. Check the last admission separately because it could take longer than ten minutes to traverse the park.

At unchanged occupancy, 102 / 4.57 = 22.32 minutes after cutoff, displayed as 21:23. The advisory uses the later scenario, leaving seven whole minutes before 21:30. This is below the ten-minute preparation threshold. No immediate player extension indicated by either scenario.

### December 26 audit at 20:43:17 CST

1,016 entries and 971 exits leave 45. Since 20:24:51, 32 entered and 89 exited over 18 min 26 s. Net decline accelerated to 3.09 cars/min. Five-minute intake fell from 2.88 to 1.77/min while exits rose from 4.57 to 4.71/min.

The identical 21:10 ETAs have different bases. The earlier forecast projected 42 at cutoff. Now 45 − (4.71 − 1.77) × 1003 / 60 ≈ −4.15 triggers the current-count fallback. Adding 45 / 4.71 minutes to 21:00 yields 21:09:33, rounded up to 21:10. This repeats the December 20 fallback. The low-load trip model assumes 15 minutes below 80 cars. A guest admitted at 21:00 under this assumption would leave around 21:15, allowing 15 minutes before Lights Out. This is a planning scenario, not a measured trip. No immediate extension indicated. Recheck the actual last admission and confirm the last guest by radio.

### December 26 audit at 20:51:17 CST

1,029 entries and 1,005 exits leave 24. In eight minutes 13 entered and 34 exited, a net decline of 2.625 cars/min. The five-minute projection gives 24 − (3.91 − 1.06) × 523 / 60 ≈ −0.84. The card again assumes the current balance at 21:00, adding 24 / 3.91 minutes to give 21:06:08, rounded up to 21:07.

The 20:50:43 entry change plus the assumed 15-minute trip gives 21:05:43. Under that assumption an admission after 20:52 would push its expected exit past 21:07. A 21:00 admission gives 21:15 with 15 minutes before Lights Out. No immediate player extension indicated. Compare the forecast with the last confirmed guest once known.

### December 26 audit at 20:59:12 CST

1,033 entries and 1,022 exits leave 11. Since 20:51:17, four entered and 17 exited. The displayed five-minute rates give 11 + (0.59 − 2.32) × 0.8 = 9.616 at 21:00. Dividing by 2.32 exits/min gives 21:04:09, rounded up to 21:05. The unchanged 11-car scenario also rounds up to 21:05.

The displayed ETA allows only 6 min 10 s after the 20:58:50 entry change. If that was the last guest, the 15-minute low-load assumption suggests 21:13:50 with 16 min 10 s before the 21:30 Lights Out target. Neither time confirms clearance. Test using the later of the flow estimate and the last guest's expected exit, updating for later admissions. Verify the last guest by radio. No food truck adjustment applied.

### December 26 entrance spacing and late demand

Greg added entrance Time Between Cars (TBC) to capture changing demand alongside the entry rate. The tracked Lane 2 logic uses raw TBC. The clearing card and advisory use a five-minute derivative and entry recency without directly using TBC. Check the live entity mapping before testing. In traffic_analytics.yaml the valid TBC template appears to read its own expected entity ID. Verify against raw sensor.msb_car_counter_time_between_cars_ms and actual passages.

At 20:59:12 the rate of 0.59/min implies roughly 102 s per entry on average. The last entry update was only 22 s ago, with 48 s left to cutoff. Neither value is the measured interval between the last two cars. Test recent completed gaps alongside elapsed time since the last entry to estimate additional demand through cutoff. An ongoing gap keeps growing until the next entry. Do not count the rate and spacing as independent evidence, equate a stale sensor with zero demand or shorten a recent entrant's trip because demand fell. Compare against the existing fallback using only information available at each forecast. Keep the post-close Gate gap study separate.

### December 26 audit at 21:02:49 CST

1,033 entries and 1,029 exits leave a raw balance of four. Since 20:59:12, seven exits and no new entries were displayed in 217 seconds (1.94 exits/min across the snapshots). The dashboard's separate five-minute rate was 2.63/min. Anchoring four remaining exits at that rate to 21:02:43 gives 21:04:14, rounded up to 21:05. The entrance count had been unchanged for 239 seconds since 20:58:50. That is the age of the last change, not a completed TBC.

The model still allows only 6 min 10 s from the last entrance change to 21:05. Keep 21:13:50 as the alternative under the 15-minute trip assumption, leaving 16 min 10 s before 21:30. No extension indicated at this checkpoint. Keep the food truck unadjusted pending verification. Compare each estimate with independent confirmation of the last guest, separately from later staff departures.

### December 26 guest clearance confirmed by 21:09:27 CST

Greg identified the last guest leaving in the 21:08:41 view and confirmed the food truck had departed and only volunteers remained by 21:09:27. Use approximately 21:09 for guest clearance, with at least 20 min 33 s to the 21:30 Lights Out target. No player extension was needed for guests.

At 21:08:41 the dashboard showed 1,033 in, 1,032 out (+1), both Gate beams detected and a revised ETA of 21:12. At 21:09:27 it showed 1,033 in, 1,035 out (−2), last exit count change 21:08:55. The exit count rose by three in at most 14 seconds after the first image. Guest and operational departures can overlap without a long gap. Use 21:08:55 as a reference for subsequent Gate gaps, not as a verified guest timestamp. Do not infer two truck crossings from the two reports or adjust the raw totals.

Against approximate 21:09 guest clearance, the 21:10 forecast at 20:43 was about one minute late, 21:05 at 21:02 was about four minutes early and the 15-minute trip scenario of 21:13:50 was about five minutes late. The last entry change at 20:58:50 was about ten minutes before clearance. This is not an individual match. Compare archived exits 1,033–1,035 with D3 footage at 21:08:25–21:09:10. Treat later volunteer activity separately when evaluating forecast error.

### December 26 volunteer trailer parking observation

Greg identified this lot as a source of vehicles that arrived before show counting began. He reported one food truck had already driven out by the time of the parking image. Its Gate event and exact departure time are unverified. The image has no visible timestamp. Vehicles still parked are potential later exits and do not change the current count.

Use existing parking footage as an independent check on the post-close Gate study. Compare the pre-opening view with closing footage. For each visible departure, check D3 for a matching vehicle after a plausible route delay. Record confirmed pairs and elapsed times, retaining uncertainty for blocked views, other routes and events outside the recording window. Keep the earlier truck separate. A verified exit without a counted entrance reduces the raw balance by one and can mask a remaining guest. Do not automatically adjust totals or infer clearance from lot occupancy. No additional live collector or captain input required.

## Next task — measure Gate exit gaps after admission closes

Start automatically at the effective admission cutoff, including extensions. Only the exit Gate is in scope for this study. Look for a quiet interval between the last guest and later volunteer traffic. No all-evening collector, entrance tracking, negative-balance trigger or captain data entry.

Compare the duration of the quiet interval, time from closing to the first later exit and spacing of subsequent departures across nights. Where existing radio or camera evidence identifies the last guest, measure from that vehicle. Otherwise keep candidate gaps unlabeled. December 18 had gaps of 4 min 55 s (21:06:14–21:11:09) and 5 min 59 s (21:12:00–21:17:59). Neither proves a volunteer departure. Do not set a fixed threshold yet.

### December 25 checkpoint and December 23 archive follow-up

At 21:13:54 CST Christmas Night the dashboard showed 964 in, 960 out, +4 and 1.06 exits/min. Last HA changes were 20:59:28 in and 21:12:42 out. Adding 4 / 1.06 minutes to the last exit gives approximately 21:16:28, rounded up to the displayed 21:17. This left a projected 13 minutes to the 21:30 Lights Out Target. No extension indicated at that checkpoint. The count and ETA cannot confirm guest clearance. Verify by radio. If the exit count remains unchanged past 21:14:42 the estimate exceeds the 120-second freshness limit. Compare with the final guest when confirmed and separately with Gate records when available.

December 23 Gate ZIP passed all 50 manifest size and SHA-256 checks. Daily exit ordinals 1–985 were continuous. No extension. 969 exits by 21:00 and 16 more afterward. The longest fully post-close gap was 453.869 s from 21:05:22 to 21:12:56, ending with balance +1. Gate balance reached zero at 21:14:50. The three subsequent records were:

| Gate time | Gap (s) | Passage (s) | Signed balance |
|---|---:|---:|---:|
| 21:15:11 | 21.342 | 21.670 | −1 |
| 21:17:21 | 130.056 | 23.665 | −2 |
| 21:23:27 | 365.331 | 15.385 | −3 |

The final three passages were the three longest of the 16. Check D3 at 21:14:25–21:17:45 and 21:22:50–21:24:00. The first passage exceeds its logged gap by 0.328 s. Verify timing semantics before subtracting passage from gap. The longest gap occurred before zero. Neither the gap nor beam duration identifies staff. Keep counts unchanged.

### December 23 review of post-close departures

Verified file sizes and SHA-256 against the manifests for the December 21 and 22 Gate ZIPs and December 22 Car ZIP. December 21 Gate rows agree across both archives. Gate daily ordinals run continuously from 1 for the five nights below. ShowSummary reports no admission extensions. Filter ExitLog.csv to local timestamps at or after 21:00. For the longest gap use timeBetweenCars_ms only where both endpoints are after closing. This excludes intervals spanning 21:00. These are recorded crossings, with no guest or volunteer labels.

| December | Post-close exits | Longest gap in seconds | Gap ended | Last Gate record |
|---|---:|---:|---|---|
| 18 | 20 | 358.900 | 21:17:59 | 21:17:59 |
| 19 | 77 | 44.183 | 21:17:44 | 21:17:44 |
| 20 | 13 | 153.271 | 21:02:46 | 21:11:09 |
| 21 | 21 | 359.626 | 21:16:21 | 21:21:17 |
| 22 | 14 | 717.875 | 21:21:56 | 21:21:56 |

- December 21 after 21:10:21, exits 866–869 occurred at 21:16:21, 21:16:26, 21:16:30 and 21:16:40. Another 244.737 s gap preceded exits 870 and 871 at 21:20:45 and 21:21:17. The Gate balance stayed at −3 across those last two exits. The dashboard entry change at 21:21:16 is consistent with that, but the official Car log ends at 867 at 21:00:37 versus 868 live. Keep the sources separate.
- December 22 after 21:09:58, one final recorded exit at 21:21:56 took 14.372 s to pass. Official summaries show 929 entries and 931 exits. A late isolated crossing and a late cluster both occur. Neither pattern alone identifies staff or authorizes release.
- Review D3 on December 21 at 21:10:00–21:10:40, 21:16:00–21:17:00 and 21:20:20–21:21:40. On December 22 check 21:09:25–21:10:15 and 21:21:20–21:22:20. Check later footage for departures beyond the official window.
- December 23 at 21:45:21 the audit showed 982 in, 985 out, balance −3. Last HA changes 21:00:59 and 21:23:27. Gate passage 15.385 s with both beams blocked 13.890 s. Check D3 at 21:22:50–21:24:00. The overnight ZIP was pending. Greg reported poor weather. The graph fell from roughly 95 vehicles near 20:00 to about a dozen at 21:00. Weather impact and final guest time are unresolved. No deployed collector or threshold change.

### December 20 post-close Gate evidence

The overnight Gate archive for December 20 contains 13 post-close exits (952–964), matching ShowSummary's increase from 951 to 964 with zero extension. Use ExitLog.csv timeBetweenCars_ms for gaps. After 21:05:14, a 129.600 s gap preceded 21:07:24, 21:07:28 and 21:07:40 (4.694 and 12.003 s apart). A second gap of 138.972 s preceded 21:09:59, 21:10:56 and 21:11:09 (57.112 and 12.596 s apart). Two groups of three on the same night show why timing alone cannot identify staff. The confirmed truck imbalance does not identify which event was the truck. December 21 was not yet available at review.

## Minute recording trial, December 20

- [x] Manual ShowData checkpoint at 17:47 CST. Lane 2 open, 264 entered, 136 exited, balance 128, travel 28 min, tablet ETA 21:56. Both counters online, heartbeats receiving, beams clear. This is an early projection only.
- [x] Add [Show PC sampler](../tools/record_traffic.py). Four offline sampler tests, seven clearance tests and six slowdown tests passed.
- [x] Laptop trial only. Drive CSV covers 17:53:39–17:58:39 CST. No recorder coverage of the later decline. Keep the laptop out of ongoing operations. Defer production changes until after the show.
- [x] Greg reported the main arrival rush ended around 19:30. The audit graph falls from roughly 130 cars then to 20 at 20:28:48. The audit shows 917 entries, 897 exits, last entry change 20:28:42, last exit change 20:28:40. Treat later crossings as unclassified until verified.
- [ ] Replay the low-demand period against tonight's archived logs. At 20:28:48 the five-minute rates were 1.27 in and 4.62 out per minute. Extrapolating the net decline across 31.2 minutes gives 20 − 3.35 × 31.2 ≈ −85. The card discards a nonpositive projection and substitutes the current 20 at 21:00. Adding 20 / 4.62 minutes and rounding up gives the displayed 21:05. This fallback ignores the observed decline. Test a separate estimate for vehicles already admitted, with a remaining travel time constraint for recent guests. Keep potential admissions through cutoff separate. Falling exit rates after demand subsides should be tested for false congestion alarms.
- [ ] Authorize on Show PC, verify two increasing timestamps on Drive, compare the same minute on ShowData, check refresh past token expiry and continued capture after admission cutoff. No unattended startup or remote monitoring configured.

Run from the main checkout in the logged-in Show PC desktop with Drive mounted between 17:00 and 22:00 Central. Use the existing park browser login. No HA restart. Run one instance. Leave the console open until 22:00 or use Ctrl+C to stop early.

```powershell
git pull --ff-only
if ($LASTEXITCODE -eq 0) { python .\tools\record_traffic.py }
```

Each run creates a separate traffic-YYYY-MM-DD-HHMMSS.csv in the user's MSB-Backups/traffic-live folder and mirrors the session to Seasonal Files/YYYY/Traffic/live. Local writes precede Drive. A Drive path confirms local publication only. Check cloud sync independently. During a Drive failure subsequent samples retry the whole file. If the session ends offline, preserve the local file. Never commit these logs.

The HA template request renders the tracked tablet formula alongside live inputs every minute. tablet_model is a calculation at issued time, not a screenshot. advisory_eta is the independent HA sensor if deployed. lights_target is the configured formula assumption of 21:30, independent of gate extensions and actual LOR timing. Keep unknown values. Raw HA derivatives are cars per second. Separate 1/5/15 minute rates use observed count differences divided by actual elapsed minutes, blank on missing minutes, invalid counts or observed decreases. Missed samples stay missing. No earlier forecast is backfilled. Verify final guest identity by radio separately.

### December 20 closing audit, 21:13:41 CST

Greg confirmed one unmatched outbound food truck. The dashboard showed 963 entries and 964 exits. Both counters were online with beams clear. From 20:28:48 onward, 46 more entries and 67 more exits brought the signed balance to 20 + 46 − 67 = −1. Accounting for the truck gives 963 − (964 − 1) = 0 unexplained net difference. Preserve the original totals. Apply this annotation only to this night's reconciliation. Do not assume the truck was the last crossing.

Last displayed entry change 20:59:40, exit change 21:11:09. The 11 min 29 s interval is unpaired. The 20:28 forecast of 21:05 was 6 min 09 s earlier than the last exit change, which left 18 min 51 s before the 21:30 Lights Out Target. No extension indicated by these readings. Confirm the last guest independently before scoring forecast error or releasing volunteers.

The clearing card showed Unknown despite a known signed difference. For the audit, show raw balance, confirmed operations adjustments and unexplained difference separately. Keep counter health and last guest confirmation separate. A reconciled balance alone cannot establish an empty park.

### December 21 closing checkpoint, 21:22:41 CST

Greg described this as a typical slow Monday. Use December 21 as a light-demand case when checking for false congestion alerts. Compare departures with the earlier arrivals expected to reach the exit and check for a waiting queue before classifying a slowdown. One night is insufficient to set a Monday baseline.

The audit displayed 868 entries and 871 exits, a signed difference of −3. Gate sample 21:22:37. Both MQTT indicators were online and the beams and alarms were clear. Greg suspects one food truck and two volunteer vehicles. If each contributed one counted exit without a corresponding counted entry, the remaining difference would be 868 − (871 − 3) = 0. All three movements are unconfirmed. Keep the raw balance at −3 and apply no adjustment until verified. This hypothesis does not establish guest clearance.

Entry changed at 21:21:16 and exit at 21:21:17. These are HA last_changed times for separate totals. Do not pair these events or infer guest clearance. The screenshot clock was 85 seconds past the entry change while the card said under a minute. Check render timing. At the checkpoint 7 min 19 s remained before the displayed 21:30 target. The unavailable ETA gives no basis to decide whether the last guest will clear in time.

- [ ] Confirm the last guest by radio. If guest clearance remains uncertain, request a drive-through. Annotate known staff movements when available. Review entrance and front gate footage from 21:20:30 to 21:22:00 alongside HA history. Check counter logs where recording windows allow. Check actual admissions cutoff and offsets before interpreting missing events.

### Operating decision, December 21 — unavoidable extra exits

Staff and food trucks can enter before counting begins and leave during the counting window. Keep the signed balance visible in Car Count Audit. No captain input, buttons or manual tally. Never infer a fixed correction or reset the balance to zero.

Post-close Gate recording requirements (pending implementation)

- [ ] Record each Gate exit after admission closes, with its timestamp, previous exit timestamp and elapsed seconds. Seed the first gap from the last known Gate exit if available. Label a gap spanning cutoff. Keep time since closing separate. Save short gaps too so the pattern can be evaluated without a preset threshold.
- [ ] Check whether live Gate events remain available beyond the official +25 minute window through volunteer departure. Keep observation end time and flag missing coverage, resets or merged updates. Never treat telemetry loss as a quiet road. Distinguish device times from HA receipt times. A final quiet period without a subsequent exit is only a lower bound.
- [ ] Compare nightly sequences against confirmed guest and staff examples. Keep suspected vehicles unclassified and counts unchanged. Never use a gap alone to authorize volunteer release.

For the next advisory revision, prompt for last guest radio confirmation when the balance reaches or passes zero. Escalate if clearance remains uncertain, including later possible guest entries, contradictory reports or an unusual discrepancy. Avoid a drive-through solely for a small negative balance when guest clearance is confirmed and no concerns remain. Validate against December 18 and 21 before changing the provisional negative-count rule below. No numerical tolerance chosen.

## Compare the advisory sensors with live HA readings

- [x] Verify the December 19 manual archive pair and replay December 18 and 19 from their season logs. Both dates have increasing daily ordinals from 1 without gaps or reversals. This does not establish perfect beam detection.
- [x] Implement the offline CSV comparison, sensor templates and synthetic tests. Record reconstructed and displayed forecasts separately.
- [ ] Verify live schedule, acknowledged offsets, sensor IDs and clock health. Capture actual switch history, last guest confirmation and LOR timing. Do not score unconfirmed nights as ground truth.
- [ ] Compare live and replay forecasts, including the first few minutes after a restart, late crossings, stalled exits and admission extensions. Keep existing dashboard cards during validation.

### Reproduce offline

Use Python with PyYAML and Jinja2. From the repository root in PowerShell, point $folder to the December 19 manual backup directory containing CarCounter and GateCounter. Write CSVs outside Git. The tool refuses to overwrite files.

```powershell
python tools/test_replay_clearance.py
$folder = 'G:\Shared drives\Seasonal Files\2026\Traffic\manual'
$car = Join-Path $folder 'CarCounter\CarCounter-2026-12-19-222446-551226.zip'
$gate = Join-Path $folder 'GateCounter\GateCounter-2026-12-19-223259-420279.zip'
foreach ($day in '2026-12-18','2026-12-19') {
    python tools/replay_clearance.py $day $car $gate "$env:TEMP\clearance-$day.csv" --cutoff 21:00
    if ($LASTEXITCODE -ne 0) { throw "Replay failed for $day" }
}
```

The replay uses verified official event streams and their daily ordinals for winter shows in Central Standard Time. It checks ZIP identity and hashes and rejects missing ordinals, duplicates, reversals and resets. It assumes normal scheduling and healthy telemetry. Both nightly summaries report zero extension. December 19 archived settings indicate Car offsets −1/+10 and Gate +10/+25 minutes. The two official logs stop at their recording windows. Manual manifest live totals of 1,115/1,119 differ from the December 19 official 1,114/1,113. Never substitute later live totals for earlier observations.

### Shadow model and decisions

[HA package](../ha/packages/park_clearance.yaml) · [Replay](../tools/replay_clearance.py) · [Tests](../tools/test_replay_clearance.py)

The trial starts at 8:30 PM local on show nights. The signed balance N comes from the canonical occupancy sensor. HA uses raw five-minute derivative rates in cars/second so exits remain observable after admissions close. Offline rates count events in the preceding 300 seconds through each observation, excluding the left endpoint. A zero with complete history is a measurement. Missing or nonpositive exit rates produce no ETA. Lane effects enter through measured flow only. No assumed Lane 2 multiplier.

- Baseline at admission close or now, whichever is later, adds N divided by exit rate.
- Before close, project N + (entry rate − exit rate) × seconds remaining. Fall back to N if the projection is nonpositive, the entry rate is missing or negative, or the entrance has been quiet over 120 seconds. Divide by exit rate and add to cutoff.
- After close, add N divided by exit rate to the latest of cutoff, last entrance and last exit. Suppress expired results, exit silence over 120 seconds and nonpositive balances. For a still-valid estimate use the later of that time and last entrance plus 13 minutes. This trial reference comes from the earlier 5 mph assumption. It is neither a measured minimum nor a straggler detector. Recheck it against more nights.
- LOR margin is 9:30 PM minus ETA in minutes. At zero or below, review extension manually. Missing forecasts require verification. Never rely on extra playlist time. The captain sees a hold advisory, radio check at zero and a drive-through prompt for a negative or unavailable count after closing. A stalled positive balance prompts a straggler check. These are provisional rules. No automatic release, schedule change or light control.

### Replay results, December 20 review

| Night and issue time | Balance | Baseline | Candidate | Candidate error, min |
| --- | ---: | --- | --- | ---: |
| Dec 18 9:00 PM | 13 | 9:02:30 | 9:11:45 | unknown |
| Dec 18 9:05 PM | 0 | — | radio check | unknown |
| Dec 18 9:07 PM | −3 | — | drive-through prompt | unknown |
| Dec 19 8:48:20 PM | 120 | 9:28:34 | 9:21:54 | +3.90 |
| Dec 19 8:56:46 PM | 89 | 9:16:29 | 9:13:44 | −4.27 |
| Dec 19 9:00 PM | 76 | 9:16:31 | 9:16:31 | −1.48 |
| Dec 19 9:06:43 PM | 48 | 9:16:43 | 9:17:09 | −0.85 |
| Dec 19 9:19:04 PM | 1 | 9:19:29 | verify | — |

Errors use forecast minus provisional 9:18 PM clearance on December 19. Negative is early. The CSV records original HA display times when known. At 8:56:46 and 9:06:43 the log includes one exit beyond the HA snapshot, at 8:56:44 and 9:06:43 respectively. Delivery timing is plausible but unverified. The last recorded December 19 entrance was 9:04:09 PM. On December 18 the final logged crossing at 9:17:59 followed a 359-second gap. The final signed log balance was −7. Neither the last beam crossing nor zero balance identifies the last guest.

### Live validation pending

After comparing local configuration, stage only the new package alongside traffic_analytics.yaml in /config/packages. Check HA configuration before reloading template entities outside the show. Verify sensor.msb_clearance_phase, sensor.msb_estimated_last_guest_exit, sensor.msb_lor_clearance_margin, sensor.msb_lor_advisory and sensor.msb_igloo_advisory in Developer Tools. No dashboard installation is required for shadow testing. Remove only the new package and reload templates to roll back.

Seven synthetic checks passed using plain Jinja2 and simulated HA state functions. This does not test HA startup, template scheduling or real derivative timing. HA last_changed can reflect reconnection or restored states. Verify those cases before operational use. Recorder snapshots should retain the original forecast and issue time even when the current ETA expires. No new persistent archive has been installed.

### Reference checks, Central time

| Time | Entered | Exited | Balance | Evidence |
| --- | ---: | ---: | ---: | --- |
| 8:48:20 PM | 1,100 | 980 | 120 | 1.77 in/min and 4.19 out/min. Unchanged count gives 9:29 PM. Net flow gives about 9:22 PM. |
| 8:56:46 PM | 1,111 | 1,021 | 90 | 1.57 in/min and 5.47 out/min. |
| 9:06:43 PM | 1,114 | 1,065 | 49 | Displayed ETA 9:17 PM. Last recorded entry at that point was 9:04:11 PM. |
| 9:19:04 PM | 1,114 | 1,113 | 1 | Last exit change 9:17:44 PM. Operator reported apparent clearance around 9:18 PM. |

The count fell by 30 in 8 minutes 26 seconds from the first snapshot to the second. That is about 3.56 cars/minute versus the initial five-minute net decline of 2.42. Test how quickly forecasts adapt. Later totals reached 1,115 in and 1,119 out. Staff and food truck movements can cross only one counting window. Preserve those records without treating the final beam event as the last guest.

## Queue after replay

1. **Travel and clearance.** Compare the baseline with rolling flow estimates and approximate FIFO trip durations. Test sensitivity to unmatched vehicles and thinning exit traffic. Score early predictions on additional nights before replacing the current model.
2. **Operator displays.** Check the deployed versions on Car Count Audit, Park Captain and ShowData. Show estimated last guest exit in local 12-hour time. Keep counts visible after closure. Label a historical estimate and its age when flow stops. Keep last entry and exit times on Audit. Keep LOR margin on Audit only. Test unavailable counters and late crossings.
3. **Lane 2.** Apply the operating record below. Verify the actual smoothing helper before evaluating advisory thresholds.
4. **Sign 2 to entrance.** Identify observable start and end events and collect timed samples. Keep this queue estimate separate from in-park travel and clearance.

## Operating record and decisions — December 20, 2026

All times are park local (America/Chicago). Preserve the original telemetry alongside the following analysis annotations.

| Show date | Lane configuration for replay | Evidence and action |
| --- | --- | --- |
| December 18, 2026 | Two lanes for the entire show | Greg confirmed the physical configuration. Override the stale manual state for all analysis intervals that night. |
| December 19, 2026 | Two lanes, then one | Greg confirmed the new physical switch reports closure accurately. Field report places closure shortly after 8:30 PM. Retrieve the sustained ON → OFF transition from HA Recorder for `switch.lane_2_switch` before assigning an exact time. Exclude installation tests and unavailable states. Leave the uncertain interval unclassified until verified. |

### Measuring the effect of Lane 2

Compare entry and exit rates separately, in cars per minute. Net drain is exits minus entries. With steady exits, a drop in entries increases drain automatically. Test separately whether exit throughput changes. Compare similar occupancy and arrival demand, track time since the lane change and allow for travel between counters. A lane closure can coincide with falling demand. A single transition cannot establish causation.

### Park Captain display and signs

- Use **Lights Out Target** for the scheduled LOR end (normally 9:30 PM). LOR finishes the current song and then runs a one-minute shutdown sequence. Actual lights out varies with the playlist. Record it separately when observed. Compare predicted last guest exit with the scheduled target without assuming extra song time. Keep admission cutoff separate.
- Once validated, consider **In-Park Drive Time** for public signs. Predict the entrance-counter to exit-counter duration for a vehicle entering now. Score predictions against later matched trips before publishing. Suppress stale or unreliable estimates.
- Bridge-to-entrance queue time remains unknown. Collect timed observations and test its dependence on lane configuration, intake and in-park conditions separately. Exclude it from the in-park estimate.

## Draft procedure for Park Captains and volunteers

### Before opening and throughout the shift

**Keep the counter beams clear at all times.** Remind volunteers at the shift briefing, at each change of personnel and again during closing. Repeat the reminder whenever someone approaches the beams.

> Please walk around the counters. Never cross between the sensors at the entrance or exit, even between cars. Keep clear until the last vehicle has passed and continue to use the route around the sensors afterward.

Someone crossing while a vehicle passes can interfere with the count. The timing of a crossing can affect both the estimated number of cars remaining and the predicted last guest exit. Tell the Park Captain immediately if a crossing occurs, including which counter and approximately when.

### Volunteers leaving the park

**Never drive against the direction of guest traffic while the show is running or guests remain in the park.** Drive through the park with traffic or take the shortcut through the woods and merge with traffic by the Snow Storm display. This still applies after admissions close while guests are finishing the route.

### During a slowdown

Check the exit camera and radio the Igloo. Ask whether traffic is backing up, a guest needs assistance or there is another reason cars are stopping. If the route is clear, keep conversations brief so vehicles can move on. A change in exit rate alone cannot identify a cause.

### At closing

1. Keep the existing radio check. Radio the make, model and color of the last guest vehicle entering the park to the Igloo. Update the description if another guest enters afterward.
2. Use the estimated last guest exit to plan staffing. Compare the vehicle seen leaving with the radio description. A vehicle can stop or fall behind the last one admitted.
3. If the count, radio report or observations disagree, alert the Park Captain. Keep Igloo volunteers in place while the captain checks for stragglers. If guest clearance remains uncertain, arrange a drive-through with the flow of traffic.
4. Before releasing the Igloo volunteers, the Park Captain obtains radio confirmation that the identified last guest vehicle has exited and resolves any outstanding concerns. If the vehicle cannot be confirmed, hold the volunteers and verify the route by drive-through. A forecast time or zero count alone cannot confirm clearance.

### Feedback and purpose

The estimates are under development and will be refined as observations come in. Email Greg about unusual results. Include the date, approximate time, location, what the display showed and what actually happened. Mention any known beam crossing or late vehicle.

The system helps Park Captains see how the park is clearing and reduces guesswork for Igloo volunteers. A longer-term goal is to give guests waiting in line better information about the drive through the park. Highway queue time remains a separate measurement.

## Development and rollout notes

1. Prioritize the Car Count Audit decision about extending the LOR player independently of admissions.
2. Give the Park Captain and kiosk the estimated last guest exit. Develop a drive-through advisory for unexplained discrepancies. Validate against December 18 stragglers and December 19 apparent clearance before setting numerical thresholds. Keep volunteer release manual.
3. For the later procedure rollout, verify the feedback address, add the final procedure to the Seasonal Files procedures folders and email the Park Captains. The draft above has not been distributed.

## Exit slowdown trial — December 20

[Sensor package](../ha/packages/exit_slowdown.yaml) · [Conditional Park Captain card](../ha/dashboard/exit-slowdown-card.yaml) · [Tests and replay](../tools/test_exit_slowdown.py)

While admissions are open, sample the cumulative Gate count each minute, including minutes with zero exits. Use canonical occupancy to reject unhealthy data. Keep 14 prior samples. At 80 or more cars, compare the latest three minutes and the previous overlapping three minutes with a common ten-minute period immediately before both windows. Require at least 30 exits in that reference period. A drop of 40% or more in both checks starts one Slowdown episode. With a steady five cars/minute, a full stop triggers on the third zero minute. Hold the original reference until both checks reach 80% of that rate. Low occupancy or closed admissions ends the warning. Counter resets, missing samples and invalid counts interrupt the comparison and require new history. These thresholds are trial settings. No inference about volunteer behavior or Lane 2 follows from a slow exit rate alone.

| Date | Start–end, PM Central | Balance at start | Reference → recent cars/min |
| --- | --- | ---: | ---: |
| Dec 18 | 5:41–5:44 | 119 | 5.0 → 1.00 |
| Dec 18 | 6:01–6:03 | 130 | 4.9 → 2.67 |
| Dec 18 | 6:45–6:59 | 130 | 5.1 → 3.00 |
| Dec 18 | 7:35–7:37 | 162 | 4.2 → 2.33 |
| Dec 19 | 5:27–5:29 | 116 | 3.0 → 1.33 |
| Dec 19 | 5:54–5:57 | 124 | 4.8 → 1.33 |

These are simulated alerts based on recorded crossings and normal 5–9 PM admissions. Check the exit camera and radio reports at these times before tuning, especially the early 5:27 PM period when exit flow was still developing. Run `python tools/test_exit_slowdown.py` for synthetic checks or append `2026-12-19 $car $gate` with the archive paths above, substituting December 18 as needed.

Pending live validation, stage exit_slowdown.yaml alongside traffic_analytics.yaml, check HA configuration and reload templates outside show hours. Verify sensor.msb_exit_flow_watch and its rate attributes after warm-up. The card is a standalone manual card for the Park Captain dashboard. It remains visible during Slowdown only. No sound, push messages or repeated reminders. Neither the warning clearing nor normal flow replaces the closing radio check.

### Camera review in progress — counter timing, December 18–19

Use park local time. Compare the exit, Igloo and upstream views before, during and after each gap. Verify the camera clock against observed crossings. The times below come from adjacent ExitLog timestamps, not video. For each trial warning, select the longest gap intersecting its two overlapping three-minute windows (four minutes combined). The final column measures how long after the next recorded exit the trial warning would start. It does not measure queue recovery.

| Date | Trial warning | Gap between recorded exits | Seconds | Delay after next exit |
| --- | --- | --- | ---: | ---: |
| Dec 18 | 17:41 | 17:38:50–17:40:47 | 117 | 13 s |
| Dec 18 | 18:01 | 17:57:57–17:59:14 | 77 | 106 s |
| Dec 18 | 18:45 | 18:43:17–18:44:30 | 73 | 30 s |
| Dec 18 | 19:35 | 19:31:49–19:32:58 | 69 | 122 s |
| Dec 19 | 17:27 | 17:22:37–17:26:02 | 205 | 58 s |
| Dec 19 | 17:54 | 17:50:46–17:53:35 | 169 | 25 s |

During the December 18 warning from 18:45 to 18:59 the logs show 66 entries and 56 exits, including a second gap from 18:48:55 to 18:50:11. A persistent warning does not mean continuous stoppage. Check for vehicles waiting upstream, a stationary vehicle across the beams, free road with no arrivals or visible crossings absent from the log. Do not infer conversations from a gap.

For closing review check December 18 at 21:06:14–21:11:09 and 21:12:00–21:17:59. On December 19 compare the 21:04:09 entrance with the last recorded exits at 21:17:00 and 21:17:44. Identity and radio confirmation remain outstanding.

Next trial only after visual checks: evaluate a separate prolonged-silence condition with healthy counters, established exit flow and high occupancy. Compare its timing with the existing rate warning and suppress duplicate notifications. No threshold change yet.

### First camera comparison, December 20

- [x] Sample two D16 clips, the D3 and D11 short exports and D5 against the archived logs. Use the burned-in local clock. The D16 file labeled 17:40:09–17:40:20 actually begins around 17:38:13 and runs 127 seconds. The D3 and D11 part1 exports labeled 18:40–19:05 begin at 19:03:10 and 19:03:19 respectively.
- [ ] Check D3 and D11 during the six gaps and the additional 18:48:55 gap. Complete the closing review with the last guest radio record before scoring clearance.

December 18 observations from sampled frames

- D16 shows open pavement near the camera through much of the 17:38:50–17:40:47 gap. Another vehicle approaches by 17:40:16. Coverage ends before the recorded exit. This view cannot establish what happened at the gate.
- D16 shows a queue at 18:50:11 and the leading vehicle advancing by 18:50:17. Exit 431 has a 75.934 s interval, 70.635 s passage and 67.382 s A-to-B delay. The six-second clip covers only the end of the gap and subsequent movement.
- D3 shows an outbound vehicle waiting as a bus crosses its path. It moves forward as the bus clears. The timing agrees with exit 491 at 19:03:28 (28.222 s passage, 24.992 s A-to-B). The next two exits follow at 19:03:33 and 19:03:38. D11 shows vehicles advancing through the Igloo during this period. This example falls outside the warning and illustrates a possible delay at the gate itself.

For each earlier gap, compare the ending record's TimeToPass_ms with timeBetweenCars_ms. Passage times in table order are 3.638, 66.174, 63.143, 3.770, 4.395 and 73.153 seconds. Review D3 first for long passages. For short passages check upstream spacing on D16 and D11 alongside D3. Passage time becomes available on completion, so use it for retrospective diagnosis. Keep the live message neutral and thresholds unchanged.

December 19 D5 samples from 18:30–18:32 show both sides of food collection in use. The three full minutes have 5, 3 and 6 entries and 5, 4 and 4 exits. These counts measure different groups. Use lane status for intake and allow reordering when matching vehicles. Do not infer a travel time from these totals.

### December 20 follow-up on the 33 camera exports

- [x] Sample both additional December 19 D16 clips. Seven exports sampled in total. The other 26 exceeded the 256 MiB download limit. Four D3 previews checked were still processing.
- [ ] Next review D3 and D11 for the closing crossings and compare with the last vehicle description radioed from entry. Check the six warning windows above before tuning alerts.

D16 shows an approaching vehicle during 17:51:50–17:51:59 within the 169 s exit gap. This upstream view ends about 23 s before the estimated start of the passage logged at 17:53:35. The closing clip covers 21:18:28–21:20:33, starting 44 s after the final logged exit. Four-second samples show pedestrians and no moving vehicles on this stretch. Neither clip establishes a beam crossing or confirms clearance.

For retrospective review, assuming completion-to-completion intervals, subtract TimeToPass_ms from timeBetweenCars_ms to estimate the interval before the ending passage. The six estimates in table order are 113.676, 10.959, 9.774, 65.381, 200.903 and 96.156 seconds. These intervals cannot establish empty pavement. The 17:53:35 record includes both a long preceding interval and a 73.153 s passage with only 0.705 s A-to-B delay. Compare with December 18 at 18:50:11 where A-to-B alone took 67.382 s. Keep the live alert neutral and check the camera before attributing a cause.

**Closing decisions** (local time, signed balance from replay)

- December 19 at 21:00 the forecast was 21:16:31, 73 s early against the last logged exit. At 21:06:43 the forecast was 21:17:09, 35 s early. The 21:17:44 crossing left 12 min 16 s before the assumed 21:30 Lights Out Target. Neither forecast indicated a player extension. Final balance was +1. Pairing the 21:04:09 entry with the last two crossings gives candidate durations of 12 min 51 s and 13 min 35 s. Neither is a verified match.
- December 18 the 21:05 replay showed zero. Seven more exits followed at 21:06:03, 21:06:09, 21:06:14, 21:11:09, 21:11:56, 21:12:00 and 21:17:59. The final crossing came 12 min 59 s after that zero and the balance ended at −7. Vehicle roles remain unresolved.
- Compare forecasts with recorded crossings separately from confirmed last guest exits. Keep the radio check before releasing Igloo volunteers. If the description or counts cannot be reconciled, request a drive-through. Never use zero alone as a release signal.

## Separate maintenance

Confirm both overnight HA ZIPs for December 19 after the December 20 verification run. Manual copies passed. Track automation UI migration separately. Reopen firmware work only for a reproducible counter issue.

## Handoff rule

At each stopping point update the active checklist, evidence, decision and next task in this file. Keep design history in the linked analysis. Start the next session with the first unchecked item.
