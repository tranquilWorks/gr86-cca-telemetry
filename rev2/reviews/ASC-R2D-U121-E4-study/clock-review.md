# U121 clock, brownout and current-limit review

**Keep both 25-board orders on hold.** At 6.5 V on the U121 input, the 900 kHz trial needed an off-time of 197.17 ns in its worst corner. The divided-clock trial with the 22 µH winding gives 202.59 ns against the 200 ns target. Its longest requested on-time is 993.03 ns against the 1,000 ns limit. A local drop to 6 V still requires shutdown. The calculations below assume a locked clock. The latest routed design is PWR-E3. [Original review](README.md) · [Timing results](clock.csv)

## Parts and margins

| Design trial at 6.5 V | Longest on | Shortest off |
| --- | ---: | ---: |
| Original 900 kHz ±1%, original 35 mV winding-loss budget | 921.18 ns | 197.17 ns |
| LTC6990 automotive oscillator with 58.3 kΩ, same winding budget | 990.81 ns | 201.94 ns |
| 13.56 MHz oscillator divided by 16, same winding budget | 988.27 ns | 207.15 ns |
| Divided clock and 22 µH winding at 60.69 mV winding loss | 993.03 ns | 202.59 ns |

Trial parts for the divided clock are SiTime SIT8924BA-11-XXE-13.560000 and Toshiba 74VHC393FT(BJ), LCSC C5331508. Feed the oscillator to one CK input and take QD to SYNCIN. Hold CLR inactive during operation and tie unused logic inputs to defined levels. Use a 3.3 V supply available before U121 starts. The calculation assumes 3.0–3.6 V, at most 15 pF on QD, ±20 ppm oscillator stability plus a 100 ppm reserve. The counter's CK-to-QD delay is 1–23 ns over temperature at that load. Allowing successive edges to take opposite delay extremes and another 2 ns of divided-period error gives a 1,155.80–1,204.08 ns period. That extra 2 ns is an assumption for source jitter and signal integrity. Include the trace, SYNC input and probe capacitance when checking that load. Factory inventory for the exact automotive oscillator and both lots still needs confirmation. [SiTime data](https://www.sitime.com/support/resource-library/datasheets/sit8924-datasheet) · [Oscillator listing](https://www.digikey.com/en/products/detail/sitime/SIT8924BA-11-XXE-13-560000/11589035) · [Toshiba timing, pp. 8–9](https://toshiba.semicon-storage.com/info/74VHC393FT_datasheet_en_20170222.pdf?did=15617&prodName=74VHC393FT) · [Divider listing](https://www.lcsc.com/product-detail/C5331508.html)

The resistor-set comparison uses LTC6990HS6#WTRMPBF, divide-by-one and TNPW060358K3BETA, a 58.3 kΩ 0603 resistor. It allows ±2.2% oscillator frequency error, ±0.5% total external resistance error and an assumed ±0.75% per-cycle period sensitivity. Its 1.94 ns off-time margin with the original winding budget leaves little room for winding loss. [ADI specifications, pp. 2–3](https://www.analog.com/media/en/technical-documentation/data-sheets/LTC6990.pdf) · [Resistor specifications](https://my.mouser.com/en/ProductDetail/Vishay/TNPW060358K3BETA)

## What happens during a sag

With the 100 pF EN capacitor modeled at 120 pF total, a 16 V to 6.5 V step takes 1.31–1.91 µs to cross EN. With another 1 µs of assumed gate-disable latency, 1–3 clock edges can land after the step. At 6 V the same latency can admit up to three edges below the calculated 6.4824 V timing floor. At that input, the worst corner requires 1,075.79 ns on at the slow clock or 123.15 ns off at the fast clock. No fixed frequency can meet both timing limits at that duty. The rail and reset response through this interval remains open. [Shutdown sweep](exposure.csv)

