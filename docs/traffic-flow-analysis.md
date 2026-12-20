# Traffic analysis and park clearing

## 2025 design recovered from the original traffic project

### What the two counters measure

Greg designed the reset times to exclude predictable non-guest movements before doing any traffic math. The times below describe December 2025. Use the current HA settings and the offsets acknowledged by each device for any new replay. Never apply the old times as firmware constants.

| 2025 local time | Operating decision | Reason |
| --- | --- | --- |
| 4:59 PM | Reset Car daily entries | Exclude setup traffic and capture the first admitted guests. |
| 5:00 PM | Open admissions | Public start of the normal LOR show. |
| 5:08 PM | Reset Gate daily exits | Let operations volunteers leave before guest exits are expected. Retain entries already recorded. |
| 9:00 PM | Close admissions under the normal schedule | Switch to LOR ShowClosed with the sign closed. |
| 9:10 PM | End the normal Car recording allowance | The entrance counter is several hundred feet beyond admission. Cars already in line can still reach it. |
| 9:30 PM | Normal end of ShowClosed | Extending this sequence can keep the show running for guests already inside. In 2025 Greg described exit monitoring as open-ended. |

Between resets, the previous Gate total can still be present. For replay, count fresh entries from the Car reset, exclude pre-reset exits and label the exit baseline pending until the Gate reset is verified. Never subtract yesterday's Gate total or erase the first eight minutes of entries. Distinguish a late counter crossing from a late admission. For example, the 9:04:11 PM entry count change on December 19, 2026 is compatible with an on-time gate closure.

### Recovered measurements

1. **Occupancy.** The 2025 analysis used cumulative entries minus cumulative exits on aligned baselines. A rising balance means the park is filling. A plateau can occur at either high or low throughput.
2. **Trip duration.** Pair daily entrance ordinal k with daily exit ordinal k for the same show. Subtract the entrance timestamp from the exit timestamp. This estimates travel time under approximate first-in, first-out order. A missed event or unmatched volunteer can shift all subsequent pairs. Lane merges can reorder vehicles. Report unmatched records and implausible durations. The 13-minute reference at 5 mph was an operating assumption. Early December 6 pairs were reported around 10 to 13 minutes.
3. **Headway.** Measure seconds between successive cars at each counter. The December 6 discussion reported entry gaps near 10 seconds before occupancy passed 150. Check for sustained short gaps and whether exits keep pace. Do not infer the highway queue length from a beam alone.
4. **Net flow.** Entry rate minus exit rate in cars/minute measures change in occupancy. The recorded HA entity `sensor.msb_flow_smoothed` was named MSB Flow Smoothed 5 min Average. A 2025 state dump shows -0.52 cars/min, age coverage 0.83 and a valid source. The exact helper configuration and averaging method still need verification.
5. **Opening period.** A delayed first exit is expected. The cold-start discussion proposed waiting for a meaningful exit sample before using the rate for congestion warnings. A couple of early exits cannot support a reliable full-route forecast.

### Integral and replay

The cumulative balance and ordinal matching are documented in the original conversations. The following equation restates that balance mathematically. The original integral code, numerical method and any additional calibration remain unverified.

`N(b) = N(a) + integral from a to b of [entry_rate(t) - exit_rate(t)] dt`

Use minutes with cars/minute. For event logs within one valid interval, the exact change is the number of entries minus exits. For example, from about 8:17 to 8:48 PM on December 19, 2026, entries rose from 990 to 1,100 and exits from 828 to 980. The resulting balance is 162 + 110 - 152 = 120. That verifies the arithmetic only. The forecast must estimate *future* rates separately.

### Source index

Original conversations in MSB Traffic Flow Analysis 2025, accessible to project members.

