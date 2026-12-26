# A08 supplementary U801 open-path survey

**Engineering HOLD for both lots.** Require this first-article survey and the [original A08 tests](../operator/INTERLOCK.md) before physical signoff. No energized work has been performed. A separate approved fixture, operator, safety plan and authority to test are required. The program reads existing records only. Preserve failures and unsupported conditions for review, including unsuccessful starts, missing thresholds and interrupted recordings.

## Fault and references

A socket supply interruption can coincide with the host unloading +3V3. Rising logic voltage and a falling socket rail both consume the permitted 300 mV difference. Test the actual interlock and the electrode voltages while it is isolating. The 800 ns limit alone does not constrain that difference.

* Use the 40.7 kΩ [R816 population](../factory/INTAKE.md) and 10 kΩ R817. Verify R133, R814 and R816 over installed operating temperatures including cold. Preserve the opposed history, reference motion and doubled TCR controls. Capture actual CARD_MON at U804.5 and SD_REF at U804.6. Record the **first** downward −5 mV differential crossing as zero in each segment. If an earlier event, chatter or instrument limits obscure that crossing, retain the result and stop.
* Drive an independent fixture interruption of the main U801 path to high impedance while U801 is commanded ON. Keep the contact seated and GPIO42 held. Establish uninterrupted RUN, logic, CORE, arm, request and active transfer before the cut. Observe real PG, the high-impedance instant, MCU response, latch and recovery independently. Retain the original contact, PG-only, selector release, mask, timing, signal aperture, discharge, fresh-family and readback tests. Artificially withdrawing GPIO42 cannot qualify the worker.
* Measure C801.1 against C801.2 at the U801 input and J801.4 against J801.6 at the card. Use simultaneous samples on a common calibrated clock through the later of the last transmitted bit, CMD/DAT0 opening and clock clamp. Include local grounds, interchannel skew, bandwidth, probe loading and unsampled excursions. Keep both signs of their difference within 300 mV including both errors. Check R814.1 and the card independently using the original interlock fields. Record the pre-cut drop, including the 50 mV control. A nominal pre-cut tolerance cannot replace the complete transient.
* Use measured positive errors including interpolation, quantization, crossing localization and each interval endpoint. The survey recipe allows ≤1 mV aggregate error per supply channel and ≤20 ns aggregate trigger-to-isolation error. The comparator differential needs separate higher resolution appropriate to the measured local slope. Tighter limits in the existing A08 tests still apply.

## Acquire every condition

**Delivery while conducting.** Bound the largest positive C801 minus J801 drop to 50 mV including error on **both** rails. Preserve the 244 mA peak and the [independent 206.5 mΩ loss screen](../../E920/interlock/native_tracking.py). Report the current, the inferred loss and the actual maximum from simultaneous samples separately. A 244 mA feed meets the current ceiling exactly but gives 50.386 mV at that resistance. Do not apply the 50 mV positive limit to the negative sign or the isolated post-break sink. Keep the original 300 mV absolute bound through handover on both signs.

Retain the opening marker boundary. Include an additional short band from that marker through **more than** the sum of the path timing error, acquisition edge error and skew. Split the subsequent isolated fall into a new band. The entire envelope of any band touching possible conduction must satisfy delivery. A coarse band spanning both states may be inconclusive and will be refused. This guards opposite errors in two times relative to the same comparator origin.

The 8.00–8.16 µF falling fixture is a pressure control only. It cannot qualify the installed ≥12 µF socket or justify removing a bypass. Run the [installed release and recharge measurements](../power/MEASURE.md) separately. If the test setup cannot realize both regimes safely, record the missing evidence and retain HOLD.

The [reader](card_sag.py) emits the ordered blank worksheet. Use 10 and 20 MHz. At each speed use all four post-opening socket draws below. For each draw run both stationary host controls and all 25 release offsets, **216 distinct acquisitions** in addition to the original 42 scopes. Retain additional phases if a transition or maximum needs more resolution. Do not discard a worse result. Repeat with new complete sets for service temperature, aging, fixture and load corners under the approved plan.

| Target total after opening | Required measured fall after uncertainty |
|---|---|
| 88.00 mA | 10–11 mV/µs |
| 183.67 mA | Measured fall consistent with charge and effective capacitance |
| 244.00 mA | 30–31 mV/µs |
| 248.00 mA | 30–31 mV/µs, isolated challenge only |

Start with 183.67 mA including the switch, bleed and socket paths. Never drive more than 244 mA through U801. Verify high impedance and ≤100 µA remaining upstream before switching the isolated fixture load. The 248 mA case is an **off-path pressure control**. No added load is permitted on the main supply to achieve it. Use the actual measured fall. At 8.16 µF effective, exactly 244 mA would give about 29.90 mV/µs, below the required band. A higher **isolated** target inside the recipe tolerance may be necessary. Unrepresentative or unsafe conditions remain unresolved.