The sweep crosses all 16 divider corners, step/1 ms/10 ms falls, eight final voltages, both EN capacitances and 0/200/1,000 ns of gate-disable delay. Edge counts bound all alignments using the shortest and longest cycle. EN times refer to the start of the drop. Empty cells mean the divider never trips or the step-only count does not apply. At 0 V the count represents incoming clock opportunities only. The 10 nF negative control permits up to 142 edges after an immediate drop to 6.5 V with the 1 µs delay. All 16 corners keep EN asserted at a steady 7.5 V.

The phase trace uses the slowest EN trip, fastest clock and 1 µs disable delay at 6.5 V. It records an edge already in flight when applicable. It tests 64 phase offsets, then resolves edges 1 ps before, at and after inhibit. A 1,024-offset replay and closed-form step solution check the extrema. One trajectory holds the previous duty command and one immediately requests the new equilibrium duty. Short final highs reflect the ideal asynchronous cutoff in these traces. COMP response, gate propagation, TP122 and power-good still need the switching model. TI gives its 60/200 ns on/off limits at a 7 V bootstrap bias. Low-line gate bias, SYNC-to-gate delay and actual inhibit time still need characterization. [Raw phase events](phase.csv) · [TI electrical conditions and sync requirements](https://www.ti.com/lit/ds/symlink/lm5146-q1.pdf#page=9)

## Inductor and current limit

One of 15 combinations met the current and timing screens together. Use Bourns SRP1265A-220M (22 µH, ±20%, 37 mΩ maximum at 25 °C) as the next trial, with CRCW0603510RFKEA (510 Ω) at ILIM and a **second** WSL2512R0330FEA18 (33 mΩ) in the low-side MOSFET source. R110 stays at the converter input. Kelvin-route the new shunt per TI's RSENSE circuit. The 0.20 V low-side loss budget includes both the shunt and MOSFET. [All 15 trials](stage.csv) · [Bourns winding data](https://www.bourns.com/docs/Product-Datasheets/SRP1265A.pdf) · [Assembly listing C2041465](https://jlcpcb.com/partdetail/BOURNS-SRP1265A220M/C2041465) · [Shunt listing C2076261](https://www.lcsc.com/product-detail/C2076261.html) · [510 Ω resistor](https://www.digikey.com/en/products/detail/vishay-dale/CRCW0603510RFKEA/1174634)

The calculated valley threshold is 1.200–2.051 A, including the 90–110 µA current source, −8 to +3.5 mV comparator limits, 1 mV extra sense error, ±1% resistors and 125 °C of resistance drift. Starting at the upper valley bound, one entire slow cycle plus 20 ns at 20.395 V across the winding gives a 3.627 A peak bound. This assumes at least 15.84 µH under bias and temperature, nonnegative output and an effective valley comparison before each new high-side pulse. The steady timing calculation uses up to 1.10 A mean winding current and hot copper resistance. With 510 Ω, 10 µH gave a 5.518 A bound. The 33 µH winding met the peak screen but its higher winding loss cut available off-time to 196.46 ns. These are conditional bounds. Startup charging, overload recovery, skipped cycles, clock loss and magnetic bias still need replay. [TI current-sense circuit](https://www.ti.com/lit/ds/symlink/lm5146-q1.pdf#page=23)

## Replay and release

Run from this directory with Node. Each comparison should return an empty diff.

```sh
node screen.cjs | diff -u results.csv -
for report in clock exposure phase stage
do
  node clock-phase.cjs "$report" | diff -u "$report.csv" - || exit 1
done
```

Before issuing factory files, select and route the FETs, compensation, clock supply and enable sequencing. Bound internal RT operation during startup and clock loss. Replay the 9.5 V loaded-MAIN cold start and issued operating, sag, rail, reset and current cases against the exported candidate netlist and BOM. The proposed trial still needs native electrical/layout checks, thermal evidence and the serial-linked first article called for in the assignment. [Replay source](clock-phase.cjs) · [Issued acceptance conditions](../ASC-R2D-U121-timing.md)
