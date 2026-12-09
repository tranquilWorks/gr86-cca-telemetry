# R2D PWR-E1 engineering review

**Hold both orders of 25.** The routed candidate clears the main 5 V heavy-load failure and both sensor load-step limits in simulation. The original order packet describes the earlier board. The editable project below contains the revised schematic, PCB and local component libraries. The rear silkscreen marks it **GR86 R2D PWR-E1**. [Download the KiCad project](editable-power-eco.zip) · [Three changed schematic sheets](power-schematic.pdf) · [All 459 issued finding dispositions](discrepancies.csv)

| Check | Issued R2D | Routed PWR-E1 |
| --- | --- | --- |
| Main 5 V rail at TP122 | 4.8514–5.1124 V at the 0.15 → 0.99 → 0.15 A step | 4.9171–5.0921 V across 4,512 operating cases covering both the heavy step and the 0.60 → 0.85 → 0.60 A step. All 16 direct connections of a discharged bank failed as expected. [Per-case results](main.csv) |
| Main startup and feedback | The first shunt trial peaked at 5.6786 V during fast startup with a delayed reference. | Reducing C130 from 100 nF to 10 nF kept the modeled cold peak at 5.0639 V. Maximum modeled inductor current was 3.310 A against the controller's 3.7 A minimum current-limit threshold. Minimum feedback ripple was 13.089 mV across 96 cases against the 12 mV criterion. [Rejected iteration](rejected-startup.json) · [Ripple results](ripple.csv) · [TI LM5013-Q1](https://www.ti.com/lit/ds/symlink/lm5013-q1.pdf) |
| Four-port sensor supply | 28 of 48 assumed control-loop cases passed, spanning 4.8243–5.1732 V. | All 768 routed load-step cases passed at the worst connector, 4.9077–5.0916 V for a 0 ↔ 75 mA step with a 1 µs edge. Minimum estimated phase margin was 31.98°. [Per-case results](sensor.csv) |
| Sensor turn-on and pressure reporting | Loads can draw current while the reservoir is charging. | The 192 slow-ramp cases reached at most 78.152 mA and took up to 3.016 s to settle at the final connector voltage. The compiled pressure routine produced its first valid reading by 2.880 s after the modeled ramp began. It rejected every imposed invalid sample and recovered in all 768 fault/recovery checks. [Ramp and validity results](ramp.csv) |
| Pressure and harness | The original 95 mV cable allowance could consume more than 3 psi before sensor uncertainty. | With the routed copper, a 0.24 Ω hot mated loop bounds total modeled error at 2.966 psi. At 0.20 Ω it is 2.862 psi and at 0.15 Ω it is 2.734 psi. These figures assume 1.5 psi for sensor error, 0.3 psi for electronics and 0.2 psi for reference uncertainty. [252 pressure cases](harness.csv) |
| Native layout | The preceding voltage trial changed the schematic only. | KiCad 9.0.9 and 10.0.6 each report zero ERC errors or warnings, DRC errors or warnings, unconnected items, and schematic parity issues under the issued rules. The expanded advisory check lists the same 48 generic footprint filters in each domain. The part, land and pin inventory covers all 401 footprints, including 395 netlisted parts and 1,103 netlisted pins. [Native reports and design hashes](native-checks.json) · [Per-footprint data](as-routed-pins.csv) |

## Circuit changes

