# GR86 telemetry Rev 2 · E9.19 independent review

**Hold both 25-board orders. Continue engineering.** The next milestone is a defensible circuit and a layout that can be built for first-article testing. The design still needs a decision on SD shutdown, correction of two recorder behaviors, power margin across independently varied parts, and fabrication limits. Starting final routing with those decisions open risks rerouting the most sensitive area.

Reviewed [7459032](https://github.com/tranquilWorks/gr86-cca-telemetry/commit/74590327284b6c1cb43ce57abe78d63b55b50256) on `design/asc-r2d-e919-power-integration`, direct child of handoff `a41d596`. See the [assignment and submitted results](https://github.com/tranquilWorks/gr86-cca-telemetry/tree/74590327284b6c1cb43ce57abe78d63b55b50256/rev2/reviews/B3-E9/4633528) and [candidate directory](https://github.com/tranquilWorks/gr86-cca-telemetry/tree/74590327284b6c1cb43ce57abe78d63b55b50256/rev2/qualification/E919). All short paths below start in that directory.

## What is worth keeping

- All 13 supplied power-interruption cases reproduced on the actual E9 worker in the host fixture. The original GPIO48 failures improve. The submitted build records show matching target builds. Preserve the new power and contact checks, independent 150 ms discharge and 90 ms startup waits, and the 9.4 nF option during the next comparison.
- The earlier always-powered charger and empty GNSS store traces now fail. The agent added a rejection for mixed logger and display evidence. Keep the historical failure fixtures.
- The fresh KiCad export matches all 1,163 pin keys on 276 nets. No configured ERC, schematic parity or other DRC findings appeared beyond the 87 open connections on 34 nets. The three additional opens relative to E9.18 are on 5V_VIN, 5V_EN and 5V_UV_RELEASE. All 87 match the held list. The power and signal paths are incomplete.

## Next assignment for the local agent

Use E9.19 as an immutable baseline. Make the next candidate in a separate worktree and revision under the existing repository conventions. Preserve owner changes, earlier evidence, the original thresholds and the permitted crank dropout. Start firmware, analog, inspection and manufacturing work in parallel. Give one person or process responsibility for the KiCad files. The following work can proceed offline.

### 1. Make data loss and terminal card faults unambiguous

[Recorder source](https://github.com/tranquilWorks/gr86-cca-telemetry/blob/74590327284b6c1cb43ce57abe78d63b55b50256/rev2/qualification/E919/firmware-source/firmware/rev1/cca_telemetry/src/recording/recorder.cpp) · [First-article criteria](https://github.com/tranquilWorks/gr86-cca-telemetry/blob/74590327284b6c1cb43ce57abe78d63b55b50256/rev2/qualification/E919/bench/first-article/CAPTURES.md) · Replay group `logger`

| Reproduced on the compiled host worker | Required result |
|---|---|
| After the first sync, GPIO48 went low at 2,010–2,090 ms from worker entry. Eight CAN captures were injected during the gap. The two files contain sequences 0–49 and 58–107. Both status paths report zero drops and the logger reports recording. | Count post-start offline losses once, across single and grouped records. Preserve the gap, latch DATA LOSS through remount and same-boot reconnect, and avoid flagging normal pre-first-mount acquisition. Test the actual display and BLE consumer. |
| With a seated card, persistent initialization failure stopped after mounts at 734 and 1,019 ms. A PG pulse at 1,200–1,220 ms caused mounts at 1,501 and 1,786 ms with zero contact openings. A nonrecoverable EIO also retried at 1,530 ms. | Keep the terminal fault independent of rail validity. Only a verified removal, discharge and fresh insertion can clear it. Preserve autonomous recovery after an ordinary PG interruption on healthy media. |

The terminal wait uses `media::stable()` near line 510. The producer increments `offline` near lines 552–571 while both status paths near lines 661–685 report only overflow and abandoned records. Retain a boot-first timestamp and add a per-session sync timestamp. The first and recovered syncs in this fixture were 1.950 and 3.521 seconds from simulated boot. The recovery proof must use the latter. Add a detect-only case with PG held high, a PG-only case and a control without the artificial stale queue item.

### 2. Decide how the SD bus stops before freezing the schematic

The falling PG threshold can occur below the project's valid rail window. U151's [TI RESET specification](https://www.ti.com/lit/ds/symlink/lm63625-q1.pdf) allows 91–95% of feedback and 10–30 µs deglitch. Even an immediate ISR cannot restore time already lost before the edge.

- Compute the earliest warning, minimum usable stored energy, worst detection and command latency, in-flight card behavior and time until any rail or I/O limit fails. Use a shared clock from F1 through the last possible SD command. Include driver retries, masked interrupts and the interval between final check and bus assertion.
- If worst-case slack is nonpositive or cannot be guaranteed, implement an upstream warning and hardware inhibit or isolation option in editable CAD before final routing. Check partial power, pin injection both directions, 10/20 MHz operation and safe behavior during a transfer. Do not claim interrupted data as durable.
- Verify uninterrupted valid rails for at least 20 ms before access, logic at or below 0.30 V by 4.2 ms and SD at or below 0.30 V by 140 ms without rebound. Check actual socket off time, contact stability and readiness independently. The [TPS22917 timing table](https://www.ti.com/lit/ds/symlink/tps22917.pdf) gives typical values. Its enable-to-90% time differs from the [SD host ramp](https://www.sdcard.org/cms/wp-content/themes/sdcard-org/dl.php?f=Part1_Physical_Layer_Simplified_Specification_Ver5.10.pdf#page=192) measured from 0.5 V to stable supply. Check the 0.1–35 ms recommendation, stable interval and 74 startup clocks at J801 before increasing CT.

### 3. Solve both regulators against the same loads

**U121 enable.** The submitted 2.2 kΩ R126 network fails four of 105 dense imposed falls. I repeated a 16 V, 64 µs fall at 12.5 ns with R140 at 663 kΩ, C132 at 1.53 nF, C134/C141 at 0.94 nF, C135 at 20.68 pF, threshold 0.8 V and KP 0.06. Changing only the upper R126 corner from 2,255 to 2,050 Ω reduced EN minus VIN from **305.140 to 280.496 mV**. The imposed fall has not been demonstrated at the fitted inlet. The [TI absolute limit](https://www.ti.com/lit/ds/symlink/lm76002-q1.pdf) is 300 mV above VIN.

Try 2.00 kΩ at R126 only. [Vishay CRCW06032K00FKEA, C844924](https://www.lcsc.com/product-detail/Chip-Resistor-Surface-Mount_Vishay-Intertech-CRCW06032K00FKEA_C844924.html) is an identity lead. Leave R166/R901/R902 at 2.2 kΩ. Verify source, dissipation, threshold, cold pickup, leakage, both EN polarities, clamp, chatter, wiring transients, startup and full-load operation with independent tolerances. Retain 0 ≤ EN ≤ VIN during operation, the absolute limits at all times and uncertainty. If no network clears realistic waveforms, change the drive circuit. Replay group `en`.

**R128 and SD startup.** The submitted forced-current probe exceeds 930 mA in 13 of 32 services. The more favorable calculation assumes a fixed 25 mΩ T–X link and correlates bypass capacitance with divider sign. I kept the project's 4.84 V and 4.67 V X/Y floors and 30 mV uncertainty, then varied the path and bypass independently in `buck/physical.py`. All rows below use hot16, three attempts, immediate draw, 360 kHz, 0.55 duty, 0.5 phase, 65 mΩ polymer arm and a 5 ns step.

| T–X | X bypass | P bank | Inclusive startup | Raw R128 | Write interval |
|---|---|---|---|---|---|
| 25 mΩ | 6.65 µF | 28 µF | 924.173 mA | 923.780 mA | 908.535 mA |
| 25 mΩ | 16.44 µF | 28 µF | 928.936 mA | 928.543 mA | 913.292 mA |
| 22 mΩ | 16.44 µF | 28 µF | **932.815 mA** | **932.422 mA** | 917.171 mA |
| 22 mΩ | 16.44 µF | 35 µF | 928.330 mA | 927.937 mA | 912.687 mA |

The third row retains +23.540/+16.915 mV guarded X/Y margin. At 15.713 V local it still reaches 932.420 mA. The 22 mΩ test represents the nominal 20 mΩ resistor and 2 mΩ path. Establish actual parasitics. The 35 µF sensitivity leaves only 1.67 mA in this case. Cross low and high resistance, X/Y banks, P storage, charge, input, clock phase, retries, efficiency and simultaneous demand. Compare realizable damping and inrush options. Include displacement current in the main decision. Retain 10 mA uncertainty exactly once, winding ≤1.25 A, transfer ≤930 mA and 4.9005–5.0995 V at P/A/S/T. Replay group `r128`.

**U151 stability and transient response.** The default `auxiliary/experiment.py::trial` varies inductance, clock and input with temperature. That misses combinations allowed by the individual studies. The [L151 specification](https://www.coilcraft.com/en-us/products/power/shielded-inductors/molded-inductor/xgl/xgl6030/xgl6030-682/) gives 6.8 µH ±20% initially. The 4.352 µH extreme below includes the project's additional stress allowance.

| Independent challenge | Result |
|---|---|
| Hot model, 4.55 V, 360 kHz, upper reference, 108 mΩ, 40/38/12 µF, 1 mΩ, 0.25 nH, 658.6 mA and 336.6 pF. Change L151 from 8.16 to 6.8 to 5.44 µH. | Gain margin falls from 6.089 to **5.874 to 5.725 dB**. At 4.67 V and 5.44 µH it is still 5.983 dB. |
| Cold model, 5.10 V, L151 4.352 µH, 92 mΩ, 10 mΩ, 0.25 nH, 323.4 pF, 12 µF switched bank, 0.05 phase. Change only 440 to 360 kHz. | Upper margin falls from +1.342 to **−0.024 mV** at 2.5 ns. At phase 0.50 it is −0.109 mV. The raw voltage stays below 3.46 V but consumes the 5 mV reserve. |
| Try 270 pF ±2% in the hot 5.44 µH, 34.476 µF case and cold 12 µF, phase 0.50 case. | Hot gain improves to 6.227 dB. Cold headroom worsens to **−0.255 mV**. A hypothetical 500 ppm additional drift per leg restores +2.136 mV there. The installed divider must support any such credit. |

These are conditional model misses. The cold and hot extremes use the existing −40/125 °C component and copper stresses. Establish which combinations can coexist within the intended 0–60 °C ambient application. Do not infer physical instability or a production yield from counts. Replay groups `gain` and `transient`.

I also ran 3,072 transient cases at 360 kHz, 40/38 µF, 1,000 ppm extra drift per leg, 0.1 µs edges, 1 ms hold and 10 ns maximum step. Each row crosses C170 ±2%, L151, VIN, ESR, ESL, R153, temperature, phase and reference sign. Every 12 µF miss occurs at −40 °C, 4.352 µH and 5.10 V. Establish whether that triple is physically supported. Retain the 8 µF cases as a lower-storage challenge.

| Nominal C170 | 12 µF misses | Worst high-side spare at 12 µF | 8 µF misses |
|---|---:|---:|---:|
| 330 pF fitted | 5 / 512 | −0.109 mV | 102 / 512 |
| 270 pF trial | 8 / 512 | −0.255 mV | 158 / 512 |
| 220 pF trial | 20 / 512 | −0.418 mV | 190 / 512 |

Compare a supported tighter ratio or matched divider and compensation together, or enforce and verify load sequencing including release. Keep the 1,000 ppm case. Prove minimum differential capacitance at bias and maximum integrated startup charge separately. The upstream study already reaches 1.249054 A at 172.582 µF equivalent startup charge and fails at 173 µF. Verify both rails at ≥45° phase and ≥6 dB gain margin, including high ESR, card off, partial charge and powered states. If no credible component envelope passes, change the circuit or regulator before layout.

### 4. Repair the inspection decisions

[GNSS inspector](https://github.com/tranquilWorks/gr86-cca-telemetry/blob/74590327284b6c1cb43ce57abe78d63b55b50256/rev2/qualification/E919/operator/rails.py) · [Station history](https://github.com/tranquilWorks/gr86-cca-telemetry/blob/74590327284b6c1cb43ce57abe78d63b55b50256/rev2/qualification/E919/operator/custody.py) · Replay groups `gnss` and `archive`

1. A03 accepted 15.20 ±0.10 mV across R412. At 319.11 Ω the upper current is **47.95 µA**, above the 45 µA budget. Divide the guarded maximum drop by the minimum calibrated resistance. Without a tighter measured bound the maximum guarded drop is **14.35995 mV**. Keep 340.89 Ω for maximum voltage loss at a given current and for the lower current estimate. Update the code, operator procedure and fixtures together. Account for any local C406 current when interpreting receiver current.
2. A03 accepted a 200.681 mV drop in one second after 1,500 s because the earlier bins discharged more slowly. The inspector's 205 µA, 0.2961 F, ESR and probe allowances give 20.856 mV for this window. Enforce local and sliding-window bounds as well as the cumulative bound. Test exact limits, interval alignment, impossible steps and a healthy trajectory.
3. I05 archive review still accepted a simulated pack after deletion of its display ownership entry. New transitions already check that index. Apply equivalent consistency and orphan checks in `registered()` and include the owners table in the fixture. This test concerns retrospective acceptance. It did not demonstrate that a new claim could be made.
4. Independently resolve the C409 charger tail. The submitted adverse result still permits +0.187 µA at 25 ms. Test the modeled 1 MΩ bleed or another termination against the entire 10 µA drain allocation, metrology and 300 s charge / 1,800 s isolated retention. Keep signed R413 upper current ≤0 after 25 ms. Do not spend the same leakage reserve twice.

### 5. Settle factory constraints in parallel

[Factory inputs](https://github.com/tranquilWorks/gr86-cca-telemetry/tree/74590327284b6c1cb43ce57abe78d63b55b50256/rev2/qualification/E919/factory) · [Design inputs](https://github.com/tranquilWorks/gr86-cca-telemetry/tree/74590327284b6c1cb43ce57abe78d63b55b50256/rev2/qualification/E919/design) · Replay group `cad` and separate factory check

**What the agent can prepare immediately**

- Correct unsent RFQ item 3 to **seven Micro-Fit headers with 42 contacts** at F1 and J701–J706. Ask whether 0.254 mm is an artwork or finished annulus requirement. Cover the four J1201 slots, four J202/J203 pins and both C407 leads too. Retain the J706/R1215 fit conflict, tool access and the conditional C407 alignment and secondary solder requirements.
- Ask for an explicit 0.150 mm width and space decision on the selected 2 oz external layers. JLC's [multilayer table](https://jlcpcb.com/capabilities/pcb-capabilities) gives 0.15 mm while its [copper guide](https://jlcpcb.com/help/article/jlcpcb-copper-weight) gives 0.16 mm. Of 4,444 segments, 427 on 36 nets are narrower than 0.160 mm. On a scratch copy changing only outer logic clearance to 0.160 mm produced 126 clearance reports on 125 pairs. These counts overlap and are conditional. Preserve the stronger automotive rules. Prepare a provisional fallback if 0.150 mm is unavailable.
- Request [Standard PCBA panel rails and fiducials](https://jlcpcb.com/capabilities/pcb-assembly-capabilities), depanel clearance, pressed stack, dielectric and etch tolerances, USB impedance in both orientations, hole and via treatments. Resolve the 79 via-face requests on 78 drills. The via at (45.625, 19.0) mm has both a top fill-and-cap request and a bottom mask decision.
- Reconcile the raw paste to the actual exported stencil. Keep all 31 lands at U401 and the five DNPs dry. Resolve J1201's four stake apertures separately. Keep C407 factory-installed after both SMT passes. U401 PA1616D remains the sole owner-installed part.
- Refresh exact intake for L121 Würth 7443551181 and D122 Nexperia BZT52H-C24-QX first. The archived 163 factory MPNs reconcile to 357 SMT and 10 through-hole placements, 52 secondary joints and 9,175 net parts per batch. The historical floors of 9,336 separately and 18,501 pooled omit unknown commercial terms. There are 41 missing balances including the two unmapped parts, 11 other historical one-lot shortfalls, and two further pooled deficits at F101 and R165. Only ten rows contain historical orderable quantities. Verify R503 as well. Obtain recorded attrition, packs, MOQ, lifecycle, exact placement approval, dated allocations, month-six shelf life and landed cost for each build. Historical deficits are not current stock determinations.

**What must come from outside the model**

Written factory limits and real sourcing evidence require supplier access and owner-authorized exchange. Characterization requires physical parts or a separately approved coupon or engineering build. Prepare those requests and a minimal measurement plan without sending, reserving, ordering, powering hardware or merging to main.

### 6. Define completion in three decisions

| Decision | Evidence needed |
|---|---|
| Circuit ready to route | New failure cases become passing acceptance tests on the candidate. Power-loss control has a defensible timing budget or implemented hardware response. Supported power corners meet the unchanged limits. Fabrication constraints and any approved changes are reflected in CAD. If data are missing, continue provisional layout and identify the exact measurement or supplier answer needed. |
| Ready for an independent first-article decision | Finish the 87 opens and any created by changes. Require zero unconnected items, no unexplained ERC/DRC or parity findings, fresh netlist, actual copper and return extraction, thermal, SI and USB review, mechanical and CAM checks, stencil readback, BOM, placements and verified cost. Rebuild the actual logger twice, verify the display, blank packages and full readbacks, rerun host and station suites and bind every file to one revision. Recheck against the pinned toolchain. |
| Ready for the two production lots | Qualify independently approved first articles against the 16 outstanding physical dispositions. Demonstrate F1-to-BLE and F1-to-first durable telemetry sync independently within five seconds including retries and error. Verify truthful gaps across restarts and same-boot remounts, calibration and old files. Close loop, thermal, input, fault, isolation, GNSS, CAN, sensor, display and USB tests. Require human disposition and dated commercial confirmation before either production order. |

## Verification boundary and replay

The [replay kit](replay/README.md) includes the scripts, console output and transient tables. It reads a trusted checkout at `74590327284b6c1cb43ce57abe78d63b55b50256` and builds in scratch. The PCB SHA-256 is `8b2a4518eb2b04822e65ea62d78296465465d0555f618cf90699eb1575421b5d`. The review used GitHub files pinned to that commit, KiCad CLI 10.0.8, Python 3.12, GNU C++ 14.2 and shared ngspice 44.2. A03 was replayed at function level with the inherited retention function and the four candidate edits. I05 used a disposable synthetic station. A zero exit confirms the historical findings, including failures. Add new safety assertions to the successor's own sources.

This targeted review did not rerun the complete pinned dual-KiCad/ngspice 39 workflow, rebuild the ESP32 target, run the full traveler on a station or measure hardware. The review used disposable copies. The handoff adds review material only. No supplier communications, reservations, purchases or releases were made.