- [Traffic reset analysis](https://chatgpt.com/c/69385b51-3ba0-8331-b465-9aac853b139e) covers staggered baselines, the distance to the counter, LOR and ShowClosed.
- [Traffic flow analysis](https://chatgpt.com/c/69330cb5-3190-8331-9610-e70095cdf550) covers the cumulative balance, ordinal matching and headway.
- [Intake lane efficiency comparison](https://chatgpt.com/c/693ee15e-cc5c-832a-bd4a-ae1a537a28c8) compares the two Saturdays.
- [Sensor inventory request](https://chatgpt.com/c/693f3094-86f8-8329-917c-69841958d570) contains the historical smoothed-flow reading.
- [Cold-start problem explanation](https://chatgpt.com/c/6940963b-f9f4-8330-95a0-6a448538ec81) discusses delayed exits and sample size.
- [Operational observations](https://chatgpt.com/c/693df8e6-fa94-8332-9f7a-a40c996e2a48) relates exit bursts to traffic conditions.

### Historical comparison to reproduce

The December 14, 2025 discussion reported the following results. The original logs and calculation methods still need verification before using these figures for calibration.

| Night | Lanes | Entries | Mean occupancy | Peak occupancy | Exits/hour | Median trip |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Dec 6, 2025 | 2 | 1,133 | 137 | 173 | 259 | 33 min |
| Dec 13, 2025 | 1 | 1,049 | 109 | 142 | 254 | 25 min |

The earlier December 6 analysis reported 1,131 entries and 1,118 exits with 1,118 ordinal pairs. The later comparison used 1,133 entries and Gate InParkCars for occupancy. Reconcile the two-entry difference against the original exports and time windows before calibration. Determine how the occupancy samples were weighted. Two nights alone cannot establish the effect of opening Lane 2.

## What runs today

- [Home Assistant analytics](../ha/packages/traffic_analytics.yaml) derives five-minute rates from the live cumulative entry and exit counters. The raw rates are cars per second. Multiply by 60 for cars per minute.
- The published per-minute sensors return zero outside admissions. The flow delta also depends on the Gate analytics window. `sensor.msb_flow_delta_smoothed_cars_min` copies the flow delta and adds no smoothing. Flow Health and Lane 2 Advisory read the separate `sensor.msb_flow_smoothed`. Both use a zero fallback, which can mask a missing helper. Verify the live helper's source, window and availability before changing thresholds.
- [Car Count Audit installer](../tools/Install-ParkClearing.ps1) uses the raw rates. Before cutoff it compares the current balance with a projection using recent net flow when both rates are usable. After cutoff it divides remaining occupancy by the recent exit rate. The target is fixed at 9:30 PM local time. The card does not operate the gate or control Light-O-Rama.
- Keep live monitoring available after admissions close. Keep official counting windows, admissions and show shutdown independent. Confirm the last guest exit with the captain and cameras. A count reaching zero alone cannot establish clearance.

## Replay case for a future forecast

December 19 at 8:48:20 PM Central. The audit showed 1,100 entries, 980 exits, 120 remaining, 1.77 entries/min and 4.19 exits/min. Admissions were scheduled to end at 9 PM.

| Scenario | Cars at cutoff | Estimated finish |
| --- | ---: | ---: |
| Installed card, unchanged occupancy | 120 | 9:29 PM |
| Proposed constant net flow until cutoff | about 92 | about 9:22 PM |

The second scenario integrates a constant net rate over 11 minutes 40 seconds. The calculation is `120 + (1.77 - 4.19) * (11 + 40/60) = 91.77` cars. Both scenarios assume steady departures after cutoff. Neither time is an observed final exit. The trend comparison was added to the installer later that evening.

For historical intervals with reliable counters, compute the actual change from entry increments minus exit increments. Split at resets and flag missing data or corrections. Avoid integrating overlapping smoothed rates to reconstruct counts when the cumulative counts are available.

## December 19, 2026 field observation

The operator reported that the park appeared clear around **9:18 PM Central**, matching the earlier 9:18 PM forecast to the minute. That left about 12 minutes before the 9:30 PM shutdown target. This is one provisional observation.

| Audit evidence | Local time or count |
| --- | --- |
| Last entrance count change | 9:04:11 PM |
| Last exit count change visible in the snapshot | 9:17:44 PM |
| Live totals at 9:19:04 PM | 1,114 in, 1,113 out, balance +1 |
| Revised ETA on that snapshot | 9:20 PM |

The last count changes were 13 minutes 33 seconds apart. They do not establish an individual trip time. The last displayed exit change was 16 seconds before the earlier forecast. Neither the identity of the final guest nor the cause of the remaining balance is confirmed. Preserve the raw counts. When the route appears clear but a small balance remains, ask the captain to verify clearance before shutdown. Evaluate forecasts at their original issue times so later recalculations do not overwrite them.

### Non-guest traffic and quiet exits

One food truck arrived around 4:30 PM, before the entry count started, and left during the show. Its arrival was excluded from the 1,114 entries. If the Gate Counter registered its departure, the truck reduced the entry-minus-exit balance by one. This would move the balance toward negative territory and cannot by itself explain the observed +1. The operations volunteer truck below was a separate vehicle.

Expect occasional unmatched movements by vendors and volunteers. Keep the original totals and annotate known events. A small residual of either sign alone cannot establish guest presence, guest clearance or counter accuracy. Do not apply a fixed correction or require an exact zero. Use the forecast for planning and have the Park Captain confirm the last guest has cleared.

At 9:24 PM both counters reported online with heartbeats. At 9:25:01 PM the audit still showed 1,114 entries and 1,113 exits, with the last exit count change at 9:17:44 PM. The operator identified the truck at the exit around 9:25 PM as the operations volunteer closing the park. Other volunteers could depart later, including people who arrived before show counting began. Do not treat this truck as the final guest or infer the cause of the +1 balance. The image alone does not confirm the truck's eventual count.

The audit, Park Captain and ShowData displays now anchor post-cutoff clearance to the latest exit count change when it follows the last entry. Once that estimate passes or the exit count has been unchanged for over 120 seconds, the display labels the estimate as historical and requests verification. This is recalculated from the available rate, not a stored forecast. With no usable rate, show the last exit count change if available. Raw counts cannot distinguish guests from staff. Reinstall the three displays together with `tools/Install-ParkClearing.ps1 -AllDashboards`.

## Validation still needed

Record the actual last admission, count at cutoff, five-minute exit totals through clearance, final guest exit and actual show shutdown. Compare forecast errors using only data available at each prediction time. Check the last entrant's travel time and any slowdown as the park empties. Separate guest vehicles from volunteer departures. For December 18, 2026, annotate Lane 2 as physically open all evening despite the old manual HA status. Retain the original telemetry.
