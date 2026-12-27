# Power and storage decisions · E9.22

Results below are model sensitivities at the indicated conditions. Record input and output on the same time base on the bench. No fitted current, thermal, life, SOA, loop or crank measurements exist.

### Energy path and protection

- F1.3 feeds two 451 fuses. Use both F1.1 and F1.2 returns. The former two high-voltage suppressors were downstream of the blocking diodes. In the first completed −100 V control the main rectifier saw 269.9 V reverse, with the sweep eventually stopping on solver convergence. [D105](https://datasheet.lcsc.com/datasheet/pdf/bb80c1639cb712ddd4de4be2dd3726b2.pdf?productCode=C2990418) now shunts the **unfused entry**. A short there must clear a separately rated upstream harness fuse. No branch fuse can clear that short. Neither automotive installation nor exposure to an uncharacterized source is approved. D103 remains unidirectional and D1101 bidirectional. The two [LTC4367](https://www.analog.com/media/en/technical-documentation/data-sheets/ltc4367.pdf) switches retain separate keyed disconnects. Do not use -1 recovery parts.
- [D101](https://datasheet.lcsc.com/datasheet/pdf/72a98c033cad20d8f20708d2d2bceafb.pdf?productCode=C2912069) uses two anode pads and a large cathode to Q101. The 10 A part gives a less demanding forward-drop operating point. Require ≤700 mV through 800 mA with ≤20 mV additional uncertainty. This still requires cold and hot lot testing. The modeled hot copper from F1.3 to the two fuse inputs is 19.57 and 36.57 mΩ, mutual 17.21 mΩ on the enlarged connector lands. The inlet decks retain the slightly higher earlier path loss for low-line sensitivity. Use ≤100 mΩ hot for the common external path. R1112 damps the powered BOX cable.
- [Powered surge replay](surge.csv) uses 117 short steps with both branches on, 0.1 µs transitions, 20 µs plateau, 0.25 or 4 Ω during the pulse, 1 or 10 µH, 6 or 20 µs response, the upper breakdown at 25 °C, a linear slope to the data-sheet clamp and 12 nH / 300 pF. The [adverse clamp](surge-high.csv) adds 10% to the 104 V knee, raises the slope to 1 Ω and uses 16 nH / 180 pF. D101 reaches 130.18 / 142.78 V reverse vs 150. Q101 or Q1103 sees up to 177.21 V vs 200. A 90 V standoff trial reached 150.29 V on D101 in the adverse case. The 85 V part begins conducting sooner during a sustained high-voltage event.
- Do **not** infer surge survival. The 101 and 177 V sensitivities drive the display clamp above 50 A and the input limiter pin above 41 V. Some peaks exceed the TVS curve anchors. Currents, short-pulse energy and I²t are recorded for sizing. Verify the actual supply waveform, return bounce, FET SOA, reverse recovery, controller delays, cable, fuse clearing and repeated duty. The behavioral controller lacks inductive package and die detail. This replay cannot establish an ISO rating or cover a sustained unsuppressed load dump.

### Normal service and crank

- [Installed thresholds](start.py) at 0.52% combined error give U122 pickup 10.775–11.267 V, dropout 9.811–10.268 V and at least 0.921 V hysteresis. Its release timer spans 21.24–37.08 ms before internal delay. Pickup at 12 V depends on ≤0.60 V diode loss at idle. The 1.15 V control fails. [BOX thresholds](trips.py) with the fitted 576 / 15 / 16.9 kΩ ladder give 11.953 V required upstream and ≥7.107 V at cutoff at 0.9 A with 50 nA added leakage. Scaling all already-hot copper by 1.65 gives 12.001 V in that conservative independent bound. Do not fit a longer or thinner harness without checking both ends.
- [Energized pair](inlet.csv) uses 5.50 and 6.02875 W at the main converter input, a 700 mA / 120 µF BOX stress and 12.6 → 12.2 → 12.6 V in 20 µs per edge. Twelve trials give peaks of 729.17 / 879.34 / 1551.00 mA on F101 / F1101 / common and branch RMS up to 541.13 / 702.09 mA over the simulated record. Add 10 mA once to each against 800 / 900 / 1800 peak and 600 / 750 RMS. VIN ≥10.949 V and D101 ≤659 mV. **Open** fastest calculated rise 0.02021 vs 0.020 V/µs, high-frequency ripple cases and a 16 V, 20 µs transition. The large-step controls include unbounded limiter response and reach 2.069 / 2.219 / 3.555 A. The hot recurrence RMS and instantaneous switching current need actual joint records. A constant-power model cannot verify either.
- [Key and recovery](restart.csv) gives 18 single starts and 60 dip cases with no multiple restarts or failed recoveries. Eight 11.5 V → 12.15 V, 20 µs returns exceed F101 by up to 91.58 mA including allowance. The 1.265× high X7R bank also misses. At 40 µs these cases clear the peak check. Other fast slopes exceed the inherited project rise test. Display and main qualification overlap intentionally. U1101 response, source shape, key timing and actual BOX demand remain measurement gates.
- [Early loss](LOSS.md) separates key loss from an internal interruption. The [168 fitted cases](shutdown.csv) with `early=1` reach ≤192 mV on logic at 4.2 ms from source loss. The isolated socket can still hold 2.776 V then. Apply the separate socket discharge and restart limits. Check for a single boot and timestamped data gap on the approved card after a real dip.

### Conversion

[LM5013-Q1](https://www.ti.com/lit/ds/symlink/lm5013-q1.pdf) drives an internal **7.4 V** rail. The separate [TLV76750](https://www.ti.com/lit/ds/symlink/tlv767.pdf) supplies the actual 5 V loads. Never connect a 5 V device to the intermediate test points. Removing the switching sensor converter removes its 480 mA cycle budget. The new checks are aggregate R128 and L121 current, LDO headroom and dissipation, and loaded 5 V accuracy through the protected sensor connector.

- [Type-3 constant-on-time replay](pre.cpp) includes the 23.2 kΩ timing setting, 22 µH, R128, GPS and 3.3 V input storage, pulsed loads, launch and signed line steps. Two resolutions, 2 and 1 ns, each include 567 local 10–15.7 V cases. Across both, output is 7.1258–7.8561 V, modeled feedback ripple ≥36.72 mV in sampled active cycles, peak 988.1 kHz and winding ≤1.061 A vs 1.25 A. R128 ≤0.9125 A including a 10 mA allocation vs 0.930 A. Logic input ≥6.536 V and sensor regulator input ≥6.517 V. Extending to 9.51–18.5 V gives 7.1032–7.8964 V and 997 kHz. Limited frequency reserve. Verify the actual ramp, minimum off-time, switching clusters, loop and EMI on the assembly. The reduced LDO law uses 9.9–42 µF on 5 V and is for rail loading only. See the [separate outlet test](SENSORS.md).
- The earlier 100 V D1401 sensitivity left only 6.267 V at U1401. The [PMEG2010AEH](https://assets.nexperia.com/documents/data-sheet/PMEG2010AEH.pdf) pair uses one feeder. D1401 blocks reverse charge and D1402 returns stored charge around the LDO per TI §9.1.4. Both cathodes face ANALOG_IN. VF at 1 A is specified to 430 mV in the 25 °C pulse test. The installed stress uses 550 mV plus 220 mΩ and gives ≥6.509 V from 9.81135 V through 15.7 V at U121. The 9.51 V control gives 6.4948 V. The 6.50 V boundary is the LDO line-regulation test condition. Do not accept oil readings in dropout. Check inlet, storage and diode at 0 °C and simultaneous peak load. See [reverse test](LOSS.md).
- [Bias samples](bias.csv) are Taiyo Yuden MCAST32MSB7226KPNA01 series-model evaluations from 0–85 °C. Source model hashes are per temperature and bias. Complex impedance agrees with ngspice at sampled frequencies. Use 11.8 µF per logic site and 6.85 µF per intermediate site in the low cases, including 0.9 initial and 0.9 aging factors. Recheck mounted incremental capacitance and charge. Models do not guarantee lot minima. The 10 V TDK pair on earlier issues is absent.
- [TPS62903](https://www.ti.com/lit/ds/symlink/tps62903.pdf) uses forced PWM, a 1 µH inductor and VOS at local output. Its 18 kΩ / 3.92 kΩ divider gives 3.355 V nominal, 3.302–3.409 V modeled including reference, bias and resistor spread. The [distributed replay](logic.csv) spans 8448 trials per resolution. It applies an explicit response lag and current-slope bound, with a triangular charge correction. Through 2 µs delay, source 3.2824–3.4291 V and socket ≥3.232 V. At 3 µs the 30 mV excursion target misses by 0.108 mV. At 5 µs it misses by 19.6 mV. Establish actual step response and ≥45° / 6 dB stability. The former reverse-biased U152 power switch and its BIAS pin are gone. The new U152 is a supervisor. Its falling bus threshold spans 6.153–6.436 V. Confirm reverse flow through disabled regulators as well as turn-off.
- U801 still requires ≤50 mV live switch drop and ≤300 mV absolute differential under the original respective conditions. For a changed feed, compare **simultaneous** current and RON to these outcomes. The earlier 244 mA remains the fallback for 206.5 mΩ. In release modes 6–10 the 160 mΩ case peaks at 277.4 mA or 44.4 mV. The low-resistance control reaches 339.1 mA vs 345 mA low limit. Cold plug, minimum load, overlap, card busy and partial bias require bench checks. See [clock and bidirectional timing](LINK.md).

### Reproduce

Use an empty directory and set `src` to this directory and `NGSPICE` to the absolute simulator executable. Requires a complete checkout, Python with NumPy 2, ngspice and g++ with OpenMP. The original inlet and crank records were run with the 90 V knee model below breakdown. D105's resistance and capacitance below the knee are unchanged.

```sh
export PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1
python3 "$src/start.py"
python3 "$src/trips.py"
python3 "$src/feed.py" >in38.csv
python3 "$src/key.py" >key38.csv
python3 "$src/report" 38
python3 "$src/pulse.py" >pulse.csv
TV=114.4,1.,16,180 python3 "$src/pulse.py" >adverse.csv
python3 "$src/pbrief" pulse.csv adverse.csv
for m in pre logic
do
    g++ -std=c++17 -fopenmp -O3 -ffp-contract=off "$src/$m.cpp" -o "$m"
done
./pre >case.csv
./pre 47000 23.2 .001 >close.csv
./pre 47000 23.2 .002 150000 29400 22 1000 .75 4.7 .80 >diode-control.csv
python3 "$src/corners" case.csv close.csv diode-control.csv
./logic >ld.csv
./logic .002 >ld2.csv
python3 "$src/ldread.py" ld.csv ld2.csv >logic.csv
python3 "$src/short"
```

### Flex input

The previous BAS116 negative clamp allowed +36 V to put the [TLV3011B](https://www.ti.com/lit/ds/symlink/tlv3011.pdf) above its +7 V absolute rating. [D1202](https://assets.nexperia.com/documents/data-sheet/BZX84_SER.pdf) is now a 10 V shunt at R1211, eliminating two vias and the remote clamp stub. Pin 1 anode returns to ground, 2 is unused, 3 cathode sees the filtered line. At +36 V the limited current is below 5 mA. The [fault cases](flex-faults.csv) take 10.2 V plus 8 mV/K × 100 K and a separate 1.25 V forward allowance. IN+ stays within −0.270 to +2.395 V. The negative stress can leave the functional input range. A bipolar fault is not a usable pulse. Check powered and unpowered leakage and local ground shift.

[CRCW1206-HP](https://datasheet.lcsc.com/datasheet/pdf/5c92b12815ab609747085554e6dd3bae.pdf?productCode=C313977) replaces the precision 1 W part. Even applying 36 V across the full 10 kΩ minus 4% yields 135 mW vs 750 mW at 70 °C. The reflow land pair uses 1.05 × 1.80 mm pads and 1.50 mm gap. R1214/R1215 reuse the fitted 47 kΩ and 22 kΩ codes, moving nominal decision to 0.396 V and drawing 18 µA. Keep J706.3 on a powered external driver with a local return. No internal pull-up.

[Pulse calculation](flex.py) first reproduces the prior 1728 edge pairs, then calculates both threshold extremes and independent hysteresis edges. At 100 pF clamp loading and 1 µA leakage, every event crosses. For ≥3 V high, ≤0.8 V low, ≤10 kΩ source, ≤2 nF cable and ≤100 nA board leakage, [sampled margins](flex.csv) are ≥110 and 194 mV with worst width error 38.62 µs including 4 µs per edge. The 150 pF / 10 µA stress reaches 46.47 µs. Confirm actual pulse widths, low level, RC response and interrupt capture. Run `python3 flex.py` and `python3 flex.py faults` from this directory.
