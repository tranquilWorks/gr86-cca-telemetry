# All issued rows with both output branches connected

All 19,072 operating cases passed the issued averaged screen, and all 64 hard-connected-bank controls failed it as expected. Each of the 4,784 issued rows ran at both copper corners, with the load concentrated at each of two pads. This test uses the extracted positive rails and a common ground. The separate return-copper tests introduce physical returns and distribute current between the pads. [Return-copper tests](../return-copper/README.md) · [Matched C131 fault](../power-distribution.md)

| Copper and load pad | Lowest regulated TP122 | Highest TP122 during the run | Minimum row | Maximum row |
| --- | ---: | ---: | --- | --- |
| [nominal-R151.1](nominal-R151.1.csv.gz) | 4.909096 V | 5.090975 V | timing 14 | main 1711 |
| [nominal-U1401.12](nominal-U1401.12.csv.gz) | 4.908401 V | 5.090976 V | timing 14 | main 1711 |
| [hot-R151.1](hot-R151.1.csv.gz) | 4.911627 V | 5.090610 V | timing 10 | main 1723 |
| [hot-U1401.12](hot-U1401.12.csv.gz) | 4.910286 V | 5.090610 V | timing 14 | main 1723 |

Each CSV gives the issued circuit hash, modified circuit hash, integrator, voltage, winding current, limiter duration, shunt current, startup and shutdown counts for every row. The two positive-rail matrices remained byte-identical after routing U130. [Reproduce the circuits](../../../replay/distributed_issued.py) · [Pad transfer](../dc-transfer.csv) · [Damper transfer](../bank-transfer.csv)
