# Gate drive at low and high input voltage

**The active circuit with the two specified diodes fails the high-line test.** At 16 V the six-cycle test reached 62.64 A. An isolated edge reached 79.54 A. The earlier six cases used an idealized 12 pF diode. The discharge branch can source a short current pulse back into LO, and a slower input discharge can leave the output high. Large current in the resulting circuit rules out fitting that active option on the current evidence. [36 bypass and threshold trials](diode.csv) · [48 trials with identified parts and solver status](rated.csv)

The input candidate was Nexperia BAT54H-Q with 33 Ω in series. The output candidate was PMEG4010CEJ-Q. For the latter, the published 1 V capacitance is 69 pF typical and 77 pF maximum. The fitted 25 °C diode models include a curve from the tabulated forward voltages and an assumed voltage-dependent junction capacitance. They do not cover measured reverse recovery, package inductance or the full thermal range. [Fit points and residuals](diode-models.json) · [BAT54H-Q electrical data](https://assets.nexperia.com/documents/data-sheet/BAT54H-Q.pdf#page=3) · [PMEG4010CEJ-Q electrical data](https://assets.nexperia.com/documents/data-sheet/PMEG4010CEJ-Q.pdf#page=4)

A simpler lower-gate network uses 33 Ω for charging, 2.2 nF from the gate pad to the lower source, and PMEG4010CEJ-Q for fast discharge. Across six captured cycles at 16 V, the direct replay gave 3.169 W channel loss versus 3.145 W in the original circuit. The passive network gave 0.0369 W with a 1.53 A peak shared current. At 8 V its 0.1215 W compares with 0.1241 W in the direct replay and 0.1227 W in the original circuit. These six cycles use recorded gate commands and winding current. They measure the response to those commands. **The converter must also regulate with this changed gate load.** The separate feedback-connected trials use R171 from E4.22. [50 passive component combinations](passive.csv) · [Six-cycle integrals, including early stops](six-cycles.csv) · [Six-cycle circuits, references and commands](six-cycle-circuits.zip)

Unpack the edge circuit archive and run `python3 restore.py` to reconstruct and check all 134 decks. [Edge circuits and diagnostics](rated-edge-circuits.zip)

## Earlier single-edge trials with simplified diodes

On the 16 V, 0.15 A simulation, the controller's lower driver commanded a second brief turn-on as the upper gate rose. Replaying the captured gate commands with the charge-calibrated MOSFET pair reproduced the original 57.60 A shared-current peak at 57.77 A. The modeled energy through both channels was 6.627 µJ versus 6.601 µJ in the powered fixture. These figures cover one transition. [Selected gate and current samples](waveforms.csv.gz) · [Powered fixture and cycle integrals](../../cold-regression/fitted-checks/powered/commutation/README.md)

| Lower gate treatment | Peak through both channels | Energy on that transition |
| --- | ---: | ---: |
| Direct | 57.77 A | 6.627 µJ |
| 10 Ω, diode bypass on turn-off | 35.39 A | 3.959 µJ |
| 100 Ω, diode bypass on turn-off | 13.67 A | 1.629 µJ |
| Active driver with delayed turn-on, six cases | ≤0.042 A | ≤0.224 nJ |

The active trial uses a 1 kΩ input path, 68–130 pF to the lower source, a diode to discharge it, a separate output-to-LO discharge diode and an independently powered output stage. The six cases combine 6.5 or 7.5 V supply with three delay and resistance profiles. Their initial lower gate is fully on. A 2.2 V rising and 1.2 V falling threshold represents typical behavior. TI specifies propagation with a 5 V command and 1.8 nF load, up to 23 ns at 12 V and 26 ns at 4.5 V for the noninverting input. The modeled diode, driver thresholds, bias loading and package interconnect require qualification. A filtered isolated edge cannot establish whole-cycle heat or low-line operation. The editable board retains its measured direct-drive layout. [Six active cases](driver.csv) · [Ten resistor cases](resistors.csv) · [UCC27517A-Q1 electrical and switching conditions](https://www.ti.com/lit/ds/symlink/ucc27517a-q1.pdf#page=5)

Unzip the circuits and run `python3 restore.py`. This reconstructs each exact input and checks its SHA-256 against the table. Run `ngspice -b edge.cir` inside the desired case directory. [All input stimuli, compact circuits and solver logs](circuits.zip) · [Capture replay](../../replay/gate_edge_filter.py) · [Active-edge replay](../../replay/edge_qualifier.py)