Use equivalent host load groups at C201 and C204. After an uninterrupted plateau of at least 1 ms, drive them simultaneously from 240 to 10 mA and 233.93 to 6 mA over a linear 90–110 ns transition. The two groups represent the loading at those nodes. Include fixture and real hardware contributions once. The worksheet checks each endpoint and each signed step as well as each socket draw within ±1% of its target, with uncertainty. Use the high and low endpoints separately throughout the stationary tests.

Measure opening time **minus** the end of each actual host transition. A negative offset means U801 opened first. Use −15, −10, −7, −5, −4, −3, −2, −1.5, −1, −0.75, −0.5, −0.25, −0.1, 0, 0.1, 0.25, 0.5, 0.75, 1, 1.5, 2, 4, 8, 15 and 25 µs in order. Include opposing time errors in the 20 ns allowed displacement from the selected slot. The 1% amplitude and phase grid define this reproducer. They do not establish component capability, field bounds or coverage between samples.

## Bind the records

Retain the complete signed run and the six original indices, scopes and ownership receipts in the independent read-only store as described in [A08](../operator/INTERLOCK.md). The actual power_cuts and interruption_review paths and SHA-256 values must be present. Use absolute paths for the run and vault. Generate a working copy outside that store and the run.

~~~sh
python3 -B inspection/card_sag.py "$RUN/run.json" > "$WORK/blank.json"
~~~

Keep the original order, identities and reference dictionary. All measurements are signed integers in the named units. Use one distinct native waveform archive per slot including scope channels, phase, settings, complete loading, calibrated error and timing records, contact, MCU and worker evidence. Enter the full lowercase SHA-256 of its bytes in scope. In event include all [held veto and active link fields](../operator/INTERLOCK.md). Enter each checks item as true only when established by independent review. Preserve actual failing or unclear observations in the original record. An incomplete or failed survey cannot support signoff.

| Supplement | Record |
|---|---|
| steady_ns, path_ns, sink_ns | Beginning of the plateau, first actual high impedance, then proven onset of the post-opening local load. For unchanged load use the first confirmed post-cut interval. Use actual times relative to the comparator crossing. Require measured upstream extinction before this interval. |
| c201 and c204 groups | Enter from_ua, to_ua, start_ns and end_ns separately. For stationary cases retain both measured endpoints and use zero for both transition times. |
| level_before_uv, level_after_uv, bracket_ns | Local comparator difference at symmetric bracketing times −bracket_ns and +bracket_ns. Prove opposite sides of −5000 µV including differential error. The origin error must cover the bracket and applied voltage error projected through the minimum observed differential slope. Include SD_REF motion and CARD_MON lag. |
| pg_min_uv, request_min_uv, observed_contact_errors | Minimum CORE and GPIO42 through the trigger with local supply evidence, and count of all contact defects. Require zero contact defects. Capture subsequent transitions independently in event. |
| start_ua, load_ua, feed_peak_ua | Positive initial total draw, positive post-opening total socket draw and maximum current through U801. Include all paths and both sides of the switch. Do not cancel opposing errors. |
| current_error_ua, timing_error_ns | Worst positive absolute error per fixture current and per fixture edge, including relative alignment. Use separate event fields for interlock, switch and signal errors. |
| ceff_pf, ceff_error_pf | Measure differential capacitance supporting the actual fall, including the card, C812 and fixture. Require 8,000,000–8,160,000 pF after uncertainty. No automatic credit for diode-fed C806. Retain the 34.476, 34.632 and 34.788 µF physical upper tests separately. Check that the measured current and slew ranges are compatible with this capacitance. |
| bands | Enter 3–256 contiguous complete interval envelopes. Start before the plateau. End individual bands at actual path opening and at the trigger, then cover the full physical break plus uncertainty. Include simultaneous signed source minus card extrema in delta_min_uv and delta_max_uv. Preserve the same voltage samples for source and card extrema. These are interval extrema over complete traces. Point samples cannot qualify them. |

Have the independent evidence service register the completed worksheet by the SHA-256 of its exact bytes as `<index>.json` in GR86_A08_RAW. Use `<scope>.scope` for the original bytes. For each `<scope>.owner.json` include only index, zero-based integer slot, parent (the run.json SHA-256) and step `A08-U801`. Never overwrite or reassign an existing object. Retain the independently authorized index digest with the first-article review. Verify the approved index using the read-only command below.

~~~sh
python3 -B inspection/card_sag.py "$RUN/run.json" "$GR86_A08_RAW/$INDEX.json"
~~~

The check reopens the original 42 archives and all 216 supplementary scopes. It verifies byte identity, phase and slot provenance, signed bounds and the full held veto on each supplemental event. A returned report remains **HOLD**. It cannot certify acquisition authenticity, raw decoding, calibration, absence of omitted runs or physical corner coverage. Compare reported extrema and edge ordering to the native traces, independently verify the run and any restored archives through the normal station and retain all adverse results. [Regression data](card_sag_trial.py) are synthetic and disposable.
