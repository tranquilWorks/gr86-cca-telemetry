# GR86 logger at $100–$150 retail

At 25 boards, the lowest full-feature E4.30 estimate is **$189.76 per logger** for priced components, GNSS and selected assembly fees. E3 comes to **$147.97**, leaving **$2.03** at the $150 selling price for the bare PCB, three unpriced factory parts, enclosure, loom, shipping, testing, any power-stage change and margin. E4.30 still has 29 unpriced factory MPNs. Both estimates assume a 25-board run and preserve the Hachi and GJP interfaces. [Expanded source and feature comparison](value-options.csv) · [Fitted E4.30 parts](material.csv)

| Parts, GNSS and selected fees, USD per logger | 25 boards | Material pooled across two 25-board runs |
|---|---:|---:|
| E4.30, all features | 189.76 | 176.75 |
| E3, all features | 147.97 | 137.42 |
| E4.30, optional-display cost study | 174.02 | 162.30 |
| E3, optional-display cost study | 132.17 | 122.94 |

The display study removes the 43 placements on the display interface and cutoff sheets from the estimate, then recalculates quantities and assembly fees. The host/flex interface and both CAN buses remain in the calculation. Changing the product would require an owner decision and electrical verification. The full-feature figures use the lower available price for each exact MPN. Coilcraft lists a $25 leader/trailer charge per partial reel if the assembler requires one. The totals omit incoming freight, consignment charges and margin. [6.8 µH source](https://www.coilcraft.com/en-us/products/power/shielded-inductors/molded-inductor/xgl/xgl6030/xgl6030-682/) · [22 µH source](https://www.coilcraft.com/en-us/products/power/shielded-inductors/molded-inductor/xgl/xgl6060/xgl6060-223/) · [Vishay resistor](https://www.mouser.com/en/ProductDetail/Vishay-Thin-Film/PHPA1206E1002BST1?qs=QNEnbhJQKvYbLdDK%252BJcXEw%3D%3D)

If the logger ships with the project H2 loom, the ASC housing and six MAIN sockets alone add **$2.57 per logger** at 25. That takes E3 to **$150.53** before the bare PCB, the other housing and contacts, fuse, wire or labor. This calculation uses the loose-loom schedule. A buyer supplying their own adapter has a different kit cost. [Project loom schedule](../../../ASC-R2D/assembly/review/connectors-and-harness.md) · [TE housing, 25 at $1.6068](https://www.digikey.com/en/products/detail/te-connectivity-amp-connectors/1376106-1/2273524) · [Molex sockets, 150 at $0.16](https://www.mouser.com/en/ProductDetail/Molex/43030-0009?qs=MuwpYaHj752E2A9Lg%2FL5Zg%3D%3D)

## Original catalog and regulator comparisons

The first alternate-source estimate used distributor prices for two regulators. Under that narrower purchasing assumption E4.30 came to $195.18 with GNSS and selected assembly fees at 25. The following table shows the material breakdown before those fees. [Original lot comparison](scenarios.csv)

| Per saleable logger, USD | One lot of 25 | Material pooled for two lots of 25 |
|---|---:|---:|
| E4.30, catalog and distributor fallback, priced factory parts | 183.61 | 169.01 |
| E4.30, alternate regulator sources, priced factory parts | 165.25 | 152.18 |
| E4.30, alternate sources and GNSS | 177.96 | 164.89 |
| Earlier E3, alternate 3.3 V regulator source and GNSS | 138.41 | 127.05 |

E3 has 347 factory placements and three unpriced factory part numbers. With selected assembly charges its subtotal is **$151.84** at 25, or **$140.48** per board if material for both lots can be pooled. E3 also fails the brownout test. E4.30 has 459 placements. Its 5 V sheet alone accounts for $52.50 of the priced factory parts after alternate sourcing, with 44 placements on that sheet still unpriced. Each sheet receives its share of the cost of parts used across multiple sheets. [Sheet totals](cost-by-sheet.csv) · [E3 parts](e3-material.csv) · [E3 voltage and timing results](../../ASC-R2D-U121/README.md)

The two alternate 25-piece prices are $4.50 for the LM5146QRGYRQ1 and $3.3584 for the LM63625DQPWPRQ1. The E3 design uses only the latter. The indexed Maritex price for the PA1616D is an approximate USD screen. The distributor quotes 52.05 PLN net at 25. Exchange, shipment, consignment, reeling, availability, loading allowances on distributor lines and factory acceptance can change the result. Catalog prices come from the archived JLC pages or the identified library index. Each CSV line identifies its source and loading treatment. [Mouser LM5146](https://www.mouser.com/en/ProductDetail/Texas-Instruments/LM5146QRGYRQ1?qs=PqoDHHvF64%252Bqr7KHxro84Q%3D%3D) · [DigiKey LM63625](https://www.digikey.com/en/products/detail/texas-instruments/LM63625DQPWPRQ1/10715352) · [Maritex PA1616D](https://www.maritex.eu/en/product/cdtop-technology-pa1616d-gnss-modules-gps-cdpa1616d)

## Pilot assembly charges

Using the published Standard PCBA schedule, a 25-board run adds $17.22 per E4.30 board or $13.43 per E3 board for the double-sided setup and stencil, one feeder per distinct SMT MPN, SMT contacts, plated-hole contacts charged at the manual joint rate and the hand-soldering lot fee. The contact counts come from the fitted native footprints. Each 25-board lot incurs its own charges. This is a budget estimate. The supplier determines joint classification, feeder loading and any additional test, inspection or fixture charges. At $150 retail the regulator-only sourcing scenario needs at least **$45.18 less per unit** at 25, plus enough to cover all omitted costs. [Counts, fees and headroom](assembly-screen.csv) · [Supplier fee schedule](https://jlcpcb.com/help/article/pcb-assembly-price)

## Hachi and GJP

The project specifies an ASC-only H2 loom for the 2025 US LHD Hakone and an opt-in GJP Gen2 OBD2 3.3.4 decoder on the independent CAN2 bus. I replayed the GJP decoder, four CAN2 driver and logging tests, two ASC commissioning-report tests and the 28 GPIO bindings from the archived firmware. The fixtures include malformed and truncated frames, opt-in decoding and listen-only operation. Vehicle and kit acceptance still require the identified harness, actual frames and reference readings. Preserve these interfaces and the standalone SD logger in any cost reduction. [GJP test](gjp-fixture.txt) · [CAN2 tests](can2-fixture.txt) · [ASC tests](asc-fixture.txt) · [GPIO contract](gpio-fixture.txt) · [Project interfaces](../../../ASC-R2D/assembly/flex-and-clients.md) · [Hachi adapter](https://hachielectronics.com/products/2022-gr86-brz-asc-can-adapter) · [GJP downloads](https://geraldjustprojects.com/gjp-io-box-download-frs-gt86-brz-gr86/)

## Reproduce the prices

Extract the archive and run the commands below in that directory. It contains the exact price breaks, both native netlists, board-derived placement inventories and calculation scripts. DNP and BOM exclusions are honored. The calculator checks each priced designator's footprint against the board. Unpriced rows have empty price cells. The second 25-board lot has a separate loading allowance wherever the source supplies one. The alternate distributor scenario prices the nominal assembly quantity. [Replay inputs and scripts](cost-replay.zip)

```sh
python3 product_material.py e430.xml placements.json price-inputs.json material.csv
python3 product_material.py e3.xml e3-placements.json price-inputs.json e3-material.csv
python3 cost_scenarios.py . e3.xml e430.xml
python3 standard_fees.py .
python3 value_options.py .
```
