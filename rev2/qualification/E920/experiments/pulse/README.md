# U1401 launch current at R128 · E9.20 · HOLD

**Keep both lots on HOLD.** The distinction between converter draw and shunt current matters during the first switching pulse. In the nominal simulation the converter takes **0.536 µC** in the first microsecond. The nearby and remote capacitors supply **0.273 µC** together. The line supplies the remaining **0.263 µC**. The guarded R128 peak including other loads reaches **655 mA** on that replay. Converter current still exceeds the 480 mA screen.

## Input and timing

The [six exported signals](../sensor/snapshot.py) use the [sensor deck](../sensor/drive.py). This replay reads their 24 lossless numerical segments in order. No manufacturer library is included or needed for the transfer calculation. The snapshot uses these channels.

```text
time_s,vin_V,enable_V,out_V,input_A,coil_A,l1_V,l2_V,clock_V
```

The imposed input current is positive into U1401 at Vmon. The nominal export assumes a stiff 5 V supply, a previously released R1409 discharge path open at the DC operating point and a pre-port load of 2.07 mA times the ratio of output voltage to 50 mV clipped to [0,1]. Its enable source rises at 5–5.1 µs through the modeled input network. These assumptions leave the actual cold controller initialization, FB charge, prior clamp action and initial switch states unresolved. The case names describe solver and source choices. They do not signify measured bounds.

[Exact integrations](profile-HOLD.csv) preserve all signed samples and use linear interpolation through each pair. For every possible 1 µs window, the derivative of window charge is the difference between the two endpoint currents. The search includes all knots at either endpoint and every interior positive-to-negative zero of this difference. Both edge columns below use interpolated rising crossings of 0.5 V. The internal clock and the L1 signal can identify **different** intervals when a pulse is skipped.

| Source | Used through, µs | First internal period, mA | First L1 interval, mA | Highest sliding 1 µs, mA |
|---|---:|---:|---:|---:|
| nominal | 110 | 644.106 | 502.010 | 535.969 |
| refined | 110 | 643.683 | 508.673 | 541.738 |
| lower | 110 | 745.875 | 427.772 | 466.445 |
| high, Gear | 110 | 821.073 | 473.751 | 495.450 |
| upper, trap | 110 | 818.411 | 473.538 | 496.068 |
| trap, nominal | 580 | 644.019 | 510.599 | 540.678 |

One internal period in each source exceeds 480 mA. The first two nominal L1 rises are about 835 ns apart while the internal period is 416 ns. Use **both** switching terminals, uncertainty and all sliding intervals for the [actual measurement](../../inspection/LAUNCH.md). The single-node trigger above is a diagnostic. A simulated clock pass or a low R128 peak cannot clear that measurement.

The 580 µs upper trap export contains an invalid excursion to −4,529.83 A with L1 reaching 231.7 V. That export remains intact. The [loader](profiles.py) checks the entire source and clips the **coupled** upper signal at 110 µs, interpolating the last point. No part of the unstable tail drives R128. The separate high Gear run covers the same 110 µs. The nominal trap signal runs to 580 µs. There is no invented load release at the end of any replay.

## Transfer model

[The experimental builder](simulate.py) starts from the issued [U121 switched controller](../../buck/switched.cpp) and [U151 startup](../../buck/input_tps.py), with the full powered prelude, 235 µF logic-charge challenge, an additional 1.3 mA, U151 at 570 kHz, and 12 ms sensor release. The 10 mA allowance enters X once. The reported R128 screen adds the divider current to the magnitude of the physical shunt current. The local branch retains 160 µA separately. The modeled interval precedes CPU release and SD operation. The solver refuses a CPU or port overlap during this early trial.

At the first sensor release the [forcing code](pulse.hpp) substitutes only the excitation load. It integrates the waveform over each substep and applies the same signed charge to the total demand and its local branch designation. The upstream node removes the local designation once and receives the actual net branch current. There is no double counting of either capacitor. The transfer is one way. Computed pin voltage does not feed back to the stiff-input model. The lower and upper voltage cases also test the effect of transplanting a current from a different supply. They do not establish a self-consistent operating point.

