# Replaying the low-side gate pulse

On the 16 V, 0.15 A simulation, the controller's lower driver commanded a second brief turn-on as the upper gate rose. Replaying the captured gate commands with the charge-calibrated MOSFET pair reproduced the original 57.60 A shared-current peak at 57.77 A. The modeled energy through both channels was 6.627 µJ versus 6.601 µJ in the powered fixture. These figures cover one transition. [Selected gate and current samples](waveforms.csv.gz) · [Powered fixture and cycle integrals](../../cold-regression/fitted-checks/powered/commutation/README.md)

| Lower gate treatment | Peak through both channels | Energy on that transition |
| --- | ---: | ---: |
| Direct | 57.77 A | 6.627 µJ |
| 10 Ω, diode bypass on turn-off | 35.39 A | 3.959 µJ |
| 100 Ω, diode bypass on turn-off | 13.67 A | 1.629 µJ |
| Active driver with delayed turn-on, six cases | ≤0.042 A | ≤0.224 nJ |

The active trial uses a 1 kΩ input path, 68–130 pF to the lower source, a diode to discharge it, a separate output-to-LO discharge diode and an independently powered output stage. The six cases combine 6.5 or 7.5 V supply with three delay and resistance profiles. Their initial lower gate is fully on. A 2.2 V rising and 1.2 V falling threshold represents typical behavior. TI specifies propagation with a 5 V command and 1.8 nF load, up to 23 ns at 12 V and 26 ns at 4.5 V for the noninverting input. The modeled diode, driver thresholds, bias loading and package interconnect require qualification. A filtered isolated edge cannot establish whole-cycle heat or low-line operation. The editable board retains its measured direct-drive layout. [Six active cases](driver.csv) · [Ten resistor cases](resistors.csv) · [UCC27517A-Q1 electrical and switching conditions](https://www.ti.com/lit/ds/symlink/ucc27517a-q1.pdf#page=5)

Unzip the circuits and run `python3 restore.py`. This reconstructs each exact input and checks its SHA-256 against the table. Run `ngspice -b edge.cir` inside the desired case directory. [All input stimuli, compact circuits and solver logs](circuits.zip) · [Capture replay](../../replay/gate_edge_filter.py) · [Active-edge replay](../../replay/edge_qualifier.py)
