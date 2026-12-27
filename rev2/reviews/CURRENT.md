# GR86 Rev 2 · E922 protection update

**[Active local assignment](B3-E9/58abc56/PROTECTION.md)** · [H2 fuse schedule](../qualification/E922/H2.md) · [Comparison tool](B3-E9/58abc56/check.py)

Use the current `design/asc-r2d-e922-pilot` tip. Control hardware is at `58abc56`. Limit changes to the two OV clamps and the harness fuse. Keep ordering on hold. Earlier work queues below are historical.

## Previous E922 pilot brief

[Original scope](B3-E9/1453e99/PILOT.md) · [Quote instructions](B3-E9/1453e99/JLC.md) · [Parts check](B3-E9/1453e99/pick.py)

## GR86 Rev 2 · E9.21 · engineering HOLD

[Download the offline parts viewer](B3-E9/1eaaa67/E921-REVIEW-HOLD.html) to search by designator, MPN or JLCPCB code. [Pilot and annual comparisons](../qualification/E921/order/README.md) include owner GPS, indicative assembly and example PCB prices. Two assembled units cost an estimated $1,657.54–1,707.32 combined, with 69 assembly shortages. Two starts of 25 average $251.24–253.79 per unit before exclusions. The custom PCB and all 217 supplier lines lack current quotes.

**Do not order the first article or either production lot.** [Decision and evidence needed](B3-E9/1eaaa67/RESULTS.md) · [Resume checkpoint](B3-E9/1eaaa67/PROGRESS.md) · [Paired results](B3-E9/1eaaa67/E921-ORDER-HOLD.json)

Two clean audits of [control 258](../qualification/E921/README.md) at `06862232c64b884c2ffa9a05b482b2b4925683c7` agreed on five scoped passes, eight failures, five blocked and two conditional results. Power, Monitor age, the unscreened USB threshold, supplier confirmation and all 16 physical gates remain open. U401 is the only owner installation. The [prior receipts](B3-E9/1eaaa67/E921-HOLD.json) are retained.

[Printed sheets](../qualification/E921/checks/E921-HOLD.pdf) · [Placements](../qualification/E921/checks/placement-HOLD.pdf) · [Internal packet](../qualification/E921/quote/README.md) · [Cost](../qualification/E921/order/README.md) · [Power measurements](../qualification/E921/power/MEASURE.md) · [Verification](../qualification/E921/VERIFY.md)

[Standing assignment](B3-E9/1eaaa67/PERSISTENT.md) · [Product](B3-E9/1eaaa67/PRODUCT.md) · [Sourcing scope](B3-E9/1eaaa67/PROCUREMENT.md) · [Independent starting findings](B3-E9/1eaaa67/INDEPENDENT.md) · [Electrical scope](B3-E9/1eaaa67/ELECTRICAL.md) · [Audit rules](B3-E9/1eaaa67/AUDIT.md)

## GR86 Rev 2 • E9.20 power recovery • Engineering HOLD

**Do not order either lot.** [Finding-by-finding decisions](B3-E9/7459032/RESULTS.md) · [Work log](B3-E9/7459032/PROGRESS.md) · [Candidate](../qualification/E920/README.md) · [Circuit](../qualification/E920/checks/E920-HOLD.pdf) · [Placements](../qualification/E920/checks/placement-HOLD.pdf) · [Reproduction](../qualification/E920/VERIFICATION.md)