U122 is an LM4030A 2.5 V precision shunt in the upper leg of the LM5013 feedback divider. Its cathode on pin 4 connects to 5V_SOURCE. Its anode on pin 5 connects to R122. Pins 1–3 are unused as permitted by the datasheet. R122 is 2.49 kΩ and R123 is 2.34 kΩ. R129 provides a 22 kΩ feedback path before the shunt regulates. C130 is a 10 nF C0G capacitor across the shunt. C131 is a 220 µF polymer reservoir. The feedback reference error is multiplied by about 2.06 at the output versus 4.12 in the original divider. [TI LM4030, connection diagram and electrical characteristics](https://www.ti.com/lit/ds/symlink/lm4030.pdf)

The main model applies ±10 mV to the shunt. That covers initial tolerance, full-range box-method drift and a small allowance for loading. Minimum operating shunt current was 0.377 mA against the specified 0.120 mA. Fast-start cases use the 1.75 ms end of the LM5013 specification, with shunt turn-on delay swept through 200 µs. The trial uses the issued constant-on-time switching solver with a piecewise shunt and explicit capacitor states. The selected delay and parasitic values are sensitivities. Confirm TP122 and the shunt voltage simultaneously during cold start, hot restart, full load and unload. [Controller model changes](main-model.patch) · [Reproducible screen](main_screen.py)

The sensor trial uses a 20 mΩ R507, a 14.3 Ω R1404, a 220 nF C1409 across the upper feedback leg, a 220 µF C507 on OIL_5V and a 47 µF C501 on U501's timing pin. The PCB includes those lands and routes. The copper calculation uses 100 °C, minimum finished copper and 10% trace-width loss. Positive copper from C507 to C503 contributes 84.565 mΩ. C131 to C127 contributes 26.482 mΩ. The sensor sweep includes total reservoir branch resistance of 75–180 mΩ and inductance of 20–120 nH. The main sweep uses 40–120 mΩ and 15–100 nH. Copper geometry establishes the positive-path DC estimates. The AC bounds also budget the capacitor, vias and return path. [Copper extraction](copper.json) · [0.10 mm ground mesh](returns-010.json) · [0.15 mm ground mesh](returns-015.json)

Both new polymer cans are on the rear face. Each is nominally 6.3 mm in diameter and 5.9 mm tall. The project includes 7.0 × 7.0 × 6.7 mm clearance envelopes. The part is rated to 105 °C, with 20 mΩ ESR specified at 100 kHz. Check the standoff gap, fixture support, local temperature and rear-side reflow retention before production. C501's effective timing capacitance and U501's low-input current limit still need corroboration. The datasheet's 80 mA minimum short-circuit limit uses a 24 V input test condition. [Panasonic part dimensions and ESR](https://na.industrial.panasonic.com/products/capacitors/polymer-capacitors/lineup/os-con-aluminum-polymer/series/91121/model/91257) · [TI TPS2660, section 7.5](https://www.ti.com/lit/ds/symlink/tps2660.pdf)

## Remaining discrepancies

| Item | Evidence needed to close it |
| --- | --- |
| Main and sensor rails | Scope TP122, TP505 and J701–J704 against their own returns. Capture charging from zero and a precharged output, a sensor disconnect/reconnect and a short followed by recovery. Confirm inrush and first valid pressure time with the four actual loads. Measure switching ripple, startup delay and the reservoir return paths on the assembled layout. |
| Pressure | Measure the finished, mated hot loop with four-wire sensing. Run the installed MIPAN2XX150PSAAX up and down at each approved load and temperature. The proposed ±3 psi limit includes expanded measurement uncertainty. The FA29 reducer checks actual coverage, rail readings, raw capture presence and matching serial, loom and firmware. Eight synthetic reducer tests include a missing point, a duplicate, a missing capture and a voltage failure. [Reducer](fa29.py) · [Measurement worksheet](../../ASC-R2D/assembly/fa29-observations.csv) |
| Display and continued logging | The specified screen model, input rating and inrush waveform still need an attributable source. The issued thresholds give a 16.330 V minimum rearm and an 18.225 V maximum steady trip before overshoot. Record the actual screen, J705, core rails and SD/pressure continuity during display-only faults at 9.5, 13.5 and 16 V. [Display evidence](../../ASC-R2D/verification/qualification.md) |
| Manufacturing and independent review | Obtain JLC acceptance of the final stack, stencil, through-hole services, rear-side retention and exact MPN allocation. Recheck the new shunt, precision resistor values and both polymer lands in the placement preview. The two failed issued sensor model findings now have passing candidate simulations. The 35 first-article rows, 23 exact-part pin approvals, 395 per-footprint coverage approvals and four remaining formal criteria retain their individual dispositions. [Finding-by-finding ledger](discrepancies.csv) |
| Service and vehicle | Run the serial service procedure on a real board through flash, calibration readback, GNSS/PPS, SD recording and a disconnected fixture lead. Capture both travelers and confirm H2 vehicle behavior. The pressure host test exercises the existing firmware calculation with synthetic ADC input. [Service procedure](../../ASC-R2D/assembly/serial-itp.md) · [FA01–FA35](../../ASC-R2D/verification/first-article.csv) |

The manufacturing ZIP, release BOM and CPL in ASC-R2D still belong to the original order review. Final release files depend on the outstanding qualification and supplier decisions. [Issued order review](../../ASC-R2D/HUMAN-REVIEW-BEFORE-ORDERING.md)

## Replay

Extract the editable ZIP to a fresh directory. Let `cad` below point to its extracted `cad` directory and `study` to this review directory. Run the commands from the repository root. The analysis uses Python 3, a C++17 compiler, KiCad 9 and 10, ngspice with PSpice/XSPICE support, and the repository's Python CAM environment for the ground meshes.

```sh
kicad-cli sch export netlist --format kicadxml -o trial.xml "$cad/GR86_Rev1.kicad_sch"
kicad-cli sch erc --exit-code-violations "$cad/GR86_Rev1.kicad_sch"
kicad-cli pcb drc --schematic-parity --exit-code-violations "$cad/GR86_Rev1.kicad_pcb"
python3 "$study/main_screen.py" trial.xml main.csv
python3 "$study/ripple.py" ripple.csv
python3 "$study/sensor_screen.py" trial.xml sensor.csv
python3 "$study/startup_envelope.py" trial.xml ramp.csv
python3 "$study/harness.py"
python3 "$study/test_fa29.py"
```

Use the KiCad Python environment for `copper.py BOARD OUTPUT` and `inspect_board.py BOARD XML OUTPUT_DIRECTORY`. Export four Protel-extension copper Gerbers plus separate PTH and NPTH Excellons in millimetres from that same board. Run `returns.py CAD FILMS OUTPUT --pitch .10` and repeat at .15 in the CAM environment. The voltage screens read the archived copper and return results from this directory.
