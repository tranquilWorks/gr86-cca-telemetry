# GR86 telemetry · Rev 2 E9.20 · issue 257

**Engineering candidate. Both production lots of 25 are on HOLD.** All 87 inherited connections are routed. The electrical, mechanical and sourcing evidence still prevents an independent first-article decision. No order, submission, programming, hardware test or manufacturing release is authorized.

[Findings, margins and next decisions](../../reviews/B3-E9/7459032/RESULTS.md) · [Progress and provenance](../../reviews/B3-E9/7459032/PROGRESS.md) · [Reproduction](VERIFICATION.md) · [File inventory](SHA256SUMS)

**Issue 257 retains the fitted issue 256 hardware and binaries.** The [additional power checks](experiments/README.md#issue-257-decisions) reproduce the short-pulse, card-feed and startup failures. Neither of the supervisor layouts nor the four capacitor layouts is authorized for assembly.

## Design review

1. Open the [KiCad project](cad/GR86_Rev1.kicad_pro), [23-sheet schematic](checks/E920-HOLD.pdf), [14-page placement review](checks/placement-HOLD.pdf) and [probe directory](checks/probe-access-HOLD.csv). The legacy project filename is intentional. The [drawing guide](design/README.md) explains the sheet order and the 243 component changes from E9.19.
2. Trace the [5 V path](buck/issued-HOLD.md), [logic supply, GNSS and SD](auxiliary/README.md), [hardware veto and sampled edges](interlock/README.md) and [sensor sequence](design/SEQUENCING.md). Read the **physical shunt** results together with the faster input and switch tests. A passing cycle average can hide a failing microsecond.
3. Review [the common supply and display](case/SOURCE.md), [input protection alternatives](design/INPUT_ALTERNATIVES.md), [thermal response](thermal/README.md) and [housing and insulation](case/README.md). Neither a slow input ramp nor one steady load bounds the actual fuse currents.
4. Compare [the 87 connections by net](checks/open-delta-HOLD.csv), [fresh netlist](checks/native.xml), [plated readback](checks/plated-HOLD.json), [signal integrity](design/SIGNALS.md), [land and mounting decisions](design/MOUNTING.md), [component records](parts.json) and [placement source](placement.json). Re-extract the actual copper after any change.

## Operations and evidence

* [Recorder and display](recorder/README.md) · [Cross-file gap reader](design/FAMILY-LOSS.md) · [Firmware sources](firmware-source/README.md) · [Applications, boot and full readbacks](images/README.md)
* [Operator sequence](operator/SEQUENCE.md) · [Inspection safeguards](inspection/README.md) · [Sensor launch measurements](inspection/LAUNCH.md) · [First-article plan](bench/first-article/README.md) · [16 blocked dispositions](bench/first-article/record.csv)
* [Engineering trials](experiments/README.md) · [Sensor calibration](experiments/CALIBRATION.md) · [Startup and restart](experiments/PAIRED.md) · [Purchasing scenarios](experiments/cost/practical/README.md)
* [Factory review](factory/README.md) · [Two-lot ledger](factory/lots-HOLD.csv) · [Probe and tool access](access/README.md) · [Unsent supplier request](factory/RFQ.md)

JLCPCB would fit 440 surface-mount and 10 through-hole components per unit including C407. Only U401, PA1616D, is fitted by the owner. No other hand installation, customer consignment or out-of-channel factory sourcing is budgeted. A public part number gives no allocation or price guarantee.

The issued PCB SHA-256 is `6336da91507fb06dad61b83387dd0f436b414441b2adaa2e6e4bb6bb765d7328`. Earlier checkpoints and rejected variants are controls. Use only the matched revision and read its **HOLD** dispositions before interpreting a successful replay.
