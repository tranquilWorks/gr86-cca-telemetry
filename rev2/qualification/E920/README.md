# GR86 telemetry • Rev 2 E9.20 • engineering HOLD

**Both 25-board production lots are on hold.** Issue 190 is the first fully routed E9.20 checkpoint. It is an engineering control for the ongoing power and storage changes. It does not authorize an article, a purchase, programming a target or manufacture.

[Findings and signed margins](../../reviews/B3-E9/7459032/RESULTS.md) · [Progress and branch provenance](../../reviews/B3-E9/7459032/PROGRESS.md) · [Offline verification](VERIFICATION.md) · [SHA-256 inventory](SHA256SUMS)

## Start here

1. Open the [KiCad project](cad/GR86_Rev1.kicad_pro) or the [schematic PDF](checks/E920-HOLD.pdf) and [placement review](checks/placement-HOLD.pdf). The inherited project filename is intentional. [Native design](design/README.md) identifies the revision, stack, footprints and departures from E9.19.
2. Read [5 V and the installed shunt](buck/issued-HOLD.md), [3.3 V, SD and GNSS](auxiliary/README.md), [early warning and isolation](interlock/README.md) and [input protection](design/INPUT_ALTERNATIVES.md) together. Startup success in selected cases does not cover a warm restart at full processor load. The fitted input path has failed current stresses. An open clock switch can still couple a pulse.
3. Check [signal integrity](design/SIGNALS.md), [landing and terminal limits](design/MOUNTING.md), [enclosure](case/README.md) and [thermal evidence](thermal/README.md). Use the [E9.19 net reconciliation](checks/open-delta-HOLD.csv), [fresh netlist](checks/native.xml), [fitted records](parts.json), [placement source](placement.json) and [dual plated readback](checks/plated-HOLD.json). Both KiCad versions report zero open connections.
4. Review the [logger and display tests](recorder/README.md), [versioned firmware source](firmware-source/README.md), [build and blank-image evidence](images/README.md), [operator sequence](operator/SEQUENCE.md) and [inspection controls](inspection/README.md). Only the E9.20 tree is in scope. The [physical test plan](bench/first-article/README.md) has no signed passes.
5. Use the [factory ledger](factory/README.md), [access analysis](access/README.md) and [unsent capability request](factory/RFQ.md) to check feasibility. The factory places 399 SMT and 10 through-hole components per board, including C407. The owner fits only U401, PA1616D. No new inventory, lead time, assembly permission or landed price has been committed.

The issued PCB SHA-256 is `0f3bb50bfd050eca80fc35454d09e192c7d3ddb82fc44edd05978269dc381d2a`. Later experiments in the progress log are explicitly separate until their board, code, tests, images, station and factory evidence are regenerated together.