Issue 257 leaves the fitted board and firmware unchanged. The [latest engineering decisions](B3-E9/7459032/RESULTS.md#issue-257-power-decisions) cover U152 backfeed, SD recharge current, capacitor tolerances and the separate sensor supply. The proposed changes still miss limits on short interruptions or load steps. Keep every trial out of the issued BOM.

Issue 256 revises both oil inputs, moves R521 and corrects the sensor trim. It fixes an alarm race at first mount, keeps storage warnings visible under BLE load and strengthens the inspection sequence. The 40.7 kΩ monitor retains +6.025 mV in the 800 ns opening case. Releasing host load before the cut can still drive U801 past 244 mA. The [decision record](B3-E9/7459032/RESULTS.md) also identifies the sensor launch, input peaks, reverse transfer, clock, capacitance, thermal and sourcing gates. The issued layout has zero opens or parity errors. JLCPCB would fit 440 SMT and 10 through-hole parts including C407. Only U401 is owner-fitted. Both lots, the independent first-article decision and all 16 physical dispositions remain on HOLD.

## GR86 Rev 2 • E9.19 power and recorder integration • HOLD

**Do not order either lot.** [Closure and next decisions](B3-E9/4633528/RESULTS.md) · [Native project](../qualification/E919/README.md) · [Schematic](../qualification/E919/checks/E919-HOLD.pdf) · [Recorder events](../qualification/E919/recorder/README.md) · [Power](../qualification/E919/buck/README.md) · [Factory gates](../qualification/E919/factory/RFQ.md) · [Verification](../qualification/E919/VERIFICATION.md)

The E9.19 candidate has 87 open connections on 34 nets. Address EN overshoot, instantaneous shunt current, installed rail limits and power-loss warning before routing. JLCPCB process acceptance and first-article qualification remain pending.

[Incoming assignment](B3-E9/4633528/PERSISTENT.md) · [Independent E9.18 review](B3-E9/4633528/INDEPENDENT.md) · [Historical reproducer](B3-E9/4633528/GR86_E918_Checks_4633528.py)

## GR86 Rev 2 • E9.18 editable power candidate • HOLD

**Do not order or manufacture either lot.** [Decision and next actions](B3-E9/54cac7d/RESULTS.md) · [Native KiCad](../qualification/E918/README.md) · [Schematic PDF](../qualification/E918/checks/E918-HOLD.pdf) · [Power tests](../qualification/E918/buck/README.md) · [Logic and GNSS](../qualification/E918/auxiliary/README.md) · [Geometry](../qualification/E918/design/README.md) · [Factory plan](../qualification/E918/factory/README.md) · [Inspection](../qualification/E918/inspection/README.md) · [Verification](../qualification/E918/VERIFICATION.md)

The branch design/asc-r2d-e918-power-closure removes the C206 branch, revises 5 V, 3.3 V, SD and GNSS circuitry and corrects receipt reuse. The 14 V simulated write qualifies. Low-capacitance steps and high-ESR stress still fail. Resolve these limits and supplier tolerances before completing the 84 open connections on 34 nets. The owner fits PA1616D only.

[Assignment](B3-E9/54cac7d/PERSISTENT.md) · [Independent findings](B3-E9/54cac7d/INDEPENDENT.md) · [Historical reproducer](B3-E9/54cac7d/GR86_E917_Checks_54cac7d.py) · [Progress](B3-E9/54cac7d/PROGRESS.md)

## GR86 Rev 2 • E9.17 editable redesign • HOLD

**Do not order or manufacture either lot.** [Decision and remaining work](B3-E9/e6a6e9c/RESULTS.md) on `design/asc-r2d-e917-power-redesign`. [Circuit and placement](../qualification/E917/README.md) · [Schematic PDF](../qualification/E917/checks/E917-HOLD.pdf) · [Power evidence](../qualification/E917/buck/README.md) · [Reservoir and GNSS](../qualification/E917/auxiliary/README.md) · [Inspection](../qualification/E917/inspection/README.md) · [Two-lot plan](../qualification/E917/factory/README.md) · [Verification](../qualification/E917/VERIFICATION.md)

The 14 V forced write no longer hits the modeled current limit. C206 misses the inherited readiness requirement. Resolve that conflict first. The board has 96 open connections awaiting engineering and stack decisions. E9.13 remains the historical physical control. No replacement manufacturing archive is authorized.

## Assignment and inputs

**[E9.17 assignment](B3-E9/e6a6e9c/PERSISTENT.md)** on `design/asc-r2d-e917-power-redesign`. [Independent review](B3-E9/e6a6e9c/INDEPENDENT.md) · [Input check](B3-E9/e6a6e9c/check_inputs.sh) · [Reproduction](B3-E9/e6a6e9c/GR86_E916_Checks_e6a6e9c.py) · [Original engineering brief](B3-E9/8d9e71d/PERSISTENT.md)

The [newer E9.16 evidence](https://github.com/tranquilWorks/gr86-cca-telemetry/blob/e6a6e9c6355325e79b450f044093fbc212917817/rev2/reviews/B3-E9/f4c8288/RESULTS.md) lives on a separate branch. Use the two inputs independently. The incoming handoff is retained below the E9.17 results.

## Previous E9.16 baseline on this branch

**Do not order. Replace U121 for the next engineering build.** [E9.16 results and closure tests](B3-E9/f4c8288/RESULTS.md) on `design/asc-r2d-e916-power-decision`. The physical board is still E9.13, tree `c86669ae021b219a9b6e173f3a81fd9aea3e728e`. The E9.14 manufacturing archive is unchanged and blocked. Neither the regulator trial nor the GNSS proposal is a production revision.

[Engineering overview](../qualification/E916/README.md) · [Power and recovery](../qualification/E916/power/README.md) · [Replacement study](../qualification/E916/power/REPLACEMENT.md) · [Factory and sourcing](../qualification/E916/manufacturing/README.md) · [Current inspection](../qualification/E916/operator/TRAVELER.md) · [Checks](../qualification/E916/VERIFICATION.md)

The issued circuit still limits normal writes. The smaller reservoir trial fails startup and the project recovery period rule. E9.16 adds per-target blank and write records, shutdown sequence and paired UTC gap validation. No physical qualification recorded. Two lots of 25, all factory assembly except U401 PA1616D. Keep supplier contact, purchasing, manufacturing, release and vehicle use on HOLD.

[Assignment](B3-E9/f4c8288/PERSISTENT.md) · [Incoming review](B3-E9/f4c8288/INDEPENDENT.md) · [Prior result](B3-E9/3747ddd/RESULTS.md) · [Previous index](https://github.com/tranquilWorks/gr86-cca-telemetry/blob/24a1b939ac279c402356609ba9afab049d6db987/rev2/reviews/CURRENT.md)
