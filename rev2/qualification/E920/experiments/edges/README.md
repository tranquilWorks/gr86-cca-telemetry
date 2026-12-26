# A08 socket clock evidence

**Engineering HOLD.** No unit has furnished qualified waveforms or an instrument uncertainty record here. This independent first-article review consumes existing files only. It cannot operate a fixture, authorize testing, change the inspection seal or release either lot. Keep all 16 physical dispositions blocked. The [A08 requirements](../../operator/INTERLOCK.md), [U801 survey](../../inspection/CARD_SAG.md) and signed review of the complete native captures still apply.

A positive crossing anywhere in the range 0.25–0.625 × instantaneous card voltage can matter. One fixed trigger level misses some crossings. Even a completely descending series of samples can conceal a rise. The reviewer requires continuous exclusion from **first loss of coupling**, including the changeover gap, through at least 10 µs beyond the latest opening of all three paths. Missing evidence, unresolved intervals and an observed rise all prevent qualification.

## Offline replay

From the E920 root use Python 3.10 or later with the standard library. Use a writable temporary directory outside the checkout. The complete regression creates a disposable vault, invokes the active [interlock reader](../../operator/interlock.py) and [card-sag reader](../../inspection/card_sag.py), then removes the vault.

```sh
python3 -B experiments/edges/test.py
```

The synthetic replay exercises 258 scopes, 1,212 events, 2,501,568 samples, 1,512 independent rational comparisons and 93 refusals. Event counts in a real sweep come from the actual indices. The [fixture](fixture.py) uses constructed polynomials and artificial times for software testing only. None of its error or bandwidth assumptions apply to a bench.

### Why the extra check matters

The [source experiment](../clock_cut.py) opens the old path while the host clock is falling. In the [exported trace](../clock-trace-HOLD.csv), first weakening starts at −0.25 ns, disconnection completes at 0 and the clamp starts moving at 30 ns. The [trace generator](../clock_trace.py) interpolates a circuit simulation onto a 10 ps grid. The modeled socket supply is 3.41 V. This trace does not identify an actual receiver threshold or prove an extra bit.

* During the 30 ns gap the modeled socket has **24 upward crossings of 1.790 V**. At 1.25 ns spacing, 82 of 125 offsets miss all 24. Every sample falls at 11 offsets. At 2.50 ns the corresponding counts are 168 and 40 of 250. See [every tested grid](alias-HOLD.csv).
* Even allowing independent ±20 mV errors on both voltages and a ±100 ps common shift of the model origin, the sampled ratio rises by the equivalent of at least 251.007 mV in the gap and 301.826 mV during clamp, referred to 3.41 V. The [exact pairs](rises-HOLD.csv) retain one possible common fractional threshold for each witness. The values are sensitivity tests.
* For the 10 ps grid, the largest central second difference less 4 nV for opposed ±1 nV errors requires at least 8.54925 V/ns² in any finite curvature bound fitting those knots. Even this necessary **lower** bound makes all apparently descending 1.25 and 2.50 ns records inconclusive. An upper bound for hardware must come from independent characterization. Sharper switching or a discontinuous derivative can invalidate the method entirely.

## What the lab must preserve

Obtain separate test approval and qualified equipment. Preserve every original trace, bad acquisition, paused or resumed clock, and simultaneous disturbance. Retain the loaded card, temperature, unit identity, calibration, probe models and returns, bandwidth, sample aperture, channel skew, acquisition mode and clipping or missing-sample indicators. Demonstrate that extraction kept every acquired point in the signed fast interval without decimation, smoothing, equivalent-time stitching or replacement of missing readings. Keep the slower synchronized discharge, partial-power and restart evidence independently through 140 ms and re-arm.

Observe U806.3 and U806.8 together with the select, clamp and terminal signals. Establish an externally justified, ordered bracket from the last demonstrably intact transfer to the first demonstrably weakened transfer. Include switch transfer uncertainty, loading, time registration and interconnect delay. Mere equality of two pin voltages cannot prove coupling. A PG edge, selector crossing, end of break or arrival at VIL cannot by itself identify first weakening. If an earlier separation or recoupling cannot be excluded, retain the failure.

Register the following binary package as **each original scope object** during acquisition, before [A08 indexing](../../operator/interlock_prepare.py) or U801 registration. Keep the vendor capture unmodified inside. Existing opaque scopes cannot be retrofitted after registration. The verifier compares the same digest and owner as the station. All text uses ASCII and LF. Use canonical decimal integers, no plus signs, leading zeros or negative zero, up to 18 digits.

```text
GR86-A08-CLOCK/1
<native byte count>,<native byte SHA256>
<exact native bytes>
<event key>,<last coupled ps>,<first weakened ps>,<marker error ps>,<sample count>
i,t_ps,j801_5_uv,j801_4_uv,u806_3_uv
0,<signed time>,<signed CLK>,<signed VDD>,<signed host>
...
```

