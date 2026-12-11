# E4.11 main 5 V regulator

**E4.28 remains on hold.** The 16 V bootstrap test now clears 7 V and the revised supply starts once in all eight paired tests. High-input switch current and unfinished routing still block fabrication. [Revised CAD, voltage and current tests, and open work](floating-driver/refit/README.md)

**Hold both orders.** The fitted E4.27 schematic reopens with zero ERC findings. All 44 auxiliary power-stage cases passed. At 16 V, one gate-drive case dipped to 6.874 V bootstrap and a clock-loss trial produced a 26 ns pulse. Cold startup and final PCB qualification are still open. [Schematic and measured results](floating-driver/README.md)

**Latest engineering PCB.** All five E4.26 open connections are fixed. The reopened archived board has zero DRC, ERC and schematic parity findings. Gate qualification still holds both orders. [Editable PCB and tested fault controls](routing-closure/README.md) · [Order review](HUMAN-REVIEW-BEFORE-ORDERING.md)

**Hold both 25-board orders.** E4.11 addresses the missed 6 ms startup target and the repeated brownout restart. It replaces the earlier enable-bias capacitors with a TPS389001-Q1 reset supervisor. A second comparator cuts enable independently on a fast input drop. The board in this directory is an engineering layout. [Open checks and proposed fixes](HUMAN-REVIEW-BEFORE-ORDERING.md) · [Power schematic](evidence/power-schematic.pdf) · [Previous trial and failures](../fast-cutoff/README.md)

