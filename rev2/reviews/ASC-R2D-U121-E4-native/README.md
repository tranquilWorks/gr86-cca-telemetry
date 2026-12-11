# Rev 2 main 5 V regulator engineering review

**BASE-2 is ready for independent review and an instrumented first article.** The display-free H2 logger passed all 13,632 operating cases and all 2,048 brownout cases. The smallest modeled 5 V margin was 1.93 mV. Production still requires physical measurements and supplier acceptance. [Current review, CAD, factory package and evidence](base-logger/base-2/README.md)

**Historical BASE-1.** It omits the wired display, keeps Hachi/GJP and standalone logging, and passes native ERC, DRC and schematic parity. Its 5 V brownout is reproducible. [Base KiCad project, firmware and unit cost](base-logger/README.md) · [Tested input-filter proposal](base-logger/power.md)

**Hold E4.30.** Cold startup reached 71.18 V on the 60 V auxiliary switch. Both a snubber and a diode-clamp redesign failed at another operating point. The issued PCB has 26 open connections. At 25 units the best priced E4.30 subtotal is $189.76 per logger before the bare PCB and enclosure. The cheaper E3 circuit still fails at specific brownout phases. [Electrical tests and candidate fixes](product-cost/voltage-trials.md) · [Full-feature and optional-display pilot costs](product-cost/README.md)

**E4.28 remains on hold.** The 16 V bootstrap test now clears 7 V and the revised supply starts once in all eight paired tests. High-input switch current and unfinished routing still block fabrication. [Revised CAD, voltage and current tests, and open work](reset-monitor/floating-driver/refit/README.md)

**Hold both orders.** The fitted E4.27 schematic reopens with zero ERC findings. All 44 auxiliary power-stage cases passed. At 16 V, one gate-drive case dipped to 6.874 V bootstrap and a clock-loss trial produced a 26 ns pulse. Cold startup and final PCB qualification are still open. [Schematic and measured results](reset-monitor/floating-driver/README.md)

**Latest engineering PCB.** All five E4.26 routing opens are fixed and the reopened archive passes native checks. Gate voltage and startup still hold both production lots. [Editable PCB and tests](reset-monitor/routing-closure/README.md)

**E4.24 engineering trial.** A 100 pF C130 held at least 0.499 mA across all 4,768 operating cases. TP122 passed and all 16 fault controls failed as expected. Both production lots remain on hold. [Revised native board and paired tests](reset-monitor/reference-capacitor/README.md)

**E4.22 receiver correction.** E4.22 fixes the hot receiver undervoltage and all three PCB opens. Gate heating and bootstrap timing still block both 25-board lots. [Current CAD and test results](reset-monitor/voltage-trim/README.md) · [Checks before ordering](reset-monitor/HUMAN-REVIEW-BEFORE-ORDERING.md)

## Earlier revisions

**Later schematic and signed-current tests.** [E4.2, current sensing and remaining faults](current-sense/README.md)

**Hold both 25-board lots.** The replacement 5 V schematic passes KiCad ERC. Its restart limiter fixes the overshoot in the averaged test. The regulator can still enter current-limit protection long enough to miss the recovery window. The board on the branch still carries the failed PWR-E3 circuit. [Editable E4 schematic delta](schematic-delta.zip) · [Power schematic PDF](evidence/power-schematic.pdf) · [Issued assignment](../ASC-R2D-U121-timing.md)

## What changed

