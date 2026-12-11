# Voltage at TP122 and the load pads

The editable board now connects both C127 and the damped C131 bank. With both connected, all 12 limiting load-step simulations held TP122 between **4.908401 and 5.087960 V**. Reopening only C131 on the same layout dropped the 8 V heavy-step minimum to **4.877181 V**. The simulations include the positive-rail copper and damper branches. They assume a common ideal ground and working control connections. KiCad reports 16 opens elsewhere on this board. [Editable board](../E4.19-editable-trial.zip) · [Reopened CAD checks](../E4.19-native-check.json)

| Branches on the same copper | Lowest regulated TP122 | Highest TP122 over the run |
| --- | ---: | ---: |
| C127 and C131 connected | 4.908401 V | 5.087960 V |
| C131 open | 4.877181 V | 5.098666 V |
| Both open | 4.872230 V | 5.100894 V |

The 36 cases cover timing rows 14 and 130 and main row 1636 at nominal and hot/minimum copper, concentrating the load at either R151 or U1401. In 60 additional issued-row replays with both branches connected, 40 operating cases passed and 20 hard-connected-bank controls failed as expected. The operating cases spanned 4.908401–5.088217 V at TP122. [36 circuits](distributed-fixtures.zip) · [Measurements](distributed-transients.csv) · [Waveforms with extrema](distributed-waveforms.csv.gz) · [60 issued-row results](distributed-limiting.csv) · [Earlier PCB with C131 open](previous-C131-open.csv)

## Copper and load placement

R142 pin 4 feeds R128 pin 1. The 0.22 mm TP122 sense trace taps the shunt output. C127 has a separate 0.80 mm connection. The new R174-to-C131 trace is 0.65 mm wide with a short 0.45 mm section. Its extracted resistance is 25.915 mΩ nominal and 45.401 mΩ hot, in series with the fitted 56 mΩ damper. R175 to C148 contributes 0.988 and 1.809 mΩ respectively. All pads on the two main 5 V nets are reachable from their respective supply pins. [Damper branch resistance](bank-transfer.csv) · [Pad transfer matrices](dc-transfer.csv) · [Connectivity](unreachable-pads.json)

At 125 °C, 90% trace width and minimum copper thickness, R142 pin 4 to R128 pin 1 is 27.06 mΩ. Drawing 1 A at R128 lowers the sense point by 3.83 mV. The downstream copper from R128 pin 2 is 99.21 mΩ to R151 and 34.71 mΩ to U1401. The model uses 20 mΩ for each isolation jumper. With the whole modeled load placed at R151, its input falls to 4.777636 V. Check each receiving circuit against its own input specification with distributed, simultaneous loads and measured return impedance. [Individual load contributions](dc-load-sensitivity.csv) · [Jumper resistance specification](https://www.vishay.com/docs/20035/dcrcwe3.pdf#page=2)

## Replay

Export the native board geometry, use the port matrices above or regenerate them from the supplied source, and run the same issued row decks used in the fitted checks. The reduced circuit is checked against the full positive-rail matrix before any transient runs. [Rail extraction](../../replay/rail_transfer.py) · [Circuit generator](../../replay/extracted_output.py) · [Issued-matrix replay](../../replay/distributed_issued.py) · [Issued inputs and binding](README.md)

```sh
python3 distributed_issued.py candidate.xml E4.19-contract.json dc-transfer.csv bank-transfer.csv issued distributed --limiting limiting-rows.csv --jobs 8
```

## Measured return copper and shared loads

All 120 operating cases passed at TP122 with both supply and return copper modeled. Repeating 36 operating cases on the fine mesh also passed. [Results at TP122, R151 and U1401](return-copper/README.md)

## All issued rows

With nominal and hot positive-rail copper, all 19,072 operating cases passed and all 64 fault controls failed as expected. [Four full matrices and measured extrema](distributed-matrix/README.md) · [Simultaneous loads and actual returns](return-copper/README.md)
