# E9.20 · Sensor excitation and high-frequency current at R128

**Engineering hold on both lots.** Keep the issued population pending simultaneous measurements. A 1 µs charge check can miss instantaneous current at R128. The sign and magnitude of the difference depend on both bypasses, the return path, switching edges and upstream impedance. Changing a capacitor solely to improve the regulator-pin minimum could increase the shunt peak.

## Decision and witnesses

The two existing limits apply independently. U1401 input draw after subtracting local capacitor current must satisfy **480 mA over every complete switching period and every sliding microsecond**. The **total current at R128 must stay within 930 mA**, including concurrent loads and uncertainty. Preserve the [full recorder results and counterexamples](../buck/PORTS.md) and [actual capture procedure](../inspection/LAUNCH.md).

The HF comparison reuses the 1011.60225 Ω lower feedback leg from the [earlier launch challenge](../buck/sensor-rectifier-HOLD.csv). This isolates the effect of bypass and path impedance. The fitted 14.3 Ω, 0.05%, 10 ppm/K part gives 1011.931975 Ω with two drift allowances or 1011.810475 Ω with three in the same 998 Ω R1403 stress test. See [both diode profiles](../launch_study/diode-HOLD.csv) and the [80%](../launch_study/current80-HOLD.csv) and [90%](../launch_study/current90-HOLD.csv) copper replays for the corresponding charged pulses at R128. A smaller feedback resistance increases the programmed loading during this segment. The resulting HF peaks still depend on the switching phase, so neither trace establishes a worst case across all frequencies.

The following rows hold the converter waveform constant. Use [path-HOLD.csv](path-HOLD.csv) with model `base`, 0.1 nH shared, 2.1 MHz, 4.7 µF at C1408 and 3.5 µF at C1402. The upstream mesh is cold, 90% width, index 1825. The imposed launch has 172.802 µF output, 206.8 nF C1409, a 400 µs linear reference rise, 0.7 V per diode, 10 ns edges and 20 nJ additional loss per period. At 341.62 µs just below the 1.20 V handoff, converter mean and maximum sliding current are 432.669 and 462.500 mA.

| Local copper and return | ESR / ESL per part | Excitation peak at R128 | Peak minus sliding | Minimum U1401 input |
|---|---|---:|---:|---:|
| Fine hot, shared return | 12 mΩ / 0.8 nH | 443.392 mA | −19.108 mA | 4.593 V |
| Cold, shared return | 1 mΩ / 0.2 nH | 462.048 mA | −0.452 mA | 4.701 V |
| Cold, half geometric inductance, ideal return | 1 mΩ / 0.2 nH | 573.470 mA | **+110.971 mA** | 4.761 V |

In the last stress case, all other simultaneous current and uncertainty would have to fit within **356.530 mA** at that instant. The table includes the mean excitation draw exactly once. It excludes the other sources of shunt current. Adding the peaks to an existing full-load result would double count excitation and ignore phase. The half-inductance result tests an unmeasured low-loss return. It establishes a counterexample to treating sliding current as an instantaneous ceiling. It cannot establish the installed total.

For the fine hot case above, a hypothetical 0.1 µF, 20 mΩ, 1 nH part directly at the IC improves the predicted minimum to 4.743 V while increasing excitation peak to 446.238 mA. At the same six operating points and all frequencies and edges, that model still has 30 of 180 examples below 4.68 V. This comparison uses cases 0 and 3 at the peak 2.5 MHz transfer. It assumes ideal placement for the extra part. No additional capacitor is fitted.

## What the calculation covers

