# Park captain show-night runbook

| When | What to check or do |
| --- | --- |
| Before warm-up | Confirm the local date, radio ON time, gates-open time, nominal close and tonight’s extension. A 6 PM close from testing needs correction for a normal 9 PM night. Check Force Close and weather closure against the actual park decision. |
| At 4:30 PM | On a scheduled night, verify radio, marquee and car-counter arches. With overlays enabled and slot 9 set to Both / Pre-show, look for GATES OPEN IN on both signs. Traffic resets follow the public opening anchor and configured counter offsets. |
| At 5 PM | Check public-open state, fresh bridge controls and operational rotation. Compare entrances and exits against the camera views. Departures naturally lag arrivals. |
| Before extending | Use both highway camera views and in-park occupancy. Enter the extra minutes before cutoff, check the displayed entry deadline and adjust LOR separately. Confirm both counters report the extension and their effective end minutes. |
| Clearing the line | Select Clearing queue while guests already in line may enter. The signs show ALREADY IN LINE? / YOU MAY ENTER. Select Closed when admission actually stops. |
| Weather closure | The weather switch commands both signs to show CLOSED / WEATHER while master overlays are enabled. Clear it deliberately when the weather closure ends. |
| End of night | Verify radio and projector shutoffs against their individual extended times. At local midnight the extension clears. Keep the counter records for reconciliation. |

**If both signs are blank or showing LOR**, read Sign Schedule, Bridge Online, Controls Fresh, Sign Bridge Error and each sign’s activity. A connected bridge can legitimately release both signs during Force Close or outside eligible hours. Verify the intended admission decision before changing Force Close.

**If a counter fails**, record the local time, last credible total, device identity and storage warning. Check heartbeat and the device’s persistence/export health. Use the cameras for traffic decisions while diagnosing. A stale total or unavailable highway wait estimate is insufficient evidence for a count correction. Preserve SD logs and reconcile actual arrivals or departures before considering a manual correction.

[Extension procedure](warmup-extension.md) · [Counter diagnostics](../firmware-interface/expected_topics.md) · [Sign behavior](signs.md)

