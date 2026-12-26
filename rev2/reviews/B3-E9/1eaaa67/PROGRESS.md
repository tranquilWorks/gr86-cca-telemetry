# E9.21 resume point

**Branch `design/asc-r2d-e921-self-audit` · first article, A and B HOLD.** Parent `b2633a59`. E920 issue 257 frozen. Work under [E921](../../../qualification/E921). No supplier engagement, purchasing, powered work or release.

- Logger and three-mode BOX integrated in `a8759bc`. Replayed all seven controls and 16 recorder checks. The 48 injected read faults and missed degradation now surface. Monitor still requires acquisition-age evidence. Two builds each reproduced logger app `9e9078593c33ac52` and BOX `5acf9449717c2747`.
- [Fitted selection](../../../qualification/E921/sourcing/DECISIONS.md) includes D101/C177 reel changes, R203/R1407 dedicated patterns and a local reset reroute. Native board SHA-256 starts `850649c09b11b72e`. 324 nets, 0 opens, dual DRC and all four disabled-rule challenges clean. Assembly and actual registration pending.
- [Sourcing](../../../qualification/E921/factory/CATALOGUE.md) at Dec 26. $252.78 separate or $217.41 pooled per board in factory parts. Pooled indicative $254.02 with owner GPS and standard assembly before exclusions. 79 pooled shortages, 217 unquoted. Start at L121, F1101 and C1404/C1405.
- Adverse power controls remain. U801 −35.235 mA and −4.263 mV. U1401 −164.106 mA. Shared recovery −237.80/−352.32/−163.69 mA across harness models. Keep all 16 physical gates open.
- Resume with `cd rev2/qualification/E921 && python3 -B sourcing/economics.py && python3 -B sourcing/selection.py`. Next close A03/A08/I05, seal the images, finish the electrical decisions and held quote bundle, then both clean audits per [assignment](PERSISTENT.md).
