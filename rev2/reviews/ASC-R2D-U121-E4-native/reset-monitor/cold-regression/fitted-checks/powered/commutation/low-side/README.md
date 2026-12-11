# Slowing the lower MOSFET turn-on

Adding 10 Ω in the lower gate turn-on path and a diode for turn-off reduced the modeled 16 V pair loss from 1.984 W to 0.653 W. The 18 Ω test reduced it further to 0.428 W. Both devices still conduct together. Both 10 Ω and 15 Ω completed at both input limits at 0.5 ns. At 8 V the 15 Ω trial raised channel loss from 0.271 W with 10 Ω to 0.726 W and introduced a 13.5 A shared-current peak. The engineering board retains direct drive. [Every trial and solver diagnostic](results.csv) · [Integrated simultaneous current](simultaneous-current.csv) · [Gate-edge samples](gate-edges.csv.gz)

| Input and load | Lower external R | Maximum step | Pair channel loss | Shared-current loss | Peak shared current |
| --- | ---: | ---: | ---: | ---: | ---: |
| 8 V, 0.99 A | 0 Ω | 0.5 ns | 0.214 W | 0.000 W | 0.0 A |
| 8 V, 0.99 A | 10 Ω | 0.5 ns | 0.271 W | 0.000 W | 0.0 A |
| 8 V, 0.99 A | 15 Ω | 0.5 ns | 0.726 W | 0.519 W | 13.5 A |
| 16 V, 0.15 A | 0 Ω | 0.5 ns | 1.984 W | 1.922 W | 57.6 A |
| 16 V, 0.15 A | 4.7 Ω | 0.5 ns | 1.197 W | 1.139 W | 40.6 A |
| 16 V, 0.15 A | 10 Ω | 0.5 ns | 0.653 W | 0.592 W | 32.3 A |
| 16 V, 0.15 A | 15 Ω | 0.5 ns | 0.530 W | 0.478 W | 29.9 A |
| 16 V, 0.15 A | 15 Ω | 1 ns | 0.647 W | 0.499 W | 27.9 A |
| 16 V, 0.15 A | 18 Ω | 0.5 ns | 0.428 W | 0.371 W | 21.3 A |

7 of 40 added gate-network cases completed. The table uses complete cycles only. Every incomplete attempt retains its deck, hash and log. The bypass diode uses a 12 pF junction model with 0.5 Ω series resistance. It has no specified reverse-recovery model or selected MPN. Of the 16 V cases, 15 Ω completed at both maximum timesteps. The difference between these estimates is relevant to the temperature budget. [Fixtures, common controller model and per-cycle powers](fixtures.zip) · [Preparation script](../../../../../replay/low_gate_filter.py) · [Direct-drive measurements](../README.md)

The TI macro does not model temperature. The two package channel estimates exclude driver, reverse-recovery and other losses. Compare an identified automotive diode’s measured or vendor-modeled switching and capacitance, model the copper and package inductance, and capture both VGS signals, switch voltage, input current and package temperatures on the same board before fitting a gate ECO.