There is exactly one delimiter LF immediately following the native bytes. Repeat the event header, CSV header and consecutive rows from zero for every event in index order. No trailer. Voltages are simultaneous differential µV, J801.5 and J801.4 each versus J801.6, and U806.3 versus **U806.5**. Use signed ps on the event's original trigger axis, including prehistory. Quantization contributes to the error budget. Keep nominal endpoints, positive errors and actual point spacing.

The event key is the lowercase SHA256 of the canonical JSON list constructed by [review.label](review.py). Use the schema string, original interlock identity including acquisition and phase, zero-based slot and event ordinal, case context and complete measured event. Ordinary context excludes `raw_sha256` and `events`. The U801 phase is `A08-U801` with ordinal zero and context excluding `scope` and `event`. Canonical JSON uses sorted keys, ASCII escapes, compact separators, no nonfinite numbers and no trailing newline. None of these keys depends on a future scope hash.

## Custody and qualification

Use the original independent absolute `GR86_A08_RAW` and `GR86_I05_CUSTODY` directories. `RUN` is the absolute first-article run directory. `SAG` is the registered U801 index SHA256. Obtain the unfilled inventory on standard output.

```sh
python3 -B experiments/edges/review.py "$RUN/run.json" "$GR86_A08_RAW/$SAG.json"
```

The reviewer starts with all 42 ordinary objects and all 216 additional U801 cases. It verifies the issued design, unit, instrument record, acquisition token, run and per-phase indices, independent owners, waveform identities and the full ordered events. Complete only the two unfilled fields. Use positive integer bounds rounded outward and valid for every capture.

| Field within `limits` | Required independent justification |
|---|---|
| `time_ps` | Per-point time uncertainty, including quantization and residual jitter, opposed at adjacent endpoints. |
| `alignment_ps` | Additional common alignment uncertainty to markers and station time. Account for residual channel skew in voltage bounds too. |
| `gap_ps` | Largest authorized true interval including both point errors. |
| `socket_uv`, `card_uv`, `host_uv` | Absolute error per channel including loading, extraction, response and reconstruction. Use the larger of this and the parent level error on each channel. |
| `socket_uv_per_ns2`, `card_uv_per_ns2`, `host_uv_per_ns2` | Absolute curvature ceilings on the physical signals throughout the interval. Include all switch events and ringing. A bound on a filtered display or a fit to sampled points is insufficient. |

A controlled metrology reviewer must supply the native proof. Prepend one ASCII line to that proof containing `GR86-A08-CLOCK/1`, a comma, the SHA256 of the canonical completed index with the `qualification_sha256` key omitted, and LF. This binds the limits to this exact run and inventory. Register those combined bytes as `<sha256>.qualification` in the raw vault. Put that digest in `qualification_sha256`. Independently approve and preserve the completed index there as `<EDGE>.json`, with `EDGE` the SHA256 of its exact bytes. Keep the approved digests with the signed run.

```sh
python3 -B experiments/edges/review.py "$RUN/run.json" "$GR86_A08_RAW/$SAG.json" "$GR86_A08_RAW/$EDGE.json"
```

Errors stop the review. Success reports the worst timing witnesses and **HOLD**. Hash comparisons establish byte consistency. A reviewer must independently verify signatures, instrument calibration, native-to-CSV correspondence, physical first break, threshold behavior of the chosen medium and all supplied bounds. No program here can infer those facts from an opaque certificate or prove the absence of activity after the capture.

## Continuous exclusion

[envelopes.py](envelopes.py) uses integer cross-products. For clock C, positive supply V and every fixed fraction q in [¼, ⅝], test X = C − qV. With independent errors eC and eV the endpoint error is E = eC + q eV. Let T be the longest possible interval in ns, M = MC + q MV in µV/ns². A derivative with Lipschitz bound M gives a maximum departure M T²/8 from the true chord. Its slope differs from the chord slope by at most M T/2. Thus an interval overlapping the uncertain band must satisfy

```text
ΔC − q ΔV + 2 E + M T²/2 < 0
```

at both endpoint fractions. The left side is affine in q. This proves strict descent through any possible threshold even when V moves. The alternatives are remaining strictly below the entire band or strictly above it under the chord enclosure. Ties fail. A separate ordered-pair search reports certain rises. Adjacent chord and accumulated slope bounds can refute implausibly small curvature claims. They cannot establish a true upper bound.

The fast record must retain 2.70–3.60 V at the socket throughout. Require CLK between zero and the smaller of 3.60 V and VDD + 0.30 V. Cover all intervals touching the earliest possible break, require sustained VIL within the declared deadline and 80 ns from selector low, and oppose timing errors through the last sample. Retain the existing 1.30/2.20 µs deadlines and 800 ns card-origin controls. An earlier supply collapse prevents this positive proof.

The same bracket must establish the claimed host transition direction, or the driven plateau for steady continuous challenges. Count certain upstream low-to-high excursions inside the common 10 µs window with the same comparative fractions and require the original 99/198 minimum under forced drive. These counts provide a lower bound on activity. Independently inspect exact host rates, full-level timing, aperture, supply loss, missing or extra pulses, and all partial-power intervals. A tighter card requirement or time-varying threshold needs its own evidence.