When verifying an extension, use the device acceptance procedure for each counter. [Car Counter](https://github.com/Gregovate/MSB-Car-Counter-2024/blob/main/docs/Coordinated_Release_9.md) · [Gate Counter](https://github.com/Gregovate/MSB-Gate-Counter-2025/blob/main/docs/Coordinated_Release_9.md).

[Three-repository main baseline and opening-night checks](friday-system-check.md).

## Cars in park during slow and busy shows

On Sunday, November 29, 2026, the kiosk showed both counters online and receiving heartbeats while Cars in park, Park Traffic and In-Park Travel were unavailable. At 7:27:12 PM Central, Car published 573 official and live entries. At 7:27:37 PM, Gate published 545 exits and a null balance. The two samples imply 28 cars, with 25 seconds between readings. The broker snapshot does not establish which entrance sample Gate accepted. Passage debug was off and is unnecessary for this check.

**Occupancy fallback (staged for field verification).** The kiosk and audit screen should share one occupancy value and show its source. Prefer a fresh Gate balance. If it is missing, use fresh official entries minus eligible exits for the same show date and their respective counting windows. Label the result **Calculated** and show both sample times and the Gate warning. During startup or a counter reset, verify the exit baseline before subtracting. If either input expires or belongs to another show, show **Unknown**. Suspend dependent estimates until inputs recover. Resume the Gate source automatically on a valid fresh sample. Preserve a negative discrepancy for investigation. Keep original totals intact.

| Replay before release | Passing result |
| --- | --- |
| Slow Sunday–Thursday with several minutes between cars | Fresh heartbeats keep an unchanged count current. A quiet road alone never makes occupancy expire. Zero departures in the rate window never produces a divide-by-zero trip estimate. |
| Typical Friday/Saturday and a burst busier than opening weekend | Entries and exits can arrive close together or in either order. Both screens converge to the same balance after updates settle. Show fill and drain rates separately. |
| November 29 sample, followed by Gate recovery | Both screens show 28 calculated, with source times, then return to Gate without a reset or manual switch. |
| Disconnect, stale retained sample, date rollover or delayed Gate reset | Preserve provenance and age. Never present yesterday’s exits, a stale value or an invented zero as live occupancy. |

A count describes tracked vehicles inside the park. A queue to the bridge measures demand outside; a backup from the igloo to Candyland can delay guests even when the final stretch to the gate is clear. Compare trip predictions with timed drives from a named starting point. On November 28 the reported drive from food collection at 6:39 PM to exit took about 30 minutes, with roughly 150–157 cars reported inside. This is one field observation. The first two nights were typical busy nights, and higher-volume operation still needs verification.

### Provisional park traffic ratings

Use the following occupancy buckets as the working baseline while the traffic model is being evaluated. They describe traffic inside the park.

| Cars in park | Baseline rating |
| ---: | --- |
| 0–100 | LIGHT |
| 101–145 | MODERATE |
| 146 and above | BUSY |

At 129 cars the baseline is MODERATE. Compare the entry and exit rates in cars per minute alongside the balance. When entries exceed exits the park is filling; when exits exceed entries it is draining. The same occupancy can occur in either condition. The rate thresholds and any rule for changing the rating based on those rates remain open. These provisional buckets do not establish which rule is deployed on the signs or kiosk. Missing or negative occupancy has no bucket.

### Original show-night MQTT count flow

In the 2025 show, every accepted entrance caused Car Counter to publish that night's running entrance total to Gate Counter over MQTT. Gate used the received value directly: **cars in park = latest nightly entrance total − Gate's nightly exit total**. Receiving the same entrance total twice therefore did not add a car. A Gate exit reduced the balance even during a lull at the entrance. Gate reported the resulting balance back to the system.


### November 30 counter release

From Show Controls run `tools/Prepare-NightlyCounters.ps1` on the show laptop to fetch both reviewed firmware branches and compile both ESP32 images. The script stops on a failed build and never uploads. Use your usual PlatformIO upload procedure on each device during the maintenance window. Run `tools/Install-NightlyTraffic.ps1` to back up and copy the analytics package and update the existing audit and kiosk cards. The installer uses your normal HA browser login. Restart Home Assistant after a successful configuration check.

Gate publishes the official exit snapshot after its own scheduled reset. Before that reset a missing Gate balance has no verified exit fallback. The fallback requires both devices' current dated official totals. The three timings under the Gate camera come from one accepted exit. “Both broken” sums the intervals when both debounced beams were blocked. Gate's configured minimum applies to its B-duration acceptance check. The overlap is an observation for tuning, and publishing it changes no acceptance threshold.

The kiosk and audit view retain the existing trip model. Fifteen minutes below 80 cars and 45 minutes at very low exit flow are model assumptions. A calculated occupancy can restore a missing input; it cannot establish the accuracy of a public trip estimate. External queue wait and in-park trip time are separate. No website or public trip-time slot is enabled by this release.

During an open show Home Assistant posts one persistent notification if occupancy stays unavailable for two minutes. It clears the notification on recovery or show closure. A negative number remains visible for reconciliation. The notification diagnoses missing telemetry; the original entrance and exit totals remain available for the end-of-night audit.

On the Car Count Audit screen the Central Time clock beside occupancy includes seconds.
At admissions close the display switches to Clearing. It subtracts live Gate exits from
dated official entrances, allowing for any pre-opening exits since the Gate reset.
Home Assistant learns this difference from matching Gate heartbeat and official exit
snapshots while admissions are open and restores the dated baseline across restarts.
The last accepted exit can reduce one car to zero even after official logging ends.
A missing baseline or expired input makes occupancy unavailable. Install before opening
so Home Assistant can observe the current show's baseline.
