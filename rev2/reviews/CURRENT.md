# GR86 Rev 2 · B3-E9.6

**Ready for independent engineering review. Orders remain on hold.** The [tested engineering commit](https://github.com/tranquilWorks/gr86-cca-telemetry/commit/378258cdc098440ee0ae0adb3ab7bb9f732af92f) implements the [82e1431 handoff](B3-E9/82e1431/CLOSURE.md). All 19 [local checks](../qualification/E9/checks/82e/ACTIONS.csv) passed. The register records supplier, hardware and independent decisions separately. No RFQ or order was submitted.

[Design decisions](../qualification/E9/REVISION.md) · [Before and after](../qualification/E9/checks/82e/run.txt) · [Host log](../qualification/E9/checks/host-tests.txt) · [Reproduction](../qualification/E9/VERIFICATION.md#e96-reproduction) · [Changed files](../qualification/E9/checks/82e/delta.csv)

Use the [E9.6 images](../qualification/E9/checks/82e/images.txt), desktop decoder E9.6, station version 4 and [F96 drawing on page 20](../qualification/E9/E9-visual-review.pdf#page=20) with the unchanged [board](../qualification/E9/cad/GR86_Rev1.kicad_pcb) and [schematic](../qualification/E9/E9-schematics.pdf). The controlled [KiCad 9 artwork](../qualification/E9/checks/82e/cam.txt) passed comparison. Keep alternate exports and the wide trial out of production. Verify fixture capability, reflow, stack and coupons with the supplier.

The 0 dBm profile depends on actual ESP plus BLE ≤240 mA, SD ≤180 mA, both efficiencies ≥80% and the provisional thermal limits. The conditional 12 V restart screen leaves only 49.49 mV at −20 °C. The fixed 1.15 V cold-drop stress still misses restarts. Measure installed power, recovery and display timing under simultaneous loads. Require the [physical capture contract](../qualification/E9/bench/first-article/CAPTURES.md) and [independent qualification](../qualification/E9/bench/first-article/ROUTINE.md).

[Purchasing issue 52](https://github.com/tranquilWorks/gr86-cca-telemetry/issues/52) stays open. [Partial material costs](../qualification/E9/checks/82e/economics.csv) exceed $96 per start before 41 lines and services. No signed price or allocation evidence has been received.

## Preserved independent review

[Findings](B3-E9/82e1431/README.md) · [Original requests](B3-E9/82e1431/ACTIONS.csv) · [Baseline replay](B3-E9/82e1431/replay.py) · [Original results](B3-E9/82e1431/results.txt) · [Matched pre-edit log](../qualification/E9/checks/82e/baseline.log)
