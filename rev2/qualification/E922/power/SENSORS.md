# Shared excitation and oil pressure

J701 is the oil sensor. J702–704 share its protected supply. Use at most 75 mA total, 100 µF external and the specified returns. A branch short can invalidate **all four** measurements. With power off, verify no continuity between the private U501 RTN and the fixture ground through test equipment.

## Hardware decision

A 100 ns, 75 mA load edge exposed the importance of local bypass. C534–C537 now reuse the fitted Murata 1 µF, 16 V X7R. Require ≥0.35 µF mounted at bias. Two of the existing Taiyo 22 µF code supply C504 and C505. That eliminates the previous third part and a separate feeder. C502 at the switch input increases to 4.7 µF. C503 and C907 use the same parts and lands. Keep the R507 20 mΩ shunt intact.

With only these changes the low-resistance path still rang. The simulated switch current reached 88.25 mA rounded up. [R1402](https://datasheet.lcsc.com/datasheet/pdf/10b101aabc31b8d52f24ab595abb1b9f.pdf?productCode=C2934258) now splits the 5 V copper before the port and supervisor. It leaves TP1401, the bleeder, D1402 and the analog supply tap upstream. 100 mΩ ±1%, 0805, 125 mW at 70 °C. Allow 6% total in service, including up to 600 ppm/K and a 60 K change. Even 135 mA dissipates <2 mW. Check U152 VDD, MR, 3V3_ENABLE and switch operation together under a port short.

| [ngspice](ports.py) branch | Cases per resolution | Lowest outlet | Highest outlet | Peak switch | Peak LDO |
|---|---:|---:|---:|---:|---:|
| Small local capacitance, no damper | 64 | 4.89573 V | 5.07060 V | 75.66 mA | 120.24 mA |
| Revised capacitors alone, J701 control | 80 | 4.91660 V | 5.05710 V | 88.25 mA | 143.01 mA |
| Revised capacitors and R1402 | 320 | 4.90859 V | 5.05069 V | 78.79 mA | 128.64 mA |

[Fine results](ports.csv) use a 10 ns maximum step. The table rounds outward across 10 and 25 ns. Force the full load at one connector at a time, then release. Include 550 µA standing load. With 42 mA upstream for R1401, electronics and uncertainty, the LDO result is inside the 135 mA intermediate-bus allowance. The former 85 mA sensor-only budget excluded the analog branch and new intentional bleeder. Keep the separate 79 mA fresh and 80 mA aged switch limits. The modeled −2.681 mA minimum switch current corresponds to <0.7 mV across its channel vs the 5 mV minimum reverse threshold. Confirm across turnoff and prebias without assuming diode behavior.

- [Positive transfer matrix](ports-R.csv) in mΩ from R507.2 at 105 °C, 80% trace width and 35 µm mesh. This includes the filled plane connections a track-only graph missed. The local split gives 4.88 + 17.93 mΩ from U1401.1 to U501.1 plus R1402, then 41.70 mΩ to R507 and ≤51.23 mΩ to any port. Check the actual ground return, rise and coupling. Lowest simulated spare is 3.59 mV beyond the 5 mV outlet guard. Do not spend it twice.
- Assume 80–250 mΩ at U501. TI specifies RON from 100 mA. Check below that point on the pilot. Response indices 0–7 alternate low and high references at 0.5, 2, 5 and 10 µs RL time constants. Use 25 mΩ source resistance and 9.9 or 29 µF local. The 0.35 and 1.8 µs inductance/resistance scaling, added local inductance, ESR, 100 µF loom stress and selected combinations are sensitivity assumptions. No measured controller transfer, loop margin, cable or return-path waveform is available. Apply 4.905–5.095 V including instrumentation error. Verify 4.9005–5.0995 V at all 5 V consumers. The installed TLV767 output sample at 5.1 V gives ≥12.36 µF at 100 kHz before extra tolerance and aging and ≥3.02 mΩ at 385 kHz. Check actual capacitor ESR against 2–500 mΩ.
- A 7.90 V to 4.90 V drop at 135 mA produces 405 mW before quiescent losses. The [DRV package](https://www.ti.com/lit/ds/symlink/tlv767.pdf) reference-board 77.7 K/W gives about 92 °C junction at 60 °C local. Measure exposed pad temperature and thermal coupling with both converters, the BOX and storage active.

## Limits to measure

[Start calculation](launch.py) uses [TPS26600](https://www.ti.com/lit/ds/symlink/tps2660.pdf) thresholds with ±50 mV private return and ±150 nA. With 0.92% upper and 0.52% lower spread the rising trips are ≤4.685 and ≥5.266 V, leaving ≥166 mV against a 150 mV requirement. The 1.5% / 1.2% control leaves only 114 mV. After an overvoltage, OVP release can require input below 4.88 V. Require a clean power cycle after a latched fault. Verify SHDN ≥1 V enabled and ≤0.4 V forced low for calibration. Check the 113 kΩ ILIM at 5 V. Nominal calculation gives 106 mA. TI's 120 kΩ, 24 V characterization cannot establish that limit.

The [10 µF timing part](https://www.tme.com/Document/2b76ced4b7fb8971849fdda2a9093492/C0805C106J8RACAUTO.pdf) operates near 0.22 V for a 5.15 V ramp. No polymer leakage allowance is borrowed. At 7.8 µF fresh with 1.47× output charge, including 100 µF external, the calculated peak is 78.771 mA. At 6.55 µF with 1.56× charge it is 79.488 mA. The 5 µF counterexample exceeds 80 mA. At 12.7 µF maximum, 3.75 µA net charge and the previous slow timing assumptions, FLT releases by 2192 ms and data by 2372 ms. Hold the measured limits to 2757.082 and 3000 ms from F1. Check sustained load, peak current, every initial condition, real FLT timing and complete discharge.

Run in an empty directory with `src` set to this folder and `NGSPICE` to the executable.

```sh
python3 "$src/launch.py"
OPENBLAS_NUM_THREADS=1 python3 "$src/ports.py" >coarse.csv
OPENBLAS_NUM_THREADS=1 python3 "$src/ports.py" .010 >fine.csv
python3 "$src/pguard" coarse.csv fine.csv
```

## Divider, pickup and calibration

R511 and R521 use [6.8 kΩ](https://datasheet.lcsc.com/datasheet/pdf/19fb9d121ec124c867093c26b2505da9.pdf?productCode=C351550). R512 and R522 use 10 kΩ from the same PTFR family, 0.1% and 10 ppm/K each. Lower impedance reduces the effects of hot input current and surface leakage. At 5.10 V the fitted pair draws ≤305.1 µA steady including 1 µA leakage. Allow 0.76 mA initially into each empty 22 nF filter. The [Honeywell MIP](https://prod-edam.honeywell.com/content/dam/honeywell-edam/sps/siot/ja/products/sensors/pressure-sensors/industrial-pressure-sensors/mip-series/documents/hon-ia-hss-mip-series-high-pressure-datasheet-en.pdf) sees more than 2 kΩ even at the edge. The 4.05 kΩ Thévenin resistance and 22 nF give a nominal 89 µs pole time. Check steps, noise and settling with the actual loom and converters operating. Neither sender accuracy nor atmospheric reference error is in the electronics allocation.

Run `python3 -B ratio.py` here. The [calculation](ratio.py) uses the retained 144 hot 20 AWG, 10 mA sender cases with up to 65 mA at the other ports. The maximum modeled drop is 11.06 mV. The 4.905 V lower outlet limit would then give ≥4.893 V at the remote sensor. Retain 95 mV and 4.75–5.25 V on the real 15 ft harness. Check the complete loom, return and contacts. Nominal 5.000 V now gives **2.97619 V** at the reference buffer. Require ≥100 mV measured calibration span and ≤40 mV connector-domain raw reference error. The endpoint estimates give ≥109.47 mV and ≤17.46 mV respectively.

| Absolute ratio error, including the 0.00130 installed fit allowance | 380 µA × 10 Ω challenge | Loaded signal calculation |
|---|---:|---:|
| Original 16 kΩ / 22 kΩ, 60 K | 0.006180 | 0.005639 |
| Fitted pair, 60 K | **0.005659** | **0.005439** |
| Fitted, 60 K, low signal challenge | 0.004146 | 0.002675 |
| Fitted, 85 K | 0.006098 | 0.005878 |
| Fitted, 60 K with 500 ppm independent additional drift | 0.006423 | 0.006203 |
| Fitted, 60 K with 10 MΩ leakage paths | 0.006621 | 0.006400 |

Upper bounds in the table are rounded up from this model. Keep ≤0.006 and the tighter 1.125 psi equivalent, **0.00570** for a 0.76 calibrated span. The working range assumes ≤60 K movement from calibration at the individual parts and ≥40 MΩ insulation across each resistor. Inspect for residue and moisture, recheck coefficients before track use and recalibrate after drift. Aging and the wider thermal range remain unqualified. Do not use a stale calibration to clear an oil warning.

- [Return transfer at 100 µm](ground-100.csv) and [125 µm](ground-125.csv) gives 166.75 and 165.19 µV respectively after referring to the connector. Entries in mΩ are from two shifted finite-volume meshes of the filled ground planes relative to U905.8 at 105 °C, 80% trace width and both return exits tested individually. Include the difference between AVSS and REFN. The model applies 110% of the larger estimate plus 100 µV positive pickup allowance. J701.1 vs R521.1 differs by 0.790 mΩ under the main oil load, with another 147.89 mΩ on the sense tap at 306 µA. The 10 mA sender, 65 mA auxiliary loads at ≤0.026 mΩ transfer difference and tap give <55 µV combined. The 75 mA single-port load is a supply challenge. Do not use that load to calibrate oil pressure. Measure relative pickup under radio, card and BOX activity. Bound time-separated excitation change to 1 mV for accepted samples.
- The [ADA4097-2 B grade](https://www.analog.com/media/en/technical-documentation/data-sheets/ada4097-1-4097-2.pdf) estimate includes 10 nA hot bias, 90 dB loaded open-loop gain, 101 dB common-mode rejection, 160 µV offset movement and a separate 550 µV low-input case. 3σ white noise assumes 1 kHz effective bandwidth. The [ADS112C04](https://www.ti.com/lit/ds/symlink/ads112c04.pdf) operates at gain one with PGA bypass. The internal monitor scale affects both channels. Bound its change to 0.21% and include both fitted intercepts. These are assumptions for a **measured** acceptance sweep, including ADC drift, source impedance, channel skew, quantization, transients and calibration uncertainty. Check intact and open senders, each short, unpowered inputs, powered recovery, invalid codes and actual zero. No external 12 V sensor drive is allowed.

The [firmware](../firmware/README.md) rejects the earlier calibration and out-of-budget fitted pairs. The [oil replay](../firmware/recorder/oil-HOLD.csv) uses the new reference code and unchanged host timing challenges. With supplies ready by 2.757082 s, all 1991 allowed rate settings reported by 2.890013 s in the specified host scenario. The earlier control missed 1541. An injected late loop or acquisition stall still defeats the deadline. Measure from F1, including flash and scheduler latency.
