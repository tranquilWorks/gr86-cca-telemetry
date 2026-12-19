# E9.12 • Limiting cases

**Engineering HOLD.** These are model outputs. Hardware, supplier and human review remain open. Use the [operating conditions](../REVISION.md), [assumptions](../VERIFICATION.md) and [first article plan](../bench/first-article/ITP.md) with these tables.

The worst value is the one nearest a listed limit. Reserve uses the same units. Counts refer to rows in the selected source, including summaries where indicated. Several tests reuse the same samples. Use [the exact values](margins.csv) for decisions. Read record numbers with the header as record 1, after decompressing where necessary.

## Within the stated model conditions

| Quantity | Scope | Rows | Screen | Worst | Reserve | Source and record |
|---|---|---:|---:|---:|---:|---|
| C127 and C128 effective pair (µF) | Combined pair, including tolerances and aging | 390 | 13.2–102.96 | 102.168 | 0.792 | [TDK-corners · 175](power/TDK-corners.csv) |
| U121 with voltage-dependent ceramics (V) | Q(V) pair, shared and opposing curves | 336 | 4.9005–5.0995 | 5.091423 | 0.0080770 | [TDK-dynamic · 105](power/TDK-dynamic.csv) |
| U121 FB ripple with voltage-dependent ceramics (mV) | Q(V) pair, shared and opposing curves | 336 | ≥13 | 14.44734 | 1.4473 | [TDK-dynamic · 76](power/TDK-dynamic.csv) |
| Differential pair capacitance (µF) | Individual curve pairs and voltage sweeps | 70 | 13.2–102.96 | 102.168 | 0.792 | [TDK-charge · 23](power/TDK-charge.csv) |
| C127 and C128 terminal contact (mm²) | Minima on all four pads | 4 | ≥0.39 | 0.424097 | 0.034097 | [TDK-fit · 2](power/TDK-fit.csv) |
| C128 to C127 return (mm) | Selected return | 1 | ≥0.2 | 0.245 | 0.045 | [TDK-options · 7](power/TDK-options.csv) |
| C127 and C128 PA (mm) | Selected lands, ±40 µm at each edge | 256 | 2–2.4 | 2.0 | 0.0 | [TDK-etch · 866](power/TDK-etch.csv) |
| C127 and C128 PB (mm) | Selected lands, ±40 µm at each edge | 256 | 1–1.2 | 1.0 | 0.0 | [TDK-etch · 770](power/TDK-etch.csv) |
| C127 and C128 PC (mm) | Selected lands, ±40 µm at each edge | 256 | 1.9–2.5 | 2.38 | 0.12 | [TDK-etch · 1025](power/TDK-etch.csv) |
| Trim probe (mm) | 60 µm tip diameter, 20 µm registration allowance | 4 | ≥0 | 0.02054 | 0.02054 | [fixture · 4](fixture.csv) |
| C407 insertion on grid (mm) | Plated slot grid | 264 | ≥0.03 | 0.06364578 | 0.033646 | [FMR-fit · 936](FMR-fit.csv) |
| USB differential (Ω) | L4 design request | 192 | 81–99 | 85.33070 | 4.3307 | [process · 14](lines/process.csv) |
| USB differential (Ω) | L4 design critical sections on finer mesh | 4 | 81–99 | 85.59603 | 4.5960 | [mesh · 42](lines/mesh.csv) |
| USB differential (Ω) | L4 alternative request | 192 | 81–99 | 85.46471 | 4.4647 | [process · 434](lines/process.csv) |
| USB differential (Ω) | L4 alternative critical sections on finer mesh | 4 | 81–99 | 85.73541 | 4.7354 | [mesh · 26](lines/mesh.csv) |
| USB differential (Ω) | L6 request | 192 | 81–99 | 82.34652 | 1.3465 | [process · 2429](lines/process.csv) |
| USB differential (Ω) | L6 critical sections on finer mesh | 4 | 81–99 | 82.55459 | 1.5546 | [mesh · 36](lines/mesh.csv) |
| USB differential (Ω) | L1 precision | 144 | 81–99 | 97.80620 | 1.1938 | [process · 2825](lines/process.csv) |
| USB differential (Ω) | L1 critical sections on finer mesh | 4 | 81–99 | 98.01084 | 0.98916 | [mesh · 57](lines/mesh.csv) |
| Display differential sample (V) | Matched harness with both terminations | 160 | ≥0.3 | 1.537960 | 1.2380 | [differential · 482](display/differential.csv) |
| USB through life (V) | Characterized USB detector | 10 | 4.35–4.75 | 4.737382 | 0.012618 | [service · 72](inputs/service.csv) |
| Flex level headroom (mV) | 169 kΩ, high at least 3 V, leakage up to 100 nA | 120 | ≥0 | 42.99480 | 42.995 | [flex-DC · 1148](inputs/flex-DC.csv) |
| F1 required at startup (V) | Pickup with 0.75 V diode stress | 8 | ≤12 | 11.97100 | 0.029005 | [inlet-main · 42](protection/inlet-main.csv) |
| Local floor before shutdown (V) | Pickup with 0.75 V diode stress | 8 | ≥8 | 8.230424 | 0.23042 | [inlet-main · 38](protection/inlet-main.csv) |
| UV sequencing (V) | Loaded cable and local offsets | 12 | ≥0 | 1.077369 | 1.0774 | [inlet-display · 13](protection/inlet-display.csv) |
| OV sequencing (V) | Loaded cable and local offsets | 12 | ≥0 | 0.1501639 | 0.15016 | [inlet-display · 8](protection/inlet-display.csv) |
| F101 peak (A) | Worst at each stage including error and legacy stress | 10 | ≤0.8 | 0.7988985 | 0.0011015 | [D101-phases · 4](protection/D101-phases.csv) |
| F101 sustained proxy (A) | 10–16 V local, 250 mV intervals | 24 | ≤0.6 | 0.5561061 | 0.043894 | [D101-supply · 10](protection/D101-supply.csv) |
| U121 load with allowance (A) | 3V3 rise ≥1 ms, C multiplier ≤1.56 | 1,080 | ≤0.93 | 0.9130704 | 0.016930 | [startup · 9889](power/startup.csv) |
| U121 load with allowance (A) | Sensor reference ramp ≥400 µs | 180 | ≤0.93 | 0.8507637 | 0.079236 | [oil-start · 241](power/oil-start.csv) |
| U121 load headroom (mA) | Permitted sequence, 60 °C maximum | 168 | ≥0 | 90.85785 | 90.858 | [load · 458](power/load.csv) |
| U121 junction estimate (°C) | Permitted sequence, 60 °C maximum | 168 | ≤125 | 110.8046 | 14.195 | [load · 469](power/load.csv) |
| SD supply (V) | Permitted sequence, 60 °C maximum | 168 | ≥3 | 3.020264 | 0.020264 | [load · 460](power/load.csv) |
| Module supply (V) | Permitted sequence, 60 °C maximum | 168 | ≥3 | 3.096154 | 0.096154 | [load · 460](power/load.csv) |
| Downstream buck input (V) | Permitted sequence, 60 °C maximum | 168 | ≥4.55 | 4.631007 | 0.081007 | [load · 459](power/load.csv) |
| Excitation input (V) | Permitted sequence, 60 °C maximum | 168 | ≥4.65 | 4.749538 | 0.099538 | [load · 459](power/load.csv) |
| U121 load headroom in fault test (mA) | Forced recharge while writing, prohibited in service | 120 | ≥0 | 11.18519 | 11.185 | [load · 818](power/load.csv) |
| 3V3_SOURCE steady (V) | 4.70 kΩ and 2.00 kΩ, DC | 2 | ≥3.28 | 3.293299 | 0.013299 | [feedback · 20](power/feedback.csv) |
| 3V3_SOURCE with ripple (V) | 4.70 kΩ and 2.00 kΩ, ±30 mV | 2 | 3.25–3.46 | 3.263299 | 0.013299 | [feedback · 20](power/feedback.csv) |
| 3V3 at release (V) | First release at R153, 50m, input through 5.10 V | 57,864 | ≤3.46 | 3.457477 | 0.002523 | [shed-50m · 30781](power/shed-50m.csv.gz) |
| 3V3 at release (V) | First release at R153, 50m-line, input through 5.10 V | 12,096 | ≤3.46 | 3.45747 | 0.00253 | [shed-50m-line · 511](power/shed-50m-line.csv.gz) |
| 3V3 at release (V) | R153, high supply stress through 5.50 V | 24,192 | ≤3.46 | 3.458333 | 0.001667 | [shed-50m-line · 523](power/shed-50m-line.csv.gz) |
| U202 release and reset margin (mV) | Both trips in the operating and stress states | 104 | ≥0 | 36.35475 | 36.355 | [sense · 82](power/sense.csv) |
| U202 release and reset margin at threshold (mV) | Measured DC floor 3.28 V, non-historical states | 104 | ≥0 | 23.05532 | 23.055 | [sense · 82](power/sense.csv) |
| R165 energy-only discharge bound (ms) | Isolated, 5.10 V upper stimulus | 24 | ≤4.2 | 4.157483 | 0.042517 | [CRM-release · 182](power/CRM-release.csv) |
| R160.1 during switching (V) | At R160, normal loading | 168 | ≥4.6 | 4.630688 | 0.030688 | [PWM-floor · 147](power/PWM-floor.csv) |
| R160.1 during switching stress (V) | At R160, forced recharge and write | 120 | ≥4.6 | 4.603353 | 0.0033529 | [PWM-floor · 267](power/PWM-floor.csv) |
| SNS detection (mV) | Operating and conditional edges | 4 | ≥0 | 24.13172 | 24.132 | [PWM-pickup · 5](power/PWM-pickup.csv) |
| U403.3 limits (V) | AC excursions with 36 mV allowance | 1 | 0.9–6.5 | 5.380690 | 1.1193 | [PWM-ports · 2](power/PWM-ports.csv) |
| U151.12 limits (V) | AC excursions with 36 mV allowance | 1 | 3.5–36 | 3.703017 | 0.20302 | [PWM-ports · 6](power/PWM-ports.csv) |
| U151.13 limits (V) | AC excursions with 36 mV allowance | 1 | 3.5–36 | 3.873417 | 0.37342 | [PWM-ports · 7](power/PWM-ports.csv) |
| U152.10 limits (V) | AC excursions with 36 mV allowance | 1 | 0–5.7 | 5.327020 | 0.37298 | [PWM-ports · 3](power/PWM-ports.csv) |
| U403 input (V) | Receiver and charge with onboard antenna | 384 | ≥4.8 | 4.804237 | 0.0042368 | [GNSS-dc · 1274](power/GNSS-dc.csv) |
| GNSS precharged retention (V) | Charged crank, envelope of 128 cases | 1 | ≥2 | 2.193458 | 0.19346 | [retention-summary · 36](retention-summary.csv) |
| C407 periodic pin voltage (V) | Recurring 300 s ON and 10 s OFF | 2,560 | 2–4.3 | 2.464795 | 0.46479 | [FMR-cycles · 3720](power/FMR-cycles.csv) |
| U121 regulation (V) | Issued timestep | 13,632 | 4.9005–5.0995 | 4.906015 | 0.0055154 | [fullIssued · 9606](regulator/fullIssued.csv.gz) |
| U121 FB ripple (mV) | Issued timestep | 13,632 | ≥13 | 13.72818 | 0.72818 | [fullIssued · 2778](regulator/fullIssued.csv.gz) |
| U121 numerical off-time residual (ns) | Issued timestep | 13,632 | ≥0 | 1.817813 | 1.8178 | [fullIssued · 2746](regulator/fullIssued.csv.gz) |
| U121 settled frequency (Hz) | Issued timestep | 13,632 | ≤1000000 | 940442.0 | 59558 | [fullIssued · 8340](regulator/fullIssued.csv.gz) |
| U121 minimum period (ns) | Issued timestep | 13,632 | ≥1000 | 1045.0 | 45.0 | [fullIssued · 8340](regulator/fullIssued.csv.gz) |
| U122 operating current (mA) | Issued timestep | 13,632 | 0.13–30 | 1.277659 | 1.1477 | [fullIssued · 9606](regulator/fullIssued.csv.gz) |
| L121 peak, saturation screen (A) | Issued timestep | 13,632 | ≤14 | 2.080032 | 11.920 | [fullIssued · 335](regulator/fullIssued.csv.gz) |
| L121 loaded RMS, winding rating (A) | Issued timestep | 13,632 | ≤12 | 1.124426 | 10.876 | [fullIssued · 6075](regulator/fullIssued.csv.gz) |
| U121 regulation (V) | Half timestep | 13,632 | 4.9005–5.0995 | 4.905467 | 0.0049668 | [fullHalf · 9582](regulator/fullHalf.csv.gz) |
| U121 FB ripple (mV) | Half timestep | 13,632 | ≥13 | 13.69589 | 0.69589 | [fullHalf · 2774](regulator/fullHalf.csv.gz) |
| U121 numerical off-time residual (ns) | Half timestep | 13,632 | ≥0 | 1.803997 | 1.8040 | [fullHalf · 3002](regulator/fullHalf.csv.gz) |
| U121 settled frequency (Hz) | Half timestep | 13,632 | ≤1000000 | 952943.4 | 47057 | [fullHalf · 8338](regulator/fullHalf.csv.gz) |
| U121 minimum period (ns) | Half timestep | 13,632 | ≥1000 | 1045.0 | 45.0 | [fullHalf · 8338](regulator/fullHalf.csv.gz) |
| U122 operating current (mA) | Half timestep | 13,632 | 0.13–30 | 1.276241 | 1.1462 | [fullHalf · 9582](regulator/fullHalf.csv.gz) |
| L121 peak, saturation screen (A) | Half timestep | 13,632 | ≤14 | 2.065778 | 11.934 | [fullHalf · 351](regulator/fullHalf.csv.gz) |
| L121 loaded RMS, winding rating (A) | Half timestep | 13,632 | ≤12 | 1.124265 | 10.876 | [fullHalf · 6075](regulator/fullHalf.csv.gz) |
| U121 regulation (V) | Wider ceramic range | 13,632 | 4.9005–5.0995 | 4.905917 | 0.0054171 | [fullCap · 9582](regulator/fullCap.csv.gz) |
| U121 FB ripple (mV) | Wider ceramic range | 13,632 | ≥13 | 13.72590 | 0.72590 | [fullCap · 142](regulator/fullCap.csv.gz) |
| U121 numerical off-time residual (ns) | Wider ceramic range | 13,632 | ≥0 | 1.744411 | 1.7444 | [fullCap · 3504](regulator/fullCap.csv.gz) |
| U121 settled frequency (Hz) | Wider ceramic range | 13,632 | ≤1000000 | 940442.0 | 59558 | [fullCap · 8340](regulator/fullCap.csv.gz) |
| U121 minimum period (ns) | Wider ceramic range | 13,632 | ≥1000 | 1045.0 | 45.0 | [fullCap · 8340](regulator/fullCap.csv.gz) |
| U122 operating current (mA) | Wider ceramic range | 13,632 | 0.13–30 | 1.277422 | 1.1474 | [fullCap · 9582](regulator/fullCap.csv.gz) |
| L121 peak, saturation screen (A) | Wider ceramic range | 13,632 | ≤14 | 2.080417 | 11.920 | [fullCap · 367](regulator/fullCap.csv.gz) |
| L121 loaded RMS, winding rating (A) | Wider ceramic range | 13,632 | ≤12 | 1.124426 | 10.876 | [fullCap · 6075](regulator/fullCap.csv.gz) |
| L121, C127, sense and junction (V) | Coupled, installed | 9,213 | 4.9005–5.0995 | 5.094800 | 0.0047001 | [split · 8220](regulator/split.csv.gz) |
| U121 start peak (V) | Coupled, installed | 9,213 | ≤5.0995 | 5.075025 | 0.024475 | [split · 8077](regulator/split.csv.gz) |
| U121 FB ripple with load interaction (mV) | Coupled, installed | 9,213 | ≥13 | 13.16743 | 0.16743 | [split · 2050](regulator/split.csv.gz) |
| GNSS feed before return allowance (V) | Coupled, installed | 9,213 | ≥4.83 | 4.868898 | 0.038898 | [split · 5261](regulator/split.csv.gz) |
| Excitation feed before return allowance (V) | Coupled, installed | 9,213 | ≥4.68 | 4.892073 | 0.21207 | [split · 5239](regulator/split.csv.gz) |
| U151 local DC window (V) | Coupled, installed | 9,213 | 4.58–5.07 | 4.662226 | 0.082226 | [split · 1791](regulator/split.csv.gz) |
| Supervisor and switch input (V) | Coupled, installed | 9,213 | 4.53–5.67 | 4.681309 | 0.15131 | [split · 4961](regulator/split.csv.gz) |
| Excitation rail (V) | U1401 steps with fitted, dense and mismatched load cases | 17,648 | 4.905–5.095 | 4.906898 | 0.001898 | [port · 16803](sensors/port.csv) |
| Sensor reservoir (µF) | Bounded bank and 0–100 µF accessory | 768 | ≤470 | 460.4127 | 9.5873 | [endurance · 6569](sensors/endurance.csv) |
| Oil UV and OV margin (V) | Startup edges | 96 | ≥0 | 0.2430896 | 0.24309 | [oil-trips · 110](sensors/oil-trips.csv) |
| Wired electronics pressure error (V/V) | 15 ft 20 AWG, 10 mA oil branch, through 10 Ω added source resistance | 432 | ≤0.0057 | 0.005315390 | 0.00038461 | [drive · 1950](sensors/drive.csv) |
| Pressure ratio (V/V) | Calibrated station and embedded trim path | 340 | ≤0.006 | 0.001149095 | 0.0048509 | [station · 74](sensors/station.csv) |
| Pressure ratio allocation at 0.76 span (V/V) | E9.12, matched or drift, ≤60 K from calibration | 14 | ≤0.0057 | 0.003164640 | 0.0025354 | [thermal-ratio · 237](sensors/thermal-ratio.csv) |

