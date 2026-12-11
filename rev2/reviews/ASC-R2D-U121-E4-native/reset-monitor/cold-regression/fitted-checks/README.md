# E4.19 fitted checks

R137 is unpopulated and C137 is 47 nF. The native XML, fitted BOM and KiCad drawing carry that population. All 4,784 measured fixture decks match the ordinary netlist-driven generator. The largest difference in the printed C137 value was 6.6e-24 F. [Native fixture identity](native-fixtures.json) · [Fitted parts](../E4.19-fitted-power-parts.csv) · [Schematic](schematic.pdf)

| Test | Result |
| --- | --- |
| Issued operating and timing rows | All 4,768 positive cases passed. The 16 hard-connected controls failed as expected. Two integrators reproduced the voltage failure in main control 1869 after its initial solver stopped. [Every row](issued.csv.gz) · [Verdicts and deck hashes](verdicts.csv.gz) · [Control replays](negative-control-retries.csv) |
| Worst voltage | The coarse regulated minimum was 4.905380 V in timing row 14. The maximum was 5.094028 V in main row 1636. The 15 fine repeats gave 4.905420–5.093817 V. [Extrema](issued-summary.json) · [Fine repeats](limiting-rows.csv) · [Waveforms](limiting-waveforms.zip) · [Limiting decks](limiting-decks.zip) |
| Startup, brownout and recovery | All 132 local cases passed their voltage, enable and current-limit duration screens. All 32 MAIN cases recovered to the specified voltage with two expected starts. All 16 protection replays recovered with one commanded shutdown and no hiccup trips. [Local cases](startup-restart.csv) · [Fine repeats](startup-restart-fine.csv) · [MAIN cases](main.csv) · [Protection](hiccup.csv) |
| Small-signal loop | Across 204,472,320 modeled cases, the lowest phase margin was 45.64° and the lowest gain margin was 8.97 dB. The model uses three PWM-gain scales and the fitted power-stage resistance envelope. [0.87×](loop-.87.json) · [1×](loop-1.json) · [1.13×](loop-1.13.json) |
| Editable PCB | 16 open connections. Zero other DRC findings, zero schematic parity findings and zero ERC messages. All 302 grounded pads share one four-layer copper network. [Project](../E4.19-editable-trial.zip) · [DRC](../E4.19-drc.json.gz) · [Ground connectivity](ground.json) |

## Replay

Use KiCad 9 to reopen the editable project. Export the XML, unpack the issued main and timing CSVs in `$ISSUED`, and run the scripts from the [replay directory](../../replay). The transient tests used ngspice with its XSPICE modules. The four-times finer repeats include adverse controls from the resolved cases.

```sh
python3 softstart_issued.py candidate.xml E4.19-contract.json "$ISSUED" issued
python3 resolve_issued.py issued retries
python3 case_verdicts.py issued/issued.csv verdicts --retries retries/resolved.csv
python3 issued_refine.py issued fine --resolved-controls retries/resolved.csv
python3 fitted_issued_identity.py candidate.xml E4.19-contract.json "$ISSUED" issued binding.json
```

The averaged model tracks startup and regulation. Actual pulse width, off-time and bootstrap voltage come from the switching fixtures. [Discharged switching tests](../README.md) · [Ordering review](../../HUMAN-REVIEW-BEFORE-ORDERING.md)

## Board and sourcing

C127 and C131 now have routed power connections. The same-board open-branch controls reproduce the voltage failure. The switch path from Q121 pin 3 to L121 measures 2.95 mΩ at the hot corner. [Output voltage with both branches](power-distribution.md) · [Switch copper](switch-copper.csv) · [30 precharged switching cases](powered/README.md) · [Discharged starts](../discharged/README.md)

The fitted power sheet contains 94 placements and 58 manufacturer part numbers. The sourcing register has 46 exact catalog codes, nine further distributor matches and three documentation-only entries. Confirm quantities and loading allowance for each lot, including the two precision resistors with a 5,000-piece manufacturer packaging minimum. [Sourcing register](procurement.csv) · [Stackpole ordering table](https://www.seielect.com/catalog/sei-rncf.pdf#page=9)

## All issued rows

With nominal and hot positive-rail copper, all 19,072 operating cases passed and all 64 fault controls failed as expected. [Four full matrices and measured extrema](distributed-matrix/README.md) · [Simultaneous loads and actual returns](return-copper/README.md)