* [49,152 gain rows](gain-HOLD.csv) cover both upstream terminal meshes, hot and cold matrices, 1,024 connected circuit combinations, 0.1/1/3 nH shared paths and four local networks. Each row checks six carrier samples from 2.10 through 2.70 MHz and 5, 7.5, 10 and 12.5 MHz. Case 0 uses the fine hot network in the first row above. Case 1 adds a 2.5× geometric penalty and 30 mΩ / 2 nH parts. Case 2 uses cold paths, no added return, 3.5 + 3.5 µF and 1 mΩ / 0.2 nH. Case 3 adds the hypothetical capacitor to case 0.
* [1,080 operating cases](wave-HOLD.csv) take each peak 2.5 MHz transfer and two median references. Four cold 400 µs ramps use 0.6, 0.7, 0.8 and 1 V per diode. Another uses 600 µs and 1 V. The warm 350 mV case samples synchronous buck operation at the end of a 400 µs ramp. Edge lengths are 5/10/20 ns. Each period carries 0 or 20 nJ in two equal triangular packets. The first carrier in each group of five is 2 + duty in MHz. Of the 1,080 cases, 180 exceed the cycle limit, 540 exceed the sliding limit, 411 fall below the 4.68 V input screen, and 72 have excitation peaks above the sliding maximum.
* [6,144 path cases](path-HOLD.csv) apply the example diode waveform at four carriers. They vary package and copper loss, two local meshes, four capacitance pairs, four routing assumptions, three shared inductances and four terminations. The separate 121-point frequency sweep uses 5 kHz steps. `shared_only` drops residual mutual resistance to the other positive branches. `L121` adds 22 µH to an AC ground. `open_Y_load` removes incremental converter conductance and keeps its storage. 888 cases give positive peak-minus-sliding current. The largest difference is +189.316 mA with only 3.5 µF near and far. Counts are sensitivity results and carry no probability interpretation.

[Transfer calculation](transfer.py) uses the actual U121 terminal array, with the three-port [U1401.12, C1408 and C1402 layout](../buck/sensor-line-matrix-HOLD.csv) replacing its lumped excitation branch. The full simultaneous matrix and an independent Schur reduction agree within 10⁻⁸ across 16 sets of 700 frequencies. The base source is open at AC. Incremental Y conductance is a sensitivity. The imposed current follows the [diode model](../buck/sensor_rectifier.py) at 4.65 V and 1.2 µH. The 4.84 V low source at R128.2 includes mean loading, then the local path drop is deducted. The 5.10 V high source receives no credit for DC drop. Mixed hot and cold cases, fixed current under pin droop, and the 4.68 V screen all require physical interpretation. Local VIN failures invalidate an assumption of sustained input headroom.

[Waveform reconstruction](solve.py) uses exact piecewise integration of current and sliding charge, 192 switching harmonics and 8,192 phase samples. The direct inductive term is extracted by constrained magnetic-energy minimization. Both one-sided voltage jumps and the direct split of excitation current are restored at the knots. Uncorrected 48 and 192 harmonic estimates remain in the tables. Corrected 96 and 192 harmonic extrema differ by less than 0.1 mA and 3 mV on the tested grids. The grid columns bound interpolation of the finite residual series only. [48 direct time-domain checks](cross-HOLD.csv) with a stiff source agree within 2.04 µA and 2.18 mV. These checks address numerical consistency. The model cannot certify package behavior, return inductance, EMI, nonperiodic transitions, inductor saturation or real control action.

**Before disposition**, obtain actual bias, temperature and ageing data for the two ceramics and measure the mounted input network. Record U1401 pin voltage, corrected branch current, winding transitions and raw R128 simultaneously during cold and warm recovery. Cover the diode handoff, load overlap and remote sensor capacitance. Preserve failures with probe loading, bandwidth and timing uncertainty. A measured miss requires circuit correction and affected requalification.

## Replay

Run from E920 with the pinned CAM interpreter in the environment for the numerical run.

```sh
python3 -B hf_study/verify.py
python3 -B hf_study/verify.py --deep
```

The quick check validates [sealed inputs and outputs](inputs-outputs.sha256), controls, arithmetic, native bindings and nine mutations. The deep run uses one worker, CPython 3.13.5 and NumPy 2.2.4. It regenerates all four CSV files in temporary storage and compares every byte. For a separate inspection copy, invoke `"$CAM" -B hf_study/solve.py /path/to/empty-directory` outside the candidate tree.
