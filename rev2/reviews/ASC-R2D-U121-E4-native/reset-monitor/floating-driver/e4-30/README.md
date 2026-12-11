# E4.30 prototype order hold

The editable board has 26 missing connections and 15 dangling tracks or vias. The reopened project has zero schematic ERC messages and zero PCB-to-schematic differences. The component and pin checks covered all 141 power-sheet parts and 368 parts elsewhere. The engineering archive includes the project, local libraries, models, netlist and reports. [Editable project](engineering-cad.zip) · [Reopened board report](reopened-drc.json) · [Power schematic](power-sheet.pdf)

## Electrical changes and measured results

| Design change | Previous result | E4.30 result | Remaining work |
| --- | --- | --- | --- |
| Fit R197 at 44.2 Ω, L124 at 330 nH and C196 at 4.7 nF | The original hot startup reached 4.056 A. A 150 Ω trial reached 83.05 V on the 60 V switch. | At 20.173 V input the 1 ns simulation reached 3.586 A and 56.21 V at 125 °C, and 3.093 A and 59.05 V at −40 °C. Both completed 8.05 ms and enabled once. | Check the remaining supply and load trajectories, the mounting parasitics and the frequency-dependent inductor loss. The cold run leaves 0.95 V below the switch rating. |
| Use the same damping parts in the forced-switching sweep | Two of 44 earlier cases failed. | All 44 E4.30 cases passed. The highest modeled switch current was 3.496 A and the highest drain voltage was 47.87 V. | A fixed output and forced pulse train omit interactions between the two converters during startup. |
| Increase the low-side gate resistor R186 from 47 Ω to 82 Ω on its existing 0402 land | At 7.8 V, 0.15 A load and the slow gate corner, Q122 dissipated 1.706 W and peak simultaneous channel current reached 11.95 A. | A matched 200 µs simulation gave 0.548 W and 4.88 A. R186 averaged 32.9 mW over 19 complete cycles. | Check the other loads, gate timing, resistor pulse loading and junction temperature on the routed board. |

The fine-step cold/hot cases use tolerance-adjusted components. The coarse repeats are recorded separately. The CSV files identify the conditions and time windows. [Startup cases](auxiliary-startup.csv) · [Forced-stage cases](auxiliary-forced-stage.csv) · [Matched switch losses](matched-heat.csv) · [Gate resistor losses](resistor-power.csv) · [Reproducible circuit decks and logs](measured-circuits.zip)

## Before ordering

1. Close the remaining connections, remove dangling copper and repeat the clearance, parity and current-path checks on the saved board.
2. Run a fully discharged main and auxiliary startup from the protected input across the required cases. Check startup by 6 ms, rail regulation, pulse timing and resets through the full observation window. A simulation that stops early stays open.
3. Repeat the issued electrical matrix against that routed design. Regenerate the factory files and purchasing documents after it passes. Confirm allocation for exact parts with blank supplier IDs. [Power components](power-parts.csv)
4. Use the first article to measure startup, switch voltage and current, and temperature under the documented source and load conditions. Keep the two lots of 25 on hold until those measurements pass.

The clock supply startup model uses the TPS70933 timing data, the REF3125 settling data, the comparator power-on reset interval and the SiT8924B startup interval. The actual board uses different loads and capacitances from the regulator and reference datasheet fixtures. [TPS709-Q1](https://www.ti.com/lit/ds/symlink/tps709-q1.pdf) · [REF31-Q1](https://www.ti.com/lit/ds/symlink/ref31-q1.pdf) · [TLV9020-Q1](https://www.ti.com/lit/ds/symlink/tlv9020-q1.pdf) · [SiT8924B](https://www.sitime.com/support/resource-library/datasheets/sit8924-datasheet) · [Coilcraft RF model](https://www.coilcraft.com/getmedia/8b8dc5bb-0e94-4194-b919-ac2586274005/spice_1008cs.pdf)
