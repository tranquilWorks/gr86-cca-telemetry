# Issued BOX · Recovery acquisition

Use this after the [healthy issued capture](README.md#issued-application), under an independently authorized A06 procedure. **No operation is authorized by this document.** Use the E9.11 issued application on the same identified unit and configuration. The bench image cannot supply the result. Keep the advisory disabled. Use two unambiguous pressure levels with different displayed tenths across each interruption. Retain the original continuous timeline, including intervals with no data or light.

## Six captures

The [preparation command](README.md#prepare-before-either-run) writes `outage-plan.json` with the six labels and instrument bindings. Use both `at_hello` and `after_hello` in that order for each row, proceeding down the table. Keep the original logger boot and clock until the instruments confirm a real reset.

| Mode | Stimulus and required evidence | Optical outcome |
|---|---|---|
| `retained` | Interrupt F1, record a logger reset, track J705 and confirm BOX logic power and reset remain valid | A visible invalid message, followed by fresh pressure from the new logger boot |
| `power` | Interrupt F1, confirm J705 and BOX rail loss and both resets | Confirm darkness after loss, no old number or LOW on startup, then fresh pressure on a changed boot |
| `traffic` | Interrupt only the link at the BOX, with both supplies continuously good and no reset | A visible invalid message, followed by a fresh post-gap number on the **same** logger boot |

The cut occurs at or after the previous HELLO end within two common timing errors for `at_hello`. For `after_hello` use a clearly later cut, separated by more than two analyzer errors and still within the 1.8 s HELLO interval. Retain the old sample and actual HELLO. Record any manual intervention. Any unobservable, ambiguous or missing required signal keeps the result on hold.

## Original files

For each plan label create one matching subdirectory under the external capture directory, for example `originals/retained-at_hello/`. Retain **eight files per directory**. Each channel has a native original `.bin` (preserve exact instrument or camera file bytes) and its independent observation export `.json`. Use channel names `scope`, `analyzer`, `logger` and `camera`. Preserve full native streams under independent custody. The [synthetic example](../../../checks/240/examples.json) includes an abbreviated first interruption with only four example video rows. It is not valid evidence.

All exports contain these fields.

| Key | Required content |
|---|---|
| `binding` | The exact corresponding object from `outage-plan.json`, recorded at acquisition. Includes the cycle ID, clock, unit, lot, setup, run, image and A06 receipt. |
| `channel`, `raw_sha256` | Channel name and lowercase SHA-256 of this original. Do not reuse an original across channels, cycles or newly acquired retests. |
| `window_us` | Two increasing integer microsecond timestamps on the common trigger. Same window for all four originals. Every window follows the last one and the healthy interval. Do not reset or compress this clock. |
| `error_us`, `lost` | Positive worst alignment and timing error within the corresponding plan bound. Use the bus bound only for analyzer edges. Require integer zero losses. |
| `data` | The following channel-specific evidence. Keep every original and review the export against it. Hashes alone cannot establish that transcription is accurate. |

### Scope and reset

Use `automatic` true only for an unaided recovery. Give `voltage_error_v` as the worst positive voltage error, up to 0.1 V. Supply continuous contiguous intervals across the entire window. Each digital interval is `[start_us,end_us,level]` with level 0 or 1. Include `logger_reset_n`, `box_reset_n`, `link_enabled` and `manual_control`. Low reset means asserted, low link means the fixture broke the connection and high manual control means intervention.

Give `f1`, `j705` and `box_3v3` as `[start_us,end_us,min_v,max_v]` envelopes. These are conservative screens for the nominal 12 V trial only. With measurement errors included, F1 good is 12–16 V, J705 energized is 7–16 V, the local logic rail is 3.0–3.6 V and confirmed off is ≤0.25 V. Use measured terminal and local voltages. Do not infer them from enable signals. Include ramp intervals between confirmed states and capture every threshold crossing with its actual uncertainty. Ambiguous plateaus cannot supply a missing off state. For retained logic, explicitly show J705 behavior even if the local supply has hold-up.

### Analyzer and logger

* Supply `previous_hello`, `old_sample`, `hello` and `sample` using the five [issued analyzer fields](README.md#issued-application). Use the last pre-cut HELLO and valid oil sample, first post-return HELLO and first usable post-return pressure. Keep the complete link capture including invalid data. Supply `silent_us` as the interval of confirmed silence at the BOX through interruption and `gap_edges` as the actual count of edges in the gap. Any traffic there invalidates the assumed loss.
* Supply `previous_boot` and `logger_boot` as 16 uppercase hex digits verified independently against the HELLO packets. Give `previous_epoch_us` and `logger_epoch_us` such that native logger time equals common time plus epoch. Continue the healthy clock and boot across successive windows up to an actual restart. Bound clock residuals over the full observation. Record `old_source_us` and `source_us` on the common clock. Reconcile each with transmitted time less encoded age.
* Use `clean` rows `[acquisition_us,native_us,flags]` from independently timed conversion evidence. For reboot give three clean conversions in increasing order on both clocks after boot with zero flags, ending with the new pressure source. For retained logger state supply that fresh source after link restoration. A pre-cut sample or a timestamp inferred solely from the glyph cannot qualify.
* Require a valid HELLO on the new boot before accepting pressure. On the same boot, immediate fresh traffic may precede the next HELLO only while the previous HELLO remains current. Keep the original 1.8 s rejoin limit from HELLO after reboot and require recovery within 1.8 s of reconnection for a traffic-only gap. Do not restart any SD or BLE deadline.

### Camera

Export consecutive `frames` rows `[frame_number,t_us,glyph,low]` on the common clock. Use the exact displayed tenths string or the exact observed message. A powered display with valid old data must show `STALE` in silence. After measured loss and `DARK`, startup may show `NO PRESSURE DATA`. A new sensor or calibration fault cannot pass this clean recovery case. Record the LOW indicator as a boolean. Begin with a confirmed prior number before interruption. Continue without omitted frames through invalidation, startup and at least one full 32 ms refresh allowance plus timing error after confirmed recovery. Maintain the fresh test level for that interval. Keep worst spacing including errors ≤5,000 µs. Reject unresolved contrast, obscured regions and overlaps.

The old number and LOW must be gone by **250,000 µs** from the old source including both errors. Measure the first confirmed invalid observation. Darkness qualifies only with synchronized J705 loss, local rail collapse and reset. Any old number on startup, powered darkness, unconfirmed expiry, wrong glyph or stale pressure fails. Verify the [optical budget](../../../display/EXPIRY.md) on the actual equipment.

## Export and review

From the first-article directory, with the measured plan clocks and boot entered, use fresh output paths.

~~~sh
python3 box_capture.py recovery RUN_ID /absolute/path/to/originals
~~~

Keep `issued_outages` (stored ZIP, originals plus observations) and `issued_recovery` (derived chronology) as A06 artifacts. Enter the maximum `fresh_visible_us − good_us` across the six rows plus two common edge errors in seconds as `measured_bounds.display_recovery_s`. The origin is the restored F1-good crossing or measured link restoration for traffic loss. Retain actual time to first data separately. Continue with [issued review and indexing](README.md#issued-application). The inspector reads the originals again, checks receipt and clock bindings, recomputes the decisions and compares the exact summary. A failed export leaves the native captures available. Preserve the failure and acquire new evidence on retest. I06, I07 and A09 remain independent.
