# Traffic analysis and park clearing

## Recovery status, December 19, 2026

The December 2025 traffic review discussed travel-time bands of 15, 20, 25 and 30 minutes and pressure based on occupancy and the difference between arrival and departure rates. The original integral equations, windows and calibration from MSB Traffic Flow Analysis 2025 remain unverified. Preserve the original source and a worked example when recovered. Do not infer those settings from this year's dashboard.

### Historical comparison to reproduce

The December 14, 2025 discussion reported the following results. The original logs and calculation methods still need verification before using these figures for calibration.

| Night | Lanes | Entries | Mean occupancy | Peak occupancy | Exits/hour | Median trip |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Dec 6, 2025 | 2 | 1,133 | 137 | 173 | 259 | 33 min |
| Dec 13, 2025 | 1 | 1,049 | 109 | 142 | 254 | 25 min |

Two nights alone cannot establish the effect of opening Lane 2. Recover the reporting window, how trips were matched and how occupancy was averaged.

## What runs today

- [Home Assistant analytics](../ha/packages/traffic_analytics.yaml) derives five-minute rates from the live cumulative entry and exit counters. The raw rates are cars per second. Multiply by 60 for cars per minute.
- The published per-minute sensors return zero outside admissions. The flow delta also depends on the Gate analytics window. `sensor.msb_flow_delta_smoothed_cars_min` copies the flow delta and adds no smoothing.
- [Car Count Audit installer](../tools/Install-ParkClearing.ps1) uses the raw rates. Before cutoff it assumes today's current occupancy persists until cutoff. After cutoff it divides remaining occupancy by the recent exit rate. The target is fixed at 9:30 PM local time. The card does not operate the gate or control Light-O-Rama.
- Keep live monitoring available after admissions close. Keep official counting windows, admissions and show shutdown independent. Confirm the last guest exit with the captain and cameras. A count reaching zero alone cannot establish clearance.

## Replay case for a future forecast

December 19 at 8:48:20 PM Central. The audit showed 1,100 entries, 980 exits, 120 remaining, 1.77 entries/min and 4.19 exits/min. Admissions were scheduled to end at 9 PM.

| Scenario | Cars at cutoff | Estimated finish |
| --- | ---: | ---: |
| Installed card, unchanged occupancy | 120 | 9:29 PM |
| Proposed constant net flow until cutoff | about 92 | about 9:22 PM |

The second scenario integrates a constant net rate over 11 minutes 40 seconds. The calculation is `120 + (1.77 - 4.19) * (11 + 40/60) = 91.77` cars. Both scenarios assume steady departures after cutoff. Neither time is an observed final exit. The constant net flow example is a proposed comparison only.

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
