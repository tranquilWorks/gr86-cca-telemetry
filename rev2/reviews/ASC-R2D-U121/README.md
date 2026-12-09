# PWR-E3 main regulator timing review

**Hold both 25-board lots. PWR-E2 exceeds 1 MHz. The PWR-E3 two-resistor trial resolves that failure over the issued 8–16 V cases, but still exceeds the 1,000 ns programmed pulse limit during a sustained brownout.** Raising the upstream cutoff also lost the required 9.5 V MAIN start in the tested corners. Physical verification is open. [Assignment](../ASC-R2D-U121-timing.md) · [TI operating limits, §§6.3 and 7.3](https://www.ti.com/lit/ds/symlink/lm5013-q1.pdf)

[Editable trial CAD](editable-PWR-E3.zip) · [Trial BOM](RFQ/BOM.csv) · [Test results and waveforms](evidence/README.md) · [Replay instructions](replay.md)

## What was tested

The baseline is the PWR-E2 CAD and BOM at `cc1566865e7950bafbfe214964107cb0769ccad7`. The independent counter counted switch starts in [7, 8) ms and divided count minus one by the elapsed time between the first and last starts. Exactly 128 of 256 rows exceeded 1 MHz. All used the 0.85× timing assumption. Row 195 reached 1.162593 MHz at 5 ns and 1.162709 MHz at 0.625 ns. [All 256 baseline waveforms](baseline/README.md) · [Baseline rows](baseline/frequency.csv) · [Convergence](baseline/convergence.csv) · [Fine waveform](baseline/limiting-fine-waveform.csv) · [Counter patch](baseline/peer-counter.patch)

The PWR-E3 trial uses a 17.2 kΩ R121 and a 33 mΩ R110 on the existing lands. L121 remains the 10 µH Bourns SRP1265A-100M. R124/C125/C126 remain 4.22 kΩ, 10 nF and 91 pF. Changing R121 alone to 17.2 kΩ leaves too much input drop across the original 0.47 Ω feed resistor. A 17.2 kΩ, 1 µH trial reached 4.327 A in the 16 V fast corner. A 20 mΩ feed trial reached 5.100051 V in one 5 ns startup-suite row. The same row fell within limits at 2.5 and 0.625 ns. Both observations are retained. [Alternative component tests](evidence/passive-alternatives.csv)

The switching and ripple drivers read the selected components from a KiCad netlist cross-checked against the fitted BOM. A 14.7 kΩ mutation restores an overfrequency result. A 47 µH winding with unsupported DCR and a mismatched BOM both trigger explicit errors.

| Simulation at the specified source settings | Result |
|---|---|
| 4,512 operating, 256 timing and 2,048 enable/startup cases | All 6,816 passed. All 16 deliberately hard-connected reservoir controls failed. The earlier enable network reproduced its 96 failures in 128 starts. |
| 108 replays of limiting rows from 5 ns through 0.625 ns | Maximum settled rate 996.298 kHz. Maximum regulated pulse 996.720 ns. Margins are 3.702 kHz and 3.280 ns within this grid. |
| 144 intermediate-line and crossed resistor-tolerance runs | All passed from 8 through 16 V at the input of R110. The lowest instantaneous U121 VIN in the issued sets was 7.9382 V. |
| Issued TP122 regulation and startup | Regulated extrema 4.90321 to 5.09954 V. All qualified cases started once with zero unintended resets. Worst whole-run inductor peak 3.41465 A. Minimum shunt current 0.37607 mA. |
| Pulse spacing | Shortest individual period 470 ns during the full post-step record. Its reciprocal is an instantaneous rate. Settled frequency above was measured separately in each steady window. All compared off-times met the model's 50/250 ns condition. |
| Type-3 injection | Minimum 18.924 mV p-p for local VIN ≥7.938 V in the prescribed CCM test. Forced 6 V, 5.1 V output and 0.4 V switch loss produced 8.412 mV against the 12 mV criterion. No 6 V shutdown plateau maintained 4.90–5.10 V. The largest forced ripple, 54.480 mV, includes the high-line sensitivity. At a held 6.25 V feed, a separate switched CCM replay measured 11.057–11.081 mV per cycle at 0.625 ns against the 12 mV minimum. |
| Sustained brownout | At a 7.5 V stage feed, TP122 stayed in range while a programmed pulse reached 1,060.18 ns. At 6.5 V it reached 1,224.41 ns. Six enable/timing profiles, two loads, eight sag floors and three ramp rates were exercised. |
| Protected-input surge sensitivity | The input protection model peaked at 20.395 V. Holding a separate stage source at 20.0 V produced 1.00297 MHz. At the 20.395 V envelope peak, a 0.625 ns independent replay measured 1.003364 MHz. The forced plateau establishes a sensitivity. Actual simultaneous switching through the short surge remains open. |

[All operating cases](evidence/operating-results.zip) · [Failing feedback waveform](evidence/low-line-feedback-waveform.zip) · [Selected case measurements](measured-cases.csv) · [Editable project identity](evidence/native-identity.json) · [Input-cutoff trials](upstream-cutoff.csv)

## Why a resistor cannot close brownout

At the 7.5 V operating point, the slow timer's 1 µs limit permits at most about 16.24 kΩ nominal after including R121 tolerance and drift. The 16 V fast corner needs over 17.1 kΩ in the tested circuit. Changing only the enable-divider ratio also has incompatible bounds. At a falling pin threshold of 1.35 V, keeping local VIN above 7.94 V needs a divider ratio of at least 5.88. An 8 V cold start at the 1.60 V rising threshold allows at most 5.00 even before resistor tolerance, bias or RC response. [TI electrical characteristics](https://www.ti.com/lit/ds/symlink/lm5013-q1.pdf#page=5)

The upstream LTC4367 trial varied R103 with the original R102 and R104, measured loaded VIN at gate turn-off, and cold-started directly at 9.5 V MAIN. With 20.0 kΩ the earliest turn-off left 7.9730 V locally, but the late corner did not start. With 20.2 kΩ the earliest turn-off was already down to 7.9288 V. The 24.3 kΩ baseline started at 9.5 V and allowed local VIN to reach 7.1217 V. This sweep includes 0.15/0.80 A input proxies and an extra 0/0.14 V diode-drop sensitivity. It does not qualify a new input protection setting. [LTC4367 thresholds](https://www.analog.com/media/en/technical-documentation/data-sheets/ltc4367.pdf#page=4)

**Proposed fix.** preserve the 9.5 V loaded-MAIN requirement and evaluate a fixed-frequency synchronous stage with a guaranteed timing window, adequate current during reservoir startup, and coordinated UVLO. The LM70840-Q1 with an external clock has enough preliminary off-time margin at 6.5 V. The LMR38025-Q1's 300 ns maximum minimum off-time makes it a poorer fit at that voltage. Clock acquisition, fault and thermal performance, the 80 V input rating, compensation and new copper still need qualification. Raising the minimum restart voltage would change crank behavior. [Design options and calculations](design-options.md) · [TI electrical limits](https://www.ti.com/lit/ds/symlink/lm70840-q1.pdf)

The ±15% silicon factor is an engineering sensitivity. TI does not give a production min/max for these on-time rows. TI lists typical on-times at selected RON/VIN combinations. Keep FA24/FA26 open for signed scope data and uncertainty, and obtain a production bound or document the limits of lot characterization. [First-article supplement](first-article.md) · [Serial measurement sheet](first-article.csv)

## Trial material

R121 is KOA RN73H1JTTD1722B25, 0603, ±0.1%, 25 ppm/K, JLC C4342889. The JLC listing showed zero direct inventory. DigiKey listed 6,511. R110 is Vishay WSL2512R0330FEA18, 2512, 33 mΩ, ±1%, 75 ppm/K, 2 W, C2076261. LCSC listed 105 and Mouser 11,597. These are catalog snapshots reviewed December 9, 2026. At one per board, allow 25 fitted plus a provisional 10 feeder pieces per lot, or 70 of each for two lots. JLC must confirm attrition, loading and material allocation for each run. [KOA](https://www.koaspeer.com/pdfs/RN73H.pdf) · [R121 at JLC](https://jlcpcb.com/partdetail/KOA_SpeerElec-RN73H1JTTD1722B25/C4342889) · [DigiKey](https://www.digikey.com/en/products/detail/koa-speer-electronics-inc/RN73H1JTTD1722B25/10675115) · [Vishay](https://www.vishay.com/docs/31057/wslhigh.pdf) · [LCSC](https://www.lcsc.com/product-detail/Current-Sense-Resistors-Shunt-Resistors_Vishay-Intertech-WSL2512R0330FEA18_C2076261.html)

Keep the provisionally accepted four-layer stack and its supplier confirmation. The E2 order files are historical. Final regenerated order files await electrical closure.