The [three-terminal line](../../buck/sensor-line-matrix-HOLD.csv) supplies the full reciprocal resistance and image inductance between U1401.12, C1408.1 and C1402.1. Each 80% or 90% width U121 trial uses its own hot DC geometry. The local resistance matrix is scaled to that trial’s U1401 self-resistance, with the corresponding shared path to R906 removed from every entry because the upstream solver already includes it. Inductances use the same hot image estimate. The 90% split uses that scaled projection. Inductance, return and pin parasitics remain hypotheses. At every backward-Euler substep, the two capacitor equations are reduced to an admittance and an offset at the shared node, then back-substituted. Branch current minus both signed capacitor currents equals the local demand.

## Coupled results

* [355 trials](coupled-HOLD.csv) include the two copper widths, U121 at 440 and 560 kHz, two U151 phases, offsets in quarters of a U121 period, an 8 V main supply control alongside 16 V, and independent capacitance, ESR, ESL and return challenges. Combinations are sampled as enumerated in the table. The base line uses 4.7 µF near, 3.5 µF far, 12 mΩ and 0.8 nH per part, with a 5 mΩ and 0.5 nH shared return estimate. The scalar comparison uses the prior single 6.65 µF capacitor. Its unused second-port network has no influence.
* For the 84 direct 1 ns route trials, the largest guarded R128 peak is **705.70 mA**, with X ≥4.87915 V and Y ≥4.82773 V. Across all 339 unscaled signal trials including bandwidth and path alternatives the peak is 711.37 mA rounded upward. The largest charge discrepancy is below 0.000000001 µC. The recorded peak covers the first internal clock crossing through the final charge bin. A separate column gives the maximum through the pre-release interval.
* [Five time histories](substep-HOLD.csv) report each right endpoint, bin duration, average imposed current, signed charging currents and the resulting rail and shunt values. For nominal direct injection the first 1 µs after the clock edge contains 0.536129 µC including the small standing allowance. C1408 contributes 0.180084 µC and C1402 contributes 0.092662 µC. Their charging currents have negative signs while they supply the load.
* A causal rectangular average of width 10 ns or 25 ns preserves total signed charge including its tail. At 1 ns resolution all 84 of the 10 ns route cases dip below 4.68 V at the pin. All 24 of the 25 ns cases stay in the 4.759–4.974 V interval. Other path assumptions can still miss. These filters are experimental edge controls. No bandwidth exemption applies to converter or shunt acceptance.
* Direct nominal injection on the 80% branch at 560 kHz changes R128 from 654.940 to 655.587 mA as the maximum step moves from 1 to 0.125 ns. Over the same refinement the local pin estimate changes from 2.94–7.27 V to −7.07–21.31 V. This is a breakdown of forcing nearly discontinuous current into the line independently of its voltage. The pin extremes have no claim to physical accuracy. A 10 ns average leaves 4.631–5.120 V at 0.125 ns. Actual switching edge speed, package and terminal bypass, ringing and pin voltage need simultaneous measurement.
* Synthetic 100 µs holds after a 10 ns rise expose sustained demand. All four 480 mA holds miss the 4.87 V X target, reaching 4.866434 V. All four 600 mA holds also exceed 930 mA at R128, reaching 940.436 mA. The independent [diode and late-ramp tests](../../buck/PORTS.md) retain their own failures. Applicability to later startup and repeated power events requires the full launch tests.

## Reproduction

From the E920 directory run the quick check or the independent deep replay.

```sh
python3 -B experiments/pulse/verify.py
"$CAM" -B experiments/pulse/verify.py --deep
```

The quick check verifies the [85 hashes](inputs-outputs.sha256), charge accounting, phase coverage, edge sensitivity, logger parity and twelve negative controls. The deep check uses Linux, NumPy and the same C++17 compiler as the issued switched solver. It generates fresh source and trials in disposable storage. Linux fork shares only the pre-injection state among identical electrical configurations. The parent waits for each child before starting the next. One independent unbatched replay and five additional instrumented runs must agree with their corresponding trial rows. All three CSVs must reproduce byte for byte. Nothing in this experiment replaces an issued test or authorizes assembly.