U121 is an LM5146-Q1 with two 100 V BUK9M60-100L switches, a 22 µH SRP1265A winding, 33 mΩ source shunt and 510 Ω ILIM resistor. A separate depletion-FET preregulator and 3.3 V LDO supply the oscillator and divider. A 13.56 MHz source divided by 16 drives SYNCIN. The 10 pF capacitor on EN replaces the earlier 100 pF trial. U122 remains in the feedback path. A parallel 4.22 kΩ / 806 Ω divider senses the rail below the shunt knee. R137 charges the 220 nF C0G soft-start capacitor from the clock rail. U125 monitors COMP and sinks soft-start current through R140 when the demand exceeds approximately 0.717 V. This limits the stored error when charging the reservoir. The final compensation uses 1.8 kΩ, 220 nF, 100 pF, 10 nF and 470 Ω. The native sheet lists the connections, part numbers and new package lands. [Power sheet](evidence/power-schematic.pdf) · [Engineering parts list](evidence/power-parts.csv) · [Controller data](https://www.ti.com/lit/ds/symlink/lm5146-q1.pdf) · [Limiter pinout](https://www.ti.com/lit/ds/symlink/tlv9020-q1.pdf)

| Test | Result |
| --- | --- |
| Native hierarchy | 0 ERC errors and warnings. Verified 56 power-sheet references and 368 references elsewhere against the E3 export. Rejected mutations to the timing resistor, winding and limiter output. The issued E3 PCB independently passed layout and netlist parity. E4 copper is outstanding. [Checks](evidence/native-check.json) · [ERC](evidence/erc.rpt) · [E3 DRC](evidence/e3-drc.rpt) |
| Restart overshoot | At 8 V with a 0.99 A load and the reservoir connected, disconnecting U125 gave 5.7601 V. Connecting it gave 5.0546 V in the same averaged test with protection timeouts disabled. [Paired controls](evidence/controls.csv) |
| Voltage and current-limit screen | All 132 averaged cases met the voltage and enable checks when allowed to recover continuously. The lowest regulated sample was 4.9028 V, with just 2.8 mV of margin. Maximum rail voltage was 5.0828 V. **46 of 132** sustained modeled current limiting for at least 128 clock-equivalents. The largest average winding current was 2.3873 A. Individual peak current and switching ripple require a switching model. [Every case](evidence/averaged.csv) · [Four-times finer replay](evidence/fine.csv) · [Limiting waveforms](evidence/transient-waves.zip) |
| Restart protection | TI specifies a timeout after 128 continuous current-limited clocks and an 8192-clock pause. In the conservative replay at 8 V and 0.99 A, the hard-connected reservoir triggered twice, at 25.34 and 35.50 ms. TP122 reached only 0.041–0.183 V in the 38–42 ms window. The isolated-bank control recovered to 4.9569 V. Trials with 33 µH and 620 Ω or 649 Ω also tripped. The trigger uses time spent limiting in an averaged model. Individual silicon valley decisions may differ. [Trip times and alternative trials](evidence/hiccup.csv) · [TI protection behavior, §8.3.13](https://www.ti.com/lit/ds/symlink/lm5146-q1.pdf#page=25) |
| Downstream load switch | Added the fitted U152 enable divider and C159 slew envelope, including reverse blocking and restarting the ramp. All 24 cases stayed inside the rail limits during the regulation windows with timeouts disabled. The 12 cold-profile cases cleared the duration screen. All 12 hot-profile cases still exceeded 128 clock-equivalents. The isolated bank finishes as low as 4.369 V at 130 ms in the slow CT case. The 3.3 V converter, PG and MCU reset must also be verified. [130 ms results](evidence/reservoir.csv) · [TPS22953-Q1 data](https://www.ti.com/lit/ds/symlink/tps22953-q1.pdf) |
| Loop stability | All 16,384 small-signal CCM cases exceeded the selected 45° phase and 6 dB gain margins. Worst phase margin was 46.22°, worst gain margin 9.95 dB. The 1.5 kΩ predecessor gave 42.77° minimum phase margin with the same 220 nF network in the preceding ideal-output calculation. EA gain, bandwidth and PWM gain use typical values. [Corner extrema](evidence/loop-summary.json) · [All cases](evidence/loop-grid.csv.gz) · [Limiting phase curve](evidence/phase-bode.csv) |
| Falling input | For a 16→6 V step at eight clock alignments, the largest count of new high-side pulses fell from two to one. The latest falling edge moved from 1.450 µs to 0.585 µs in the dropout sensitivity. Both EN options were repeated at 0.5 ns output spacing. [48 cases](evidence/edges.csv) · [Gate traces](evidence/shutdown-waves.zip) |

The phase fixture holds COMP fixed and precharges the output. Its pulse crossings use a 2.4 V gate threshold. The feedback parts in that fixture belong to the earlier trial. Their values do not represent the final closed loop. TI’s behavioral VCC source outputs 7.5 V at 6 V input. The second run limits it to input minus 0.72 V. The bootstrap capacitor retains charge during this short sag. TI specifies its minimum pulse widths with 7 V across BST–SW. A 48-case shutdown screen cannot establish low-bias, cold/hot or lost-clock switching limits. Four attempts to run an unforced cold start with the full vendor macro in ngspice did not produce a completed startup trace. [Gate fixture](replay/edge-template.cir) · [TI transient model](https://www.ti.com/lit/zip/SNVMBL1)

## Work before either order

1. Resolve the limiting interval with a cycle-level controller that reproduces valley detection, adaptive duty limiting and the hardware retry counter. Compare its actual limit events with the continuously limited interval above. Apply the fitted U152 sequencing and measured load ordering. If the limiter still trips, sense winding current to slow SS before U121 enters protection, then repeat startup, load steps, brownout and recovery. A larger winding and an ILIM resistor swap alone failed the recorded cold case. [Failing cases](evidence/hiccup.csv)
2. Complete the 9.5 V loaded-MAIN protection-chain startup, the issued 4,512 operating rows, 256 timing rows and startup, ripple, fault, PG/reset and clock-loss cases. The 8 V and 9.5 V tests here feed the local input through R110. The original LM5013 Type-3 ripple-injection criterion requires explicit disposition for this voltage-mode replacement. Verify low-drive MOSFET loss, pulse extrema, RT free-run, clock startup and the 100 V bias stage. The clocked tests assume the 3.3 V oscillator supply is up. [Acceptance](../ASC-R2D-U121-timing.md) · [Prior timing assumptions](../ASC-R2D-U121-E4-study/clock-review.md)
3. Route the verified stage, including the hot loop, Kelvin sense pair and thermal pads. Confirm the oscillator, packages, factory population and two-lot inventory. RGY0020B/E needs a 1.7 × 2.7 mm exposed land, twenty 0.6 × 0.25 mm perimeter pads and four 0.75 × 1.21 mm stencil windows. The generic RGY0020A land was replaced. Rerun parity/DRC, thermal, rail and ripple checks on that layout. Regenerate the production BOM, placements, Gerbers, drills, drawings and hashes only for the passing board. [TI package drawings](https://www.ti.com/lit/ds/symlink/lm5146-q1.pdf#page=59)
4. Capture serial-linked VIN, SW, FB, EN/PG, TP122 and inductor current at low/high line and cold/hot load transitions on the first article. The simulator cannot supply those records. [First-article checks](../ASC-R2D-power-eco/first-article.csv)

## Reproduce

Use KiCad 9.0.9, Python 3.11 or later, awk and ngspice 39. The native input is the issued E3 ZIP with SHA-256 `8171134e789b60201504aa425f52d863e155e387bec25171376227bcb5ff3a2c`. Extract the E4 delta over a **separate copy** of that source. Open its top-level schematic. The delta contains only native schematic, library and table files. The PCB from the parent ZIP is E3. [E3 source archive](../ASC-R2D-U121/editable-PWR-E3.zip)

From this review directory in a clean checkout:

```sh
mkdir -p work/e3 work/e4
python3 -m zipfile -e ../ASC-R2D-U121/editable-PWR-E3.zip work/e3
python3 -m zipfile -e ../ASC-R2D-U121/editable-PWR-E3.zip work/e4
python3 -m zipfile -e schematic-delta.zip work/e4
kicad-cli sch export netlist --format kicadxml -o work/e3.xml work/e3/cad/GR86_Rev1.kicad_sch
kicad-cli sch export netlist --format kicadxml -o work/e4.xml work/e4/cad/GR86_Rev1.kicad_sch
kicad-cli sch erc --exit-code-violations -o work/erc.rpt work/e4/cad/GR86_Rev1.kicad_sch
python3 replay/contract.py work/e3.xml work/e4.xml power-contract.json work/e4/cad work/check
python3 replay/stability.py work/e4.xml power-contract.json work/loop
python3 replay/matrix.py work/e4.xml power-contract.json work/matrix
python3 replay/controls.py work/e4.xml power-contract.json work/controls
python3 replay/hiccup.py work/e4.xml power-contract.json work/hiccup
python3 replay/reservoir.py work/e4.xml power-contract.json work/reservoir
python3 replay/edge.py /path/to/LM5146-Q1_TRANS.lib work/edges
sha256sum -c SHA256SUMS
```

The packaged XML replaces the build directory with `cad` and retains the full connectivity. The selectable 33 µH windings in the current-limit experiment are unfitted alternatives. The thermal labels on the transient runs denote correlated parameter assumptions. Small-signal corners are independently crossed. Margin calculations use a locally stiff rail and an averaged CCM plant. The pulse experiment takes TI model version 1.20 with SHA-256 `45a489679bc53513f5b6066ca6ea99a08bcaa2127892e5fee68e5cbd478d0287`. The replay derives its VCC variant locally and preserves the original. KiCad footprint templates are from the KiCad Libraries project. The reviewed RGY land is derived from the KiCad template and TI drawings. [KiCad library license](https://www.kicad.org/libraries/license/) · [TI controller data and model](https://www.ti.com/product/LM5146-Q1)
