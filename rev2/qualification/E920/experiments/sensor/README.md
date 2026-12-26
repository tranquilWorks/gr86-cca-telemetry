# U1401 startup · independent transient replay

**The converter still needs a hardware decision.** In a repeatable simulated start with no diagnostic burst, the first internal period exceeds the 480 mA limit by 164.106 mA. The worst 1 µs window exceeds 480 nC by 55.969 nC. The same launch can be benign at R128. Neither result supersedes the other. The model can also produce different answers at the same exposed initial voltages. Both lots remain on HOLD.

[Acquisition and cycle definitions](../../inspection/LAUNCH.md) · [design timing](../../design/SEQUENCING.md) · [U121 coupling](../pulse/README.md) · [soft-start trials](../soft/README.md) · [alternate supplies](../HYBRID.md)

## Reproduce

Use the matching external [TPS63070 transient model](https://www.ti.com/lit/zip/SLVMBP8) from [TI](https://www.ti.com/product/TPS63070). The original SLVMBP8A ZIP SHA-256 is `235d1a8efd991f8340dafd2e5b7f2d72280a1e1ab129fcc26b6cabf6a0e1cb5f`. No library is distributed in this tree. From the [pinned environment](../../VERIFICATION.md), run the following with a new private scratch path outside the checkout. Allow space for intermediates and keep that path private. Without `--full` omit the model and scratch arguments.

```sh
export TI_63070_MODEL=/private/SLVMBP8A.zip
"$CAM" -B experiments/sensor/verify.py
"$CAM" -B experiments/sensor/verify.py --full --jobs 4 --scratch /private/new-run
```

[Drive generation](drive.py) verifies the fitted netlist, parts, split input matrix, model, executable and XSPICE module by identity. It reads the unmodified vendor library into each private trial with ngspice 39 PSpice compatibility. Use `NG_XTRADEV` for a nonstandard location of the matching xtradev.cm. This is a portability experiment. The supplier's own simulator and silicon have not been correlated.

* [141 decks](decks-HOLD.csv) and [time progress](integration-HOLD.csv) include every point and incomplete integration in the [deterministic set](sweep.py). The 14 time-step failures must still end early and receive **no** completed waveform credit. Four [manually interrupted trials](stall-HOLD.csv) are kept apart. The reader recounts their repeated final [progress markers](markers-HOLD.csv) instead of pretending that exit by interruption is deterministic.
* Of [127 completed integrations](startup-HOLD.csv), 76 exceed both internal-cycle and 1 µs criteria, 24 exceed the cycle comparison only and 27 show neither in their finite run. The same counts hold with an illustrative additional 5 mA. The counts include unphysical, forced-state and abbreviated runs. They do not estimate field incidence. The 480 mA upper bound is unchanged. The 5 mA experiment is independent of R128's 10 mA allowance.
* [Measurement](measure.py) retains signed reverse current, first and largest integrals, local minimum and maximum voltage, exact excursions by linear interpolation, switch extrema, timing and a passive winding residual. The [moving-window integral](integral.py) checks interior extrema. Flag |input| >3 A, L1 outside −3 to +25 V or L2 outside −3 to +15 V as gross numerical warnings only. Thirty-one completed runs have flags. They are retained without clipping. Absence of flags certifies no device limit.
* [Six lossless exports](snapshot.py) split into compressed CSV segments contain every time point of the nine indicated external or clock channels. Compare those segments after lossless decompression. The full check compares the larger raw arrays by digest, all numerical summaries, the separate soft-start study and the generated stimuli. The quick check also rejects 23 corrupt results. It never awards a physical disposition.

## Reproduction and challenge

For the nominal operating-point start, set 5 V, 1.5 µH, 30 mΩ, 94 + 7.37 µF, 35 mΩ polymer and 220 nF feedforward. Keep PS/SYNC low and both power and control inputs on the measured side of the virtual current sensor. For the line study, place C1402 and C1408 on their own branches. Preserve the [issued route impedances](../../buck/sensor-line-matrix-HOLD.csv). The converter has no access to the energy in an ideal parallel input capacitor without the associated path. The ideal-pin comparison makes that assumption explicit. The 110 µs, 580 µs and shorter studies do not establish a full 12 ms sequence.

| Trial | Highest internal cycle mA | Highest L1 half-input interval mA | Worst sliding 1 µs nC | L1 minimum V | Longest below −0.30 V ns |
|---|---:|---:|---:|---:|---:|
| nominal, Gear | 644.106 | 502.017 | 535.969 | −0.500 | 343.361 |
| refined, trapezoidal | 643.683 | 508.694 | 541.738 | −0.504 | 351.842 |
| trap, longer | 644.019 | 510.607 | 540.678 | −0.503 | 345.122 |
| lower, 4.65 V | 745.875 | 427.786 | 466.445 | −0.501 | 401.190 |
| upperGear, 5.10 V | 821.073 | 473.755 | 495.450 | −0.551 | 399.992 |
| h21, ramp then enable | 644.335 | 369.577 | 325.811 | −0.435 | 401.614 |

The external L1 trigger can span two clock periods. It can hide a high first packet. Use both switching terminals in the actual [launch supplement](../../inspection/LAUNCH.md). The h21 cycle predates its gross numerical flag. Retain the later flag as an unresolved defect. The companion upper trapezoidal run reaches an impossible −4,530 A and >230 V at L1. Its presence is checked, never interpreted as a circuit prediction.

The [data sheet](https://www.ti.com/lit/ds/symlink/tps63070.pdf#page=4) permits the deeper negative L1 excursion only for a brief pulse under 10 ns. The nominal model needs about 333 ns more than that allowance below −0.30 V. Check terminal and ground definitions, probe loop, intrinsic diode conduction and model accuracy against device-specific evidence. A [switching-node discussion for other converters](https://www.ti.com/lit/an/slva494a/slva494a.pdf) grants no waiver. A typical startup limit or ramp time on [page 12](https://www.ti.com/lit/ds/symlink/tps63070.pdf#page=12) is also insufficient to guarantee our 480 mA limit.

## Initial state is decisive

Ramp VIN for 1 ms, remain disabled for another 12 ms, hold a 20.2 Ω discharge path until release and include the actual oil divider loads. In h20 and h21 the external voltage at the first clock is 0.095936 mV and FB is 0.017601 mV. The internal control state differs.

| Trial | Initialization | First cycle mA | Highest cycle mA | First-clock internal state V |
|---|---|---:|---:|---:|
| h20 | operating point | 1.187 | 7.575 | 0.0402 |
| h21 | skip operating point with UIC | 644.335 | 644.335 | 0.5164 |
| h22 | operating point, state forced to 0.51 V initially | 644.298 | 644.298 | 0.5165 |
| h23 | operating point, state forced to 0.25 V initially | 1.187 | 7.516 | 0.2739 |

UIC changes how device initial conditions enter the solution. The extra internal state is a diagnostic, inaccessible at the package. Neither setting is a measured initial condition. Eight challenges cross 12/28 ms holds, 18.2/22.35 Ω discharge and 33/47 pF enable loads. All retain the large first internal packet with UIC. A 2.2 µH comparison improves both endpoints of that one family. The independent 18-case sweep still exceeds 480 mA for every pairing of 0.7–3.3 µH and 4.65/4.84/5.10 V. The resistance, feedback and warm-start alternatives also fail to clear all cases.

**Required next evidence.** Obtain matched-state PSpice and physical starts across cold, warm, brief MR interruption and bounce with both switch nodes, signed pin current separated from local input capacitance, FB differential, EN, output, winding, local ground and R128 on one timebase. Check the whole interval through stabilization with calibrated bandwidth, burden and uncertainty. If the first packet or undershoot is real, a design with a verified bounded launch is required. No change of trigger, initial condition or integration interval can clear this finding.