## Conditions that can fail

Keep these [counterexamples](adverse.csv) in the review. The counts include prior hardware, fault injections and deliberate stress cases. Each failed prediction about a supplier, controller, environment or load remains a test requirement. None of the fractions estimates a field failure rate.

| Test | Scope | Flagged / rows | First example | Disposition |
|---|---|---:|---|---|
| Below additional 13.2 µF challenge | Age-rate hypotheses through ten years | 5 / 20 | [TDK-life-stress · 17](power/TDK-life-stress.csv) | Measure capacitance and loss versus use and reflow history. Retire or requalify out-of-envelope lots. |
| TDK finished dimensions | Selected lands, ±50 µm at each edge | 176 / 256 | [TDK-etch · 1282](power/TDK-etch.csv) | Require finished land dimensions within the drawing, including measurement error. |
| Aging factor below 0.80 | 1 h to ten years, log-law sensitivity | 4 / 30 | [TDK-aging · 19](power/TDK-aging.csv) | Verify actual aging and reflow history. Recheck the envelope for unmapped service life. |
| C407 fit | E9.11 round holes | 264 / 264 | [FMR-fit · 2](FMR-fit.csv) | Use the new slots and inspect leads and finished gaps. Check the continuous fit bound too. |
| USB on L4 | 203um-unchanged at ordinary tolerance | 18 / 192 | [process · 882](lines/process.csv) | Keep stack on hold pending process and TDR. Do not use uncontrolled geometry. |
| USB on L4 | 203um-unchanged at precision on finer mesh | 2 / 4 | [mesh · 23](lines/mesh.csv) | Require signed stack, finished dimensions, coupon and launch evidence. |
| USB on L1 | top at ordinary tolerance | 1 / 144 | [process · 2807](lines/process.csv) | Keep stack on hold pending process and TDR. Do not use uncontrolled geometry. |
| USB on L1 | top at request on finer mesh | 1 / 4 | [mesh · 53](lines/mesh.csv) | Require signed stack, finished dimensions, coupon and launch evidence. |
| USB thresholds | Wider reference, temperature and leakage | 77 / 96 | [service · 2](inputs/service.csv) | Bound USB_REF and leakage. Test both trip edges and removal on each unit. |
| Hot F101 sustained limit | 8–10 V local | 6 / 8 | [D101-supply · 2](protection/D101-supply.csv) | Transient screen only. Verify actual RMS, temperature and pulse life. |
| Activation sequence | Faster reference ramps | 180 / 180 | [oil-start · 2](power/oil-start.csv) | Measure the real U1401 turn-on, sequencing and peak input. |
| Unrestricted RF load | 360 mA processor, 80% efficiency, writing, settled | 12 / 12 | [load · 1322](power/load.csv) | Hold the actual module to 240 mA with card and radio active. Verify the radio configuration and workload. |
| Source DC low | Higher drift, both legs | 1 / 2 | [feedback · 24](power/feedback.csv) | Verify individual grade, lot drift, bias current and temperature of both legs. |
| Release overshoot | 40 mΩ pilot at 5.50 V | 3 / 2,880 | [shed-high-input · 301](power/shed-high-input.csv.gz) | Use 50 mΩ. Bound effective capacitance, current, delay and interconnect before release testing. |
| Discharge without freewheel bound | Isolated, extended 5.10–5.50 V | 2 / 96 | [CRM-release · 184](power/CRM-release.csv) | Require scope proof of current decay, no backfeed or retrigger, resistor pulse duty and case temperature. |
| Restart before isolation | Attempt pickup at 4.55 V while switching | 1 / 1 | [PWM-pickup · 3](power/PWM-pickup.csv) | Require startup before switching and the 4.60 V loaded floor at R160. |
| 30 minute retention | Pit, all parameter variations | 609 / 1,214 | [retention · 14](retention.csv) | No guaranteed pit retention. Verify 2 V at the pin over the full timed outage on the installed unit. |
| Mean charge above 150 µA | Recurring 300 s ON and 10 s OFF | 512 / 2,560 | [FMR-cycles · 2565](power/FMR-cycles.csv) | Bound charge and duty independently of retention. Require written pulse approval. |
| Long crank train | 2 s ON and 10 s OFF, sustained | 176 / 2,560 | [FMR-cycles · 675](power/FMR-cycles.csv) | Do not extend a finite precharged test to unlimited restarts. |
| C407 duty against continuous rating | Repeated empty starts on a 300 s cycle | 2,560 / 2,560 | [FMR-surge · 2](power/FMR-surge.csv) | Require supplier pulse approval and actual duty evidence. Moving installation cannot waive this limit. |
| Hard connection | Issued timestep with hard start | 32 / 32 | [fullIssued · 5806](regulator/fullIssued.csv.gz) | Exclude uncontrolled bank connection. Confirm precharge and timing. |
| Hard connection | Half timestep with hard start | 32 / 32 | [fullHalf · 5806](regulator/fullHalf.csv.gz) | Exclude uncontrolled bank connection. Confirm precharge and timing. |
| Hard connection | Wider ceramic range with hard start | 32 / 32 | [fullCap · 5806](regulator/fullCap.csv.gz) | Exclude uncontrolled bank connection. Confirm precharge and timing. |
| L121.2 versus sense tap | Prior L121 tap | 26 / 224 | [split · 947](regulator/split.csv.gz) | Use the new branch and record every terminal simultaneously. A reading at TP122 alone can miss this fault. |
| Bank handoff | fast precharge control | 30 / 72 | [split · 6586](regulator/split.csv.gz) | Capture actual edges and terminal extrema. Faster operation needs a new analysis. |
| Branch slew | fast step control | 133 / 204 | [split · 1685](regulator/split.csv.gz) | Capture actual edges and terminal extrema. Faster operation needs a new analysis. |
| 5 mV excitation guard | Earlier bank, leakage and controller trials | 683 / 3,680 | [port · 2](sensors/port.csv) | Reject earlier banks. Verify full load step and unloading on both sides of U501. |
| Loop guard including crossover | Hypothetical controller, 2.1 MHz minimum switching frequency | 8,213 / 19,584 | [loop · 2](sensors/loop.csv) | Measure return ratio on the real assembly at load corners. Delay and internal gain are unverified. |
| Trip recovery overlap | Falling edges after a fault | 17 / 96 | [oil-trips · 146](sensors/oil-trips.csv) | Test fault latch and restart. Never promise automatic recovery from a protected fault. |
| Installed pressure ratio | 15 ft 20 AWG, 10 mA oil branch, 22 Ω added source resistance | 72 / 144 | [drive · 1098](sensors/drive.csv) | Confirm the loaded output, temperature, harness drops and leakage. Check sensor accuracy separately. |
| Pressure ratio and span | E9.12, full endurance and step stresses | 41 / 66 | [thermal-ratio · 202](sensors/thermal-ratio.csv) | Verify drift, harness, installed gain and after-soak recalibration. Reject unbounded terms. |