| Check | Measured in simulation or CAD |
| --- | --- |
| Slow input brownout | All eight weak-source, loaded ramps gave one shutdown and one restart. The lowest enabled sample before shutdown was 4.958 V. [Eight traces summarized](evidence/brownout.csv) |
| Repeated auxiliary interruptions | All 36 cases passed. At 8 V and 16 V the controller enable released after both qualification intervals. At 6 V it stayed off. The test includes 2 and 100 µs interruptions to 0.2, 1.0 and 1.45 V. [Every case and release time](evidence/bias-cycles.csv) |
| Sudden input drop | Each of 24 combinations crossed the disable threshold once when dropping from 16 V to 0, 6 or 6.5 V. These records measure the EN pin. [Cutoff delays](evidence/enable-sag.csv) |
| Final voltage sweep | All 4,512 operating and 256 timing rows passed the averaged voltage, shunt-current, enable and current-limit checks. All 16 hard-connected-bank negative controls failed as intended. The lowest rail was 4.900801 V on timing row 14. At four times the resolution it was 4.900885 V. The highest positive-case peak was 5.097972 V. [Every issued row](evidence/issued.csv.gz) · [Fine-step results](evidence/issued-refined.csv) · [Limiting traces](evidence/issued-fine) |
| Startup and recovery | All 132 local profiles met the voltage and enable requirements, including the 22 startup cases that failed on E4.10. All 32 protected-input cases gave two starts. The reservoir and hiccup fixtures cover downstream bank charging and protection separately. [Local results](evidence/local.csv) · [Protected-input tests](evidence/main.csv) · [Reservoir](evidence/reservoir.csv) · [Protection](evidence/hiccup.csv) |
| Closed-loop switching after a powered start | At 8 and 16 V, the feedback-connected TI fixture measured 847.52 and 847.49 kHz. The two 24 µs windows after 326 µs of recovery stayed between 4.94958 and 4.96091 V. The unmodified bootstrap model is optimistic at low line. FB ripple was 0.059 and 0.130 mV peak-to-peak. [Results](evidence/closed-clock.csv) · [Gate samples](evidence/closed-loop) |
| Discharged start | With a directly connected, discharged bank, the earlier supervisor-delay fixture completed at 3.724 V after 6 ms. The revised-delay run stopped at 1.817 ms. This overload case is distinct from the fitted bank sequencer. Two feedback-connected issued cold-start runs also stopped early. [Full decks and termination records](evidence/cold-start) |
| Abrupt input cutoff | With package gate resistance and capacitance included, all 48 TI phase/dropout/timestep combinations completed at 25 µs. At most one new pulse began after the input step. The last falling edge was within 1.127 µs. [All cases](evidence/device-capacitances/sag.csv) · [Nexperia device characteristics](https://assets.nexperia.com/documents/data-sheet/BUK9M60-100L.pdf#page=5) |
| Feedback and stability | 16,384 DC combinations gave 4.95775–5.04659 V and at least 0.553 mA shunt current. All 4,259,840 small-signal profiles cleared the selected margins. The limiting cases repeated at 48.653° phase margin and 11.200 dB gain margin. All 133,120 grouped output-stage rows matched E4.8 byte for byte. [DC extrema](evidence/dc-extrema.csv) · [AC results](evidence/loop-summary.json) · [Fine check](evidence/loop-refined.json) · [Full stage matrix](../branch-damping/evidence/loop) |
| Native design | KiCad 9 verified all 95 power references, the 368 electrical references elsewhere, the new DSE0006A pad geometry and schematic ERC. [Connectivity checks](evidence/native-check.json) · [Footprint load results](evidence/lands.csv) · [ERC](evidence/erc.rpt) |

U130 uses a 51.1 kΩ / 10 kΩ sense divider with 133 kΩ hysteresis feedback. U131 compares the same sense node to a separate threshold derived from the 2.5 V reference through 13.3 kΩ / 10 kΩ. The CT pin on U130 is open. R137 is 88.7 kΩ. The netlist specifies every fitted part and pin. [Engineering parts](evidence/power-parts.csv) · [Power contract](power-contract.json) · [TI package land](https://www.ti.com/lit/ml/mpds287a/mpds287a.pdf)

The current delay fixture uses TI's typical 18 µs falling and 25 µs rising sense delays at 3.3 V and 325 µs power-on time. It also exercises 8–40 µs assertion, 15–50 µs release, 100–650 µs power-on and 100–700 ns comparator-delay assumptions. The bounds are sensitivities. The initial-delay files retain the earlier approximation for independent comparison. [Supervisor fixture](replay/supervisor.py) · [TI supervisor timing, Table 7.6](https://www.ti.com/lit/ds/symlink/tps3890-q1.pdf#page=5) · [Comparator characteristics](https://www.ti.com/lit/ds/symlink/tlv9020-q1.pdf#page=17)

## Replay

Extract the issued E3 archive into a new directory. Overlay the schematic ZIP there. For the layout check, overlay the engineering layout ZIP into the same directory. It includes project settings, copper rules and the candidate board. The plots, order files and supplier package from E3 describe the earlier design. [Baseline source](../../ASC-R2D-U121/editable-PWR-E3.zip) · [Schematic overlay](schematic-delta.zip) · [Engineering layout](engineering-layout.zip)

Run from this directory with KiCad 9.0.9, Python 3, ngspice 39 and the original issued main and timing CSVs.

```sh
kicad-cli sch export netlist --format kicadxml -o candidate.xml work/cad/GR86_Rev1.kicad_sch
kicad-cli sch erc --exit-code-violations -o erc.rpt work/cad/GR86_Rev1.kicad_sch
kicad-cli pcb drc --schematic-parity --exit-code-violations -o drc.rpt work/cad/GR86_Rev1.kicad_pcb
python3 replay/contract.py e3.xml candidate.xml power-contract.json work/cad work/check
python3 replay/bias_cycle.py candidate.xml power-contract.json work/bias
python3 replay/supervisor_edges.py candidate.xml power-contract.json work/sag
python3 replay/enable_window.py candidate.xml power-contract.json work/brownout
python3 replay/matrix.py candidate.xml power-contract.json work/local
python3 replay/issued.py candidate.xml power-contract.json ../../ASC-R2D-power-eco work/issued
python3 replay/issued_refine.py work/issued work/fine
sha256sum -c SHA256SUMS
```

## Compact layout and switching follow-up

The compact board starts with 170 open connections after moving the power stage. Two routing passes and removal of dangling copper reduced that count to 72. Additional power routing, eight ground stitches and stub removal brought the count to 54. The engineering ZIP contains the updated native board and rules. [PCB results and current hash](evidence/layout/README.md)

All 256 seeded timing rows completed with trapezoidal integration. Twenty-five of those produced a negative bootstrap voltage during the measurement window. An independent Gear run completed 252 rows at the initial resolution and the other four at a finer timestep. Across the original 252, the highest measured frequency at the half-drive threshold was 904.09 kHz. A 4.53 MHz indication in trapezoidal row 175 fell to 831.01 kHz with Gear and 831.36 kHz at the finer Gear timestep. The bootstrap also returned to positive values. This comparison covers forced compensation and a short precharged window. The full closed-loop cold-start timing requirement remains open. [Trapezoidal matrix](evidence/device-capacitances/clock-trapezoidal.csv.gz) · [Gear matrix](evidence/device-capacitances/clock-gear.csv.gz) · [Four recovered rows](evidence/device-capacitances/clock-gear-recovered.csv.gz) · [Timestep comparison](evidence/device-capacitances/clock-gear-convergence.csv.gz) · [Independent cutoff check](evidence/device-capacitances/sag-gear.csv.gz)

The switch-node feedback trial passed nominal ripple and failed the weak-source or loop-stability tests. E4.12 uses SYNCOUT and passed all six powered weak-source cases and the full small-signal matrix. [New schematic and evidence](syncout-candidate/README.md) [Circuit trials, waveforms and limits](evidence/ripple-injection/README.md)

Nexperia marks the fitted BUK9M60-100L end of life. A same-package BUK9M120-100E sensitivity at its published hot 0.340 Ω limit lowered timing row 14 to 4.89960 V. The original 0.160 Ω corner measured 4.90080 V in the same replay. The alternative is not qualified. BUK9M34-100E requires a separate gate-charge and loss check; two devices at 24.7 nC and 847.5 kHz imply 41.87 mA of mean gate charge current, above the 20 mA load condition in the TI regulator characteristics. That 20 mA condition is not a current-limit specification. [Paired voltage tests](evidence/alternate-fet-loss.csv) · [Fitted part lifecycle](https://www.nexperia.com/product/BUK9M60-100L) · [120 mΩ device](https://assets.nexperia.com/documents/data-sheet/BUK9M120-100E.pdf) · [34 mΩ device](https://assets.nexperia.com/documents/data-sheet/BUK9M34-100E.pdf) · [Controller](https://www.ti.com/lit/ds/symlink/lm5146-q1.pdf)
