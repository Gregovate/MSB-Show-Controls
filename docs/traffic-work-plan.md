# Traffic prediction work plan

December 19, 2026 · MSB Show Controls · [Design, source evidence and operating assumptions](traffic-flow-analysis.md)

**Decision for the park captain** — Will the last guest finish before scheduled shutdown, or should we extend the show for guests already inside? Admissions are a separate decision. Keep control manual.

## Next task — replay December 19 offline

Use the two verified manual ZIPs from December 19. Read Car EnterLog.csv and Gate ExitLog.csv locally. Keep raw production data outside Git. Check the actual log fields, clock basis, reset times and acknowledged offsets before joining events. Identify any missing records. A late entrance counter crossing alone does not establish that admissions were extended.

- [ ] Reconstruct occupancy from event increments on aligned baselines. Preserve signed balances. Flag resets, gaps and corrections. Check against the snapshots below and explain discrepancies.
- [ ] Produce a timestamped CSV comparing the unchanged-count forecast, the net-flow projection until cutoff, and the operational estimate where recorded. Use only information available at each prediction time. Record missing rates explicitly. Distinguish actual HA readings from reconstructed rates.
- [ ] Report forecast error in minutes, with early estimates negative. Separate time before and after gate closure. Mark the roughly 9:18 PM observation as provisional. Confirm guest clearance independently with cameras or captain records before using the night for calibration.
- [ ] Commit the replay command, synthetic tests and a short results table here. Record any missing input and the next action. No live deployment required.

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
2. **Operator displays.** Check the deployed versions on Car Count Audit, Park Captain and ShowData. Show estimated last guest exit in local 12-hour time. Keep counts visible after closure. Label a historical estimate and its age when flow stops. Keep last entry and exit times on Audit. Omit required rates and margin messages. Test unavailable counters and late crossings.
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

### At closing

1. Keep the existing radio check. Radio the make, model and color of the last guest vehicle entering the park to the Igloo. Update the description if another guest enters afterward.
2. Use the estimated last guest exit to plan staffing. Compare the vehicle seen leaving with the radio description. A vehicle can stop or fall behind the last one admitted.
3. If the count, radio report or observations disagree, alert the Park Captain. Keep Igloo volunteers in place while the captain checks for stragglers. If guest clearance remains uncertain, arrange a drive-through with the flow of traffic.
4. The Park Captain confirms clearance and releases the Igloo volunteers. A forecast time or zero count alone cannot confirm clearance.

### Feedback and purpose

The estimates are under development and will be refined as observations come in. Email Greg about unusual results. Include the date, approximate time, location, what the display showed and what actually happened. Mention any known beam crossing or late vehicle.

The system helps Park Captains see how the park is clearing and reduces guesswork for Igloo volunteers. A longer-term goal is to give guests waiting in line better information about the drive through the park. Highway queue time remains a separate measurement.

## Development and rollout notes

1. Prioritize the Car Count Audit decision about extending the LOR player independently of admissions.
2. Give the Park Captain and kiosk the estimated last guest exit. Develop a drive-through advisory for unexplained discrepancies. Validate against December 18 stragglers and December 19 apparent clearance before setting numerical thresholds. Keep volunteer release manual.
3. For the later procedure rollout, verify the feedback address, add the final procedure to the Seasonal Files procedures folders and email the Park Captains. The draft above has not been distributed.

## Separate maintenance

Confirm both overnight HA ZIPs for December 19 after the December 20 verification run. Manual copies passed. Track automation UI migration separately. Reopen firmware work only for a reproducible counter issue.

## Handoff rule

At each stopping point update the active checklist, evidence, decision and next task in this file. Keep design history in the linked analysis. Start the next session with the first unchecked item.
