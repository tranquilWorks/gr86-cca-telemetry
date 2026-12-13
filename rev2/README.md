# GR86 logger · ASC-R2B

> **ASC-R2D / H2 BASE-3.** Open the [current control schematics](ASC-R2D-BASE-3/drawings/GR86_BASE3_Schematics.pdf) or [native design and verification guide](ASC-R2D-BASE-3/README.md). Use the matching BASE-3 control package for source and assembly evidence. The ASC-R2B material below belongs to an earlier assembly.

The separately versioned [ASC-R2C engineering issue](ASC-R2C/README.md) contains the updated board, firmware, drawings and disposition. The files at this directory level belong to ASC-R2B.

This is the routed 25-board engineering candidate for the 2025 US LHD GR86 Hakone. The marking on the PCB is **GR86 REV2 ASC-R2B**. JLC fits the ESP32-S3-WROOM-1-N8R2, nine through-hole headers, two 1 A fuses and the rest of the 301-position factory population. The owner fits the PA1616D at U401. The four external analog ports, onboard SD, ASC vehicle interface, expansion CAN, RS485, USB and harness H2 retain their prior assignments.

**Engineering quote only.** The marked issue carries Grind2Grid LLC and Kian Bianco. Six of eight new regulator tolerance/load corners exceeded the 4.90–5.10 V engineering window. Probe the pressure sensor and close the display transient-energy and vehicle source budgets before approving a production lot. JLC material allocation, the loaded supply measurements and independent review remain open. The formal assessment returned FAIL. [25-board packet](production/ASC-R2B-25-for-quote.zip) · [Layout, simulations and disposition](production/layout-review.md) · [Formal findings](verification/assurance/summary.json)

| Review item | Files |
| --- | --- |
| Native ECAD | [Project](cad/GR86_Rev1.kicad_pro) · [Board](cad/GR86_Rev1.kicad_pcb) · [Root schematic](cad/GR86_Rev1.kicad_sch) · [5 V sheet](cad/Power_5V.kicad_sch) · [Libraries](cad/libraries) |
| Fabrication and assembly | [Factory Gerbers and drills](manufacturing/Factory-Gerbers-and-drills.zip) · [BOM](manufacturing/BOM.csv) · [Pick and place](manufacturing/CPL.csv) · [IPC-D-356](manufacturing/electrical-test.d356) · [Placement datums](assembly/placement-datums.csv) |
| Drawings | [Schematic](drawings/schematic.pdf) · [Front and rear assembly](drawings/assembly-orientation.pdf) · [Copper](drawings/copper.pdf) · [Mask and paste](drawings/mask-and-paste.pdf) · [Board and selected power components in STEP](drawings/board-and-power-envelopes.step) |
| Mechanical and harness | [1:1 enclosure fit](drawings/enclosure-fit.pdf) · [Mating clearances](drawings/mated-fit.pdf) · [2025 ASC harness H2](assembly/hakone-harness.md) · [Loose-loom continuity](assembly/hakone-continuity.csv) |
| Firmware | [Arduino sources and tests](firmware/firmware-source.tar.gz) · [Merged image](firmware/ASC-H3-merged.bin.zst) · [Build identity](firmware/build-identity.json) · [Rebuild hashes](verification/firmware-rebuild.json) |
| Sourcing and bring-up | [25-unit supply by part](production/stock-25x2-quote.csv) · [Factory instructions](production/assembly-order.md) · [Two/five-unit pilot packet](manufacturing/Rev2-JLC-quote.zip) · [First-article measurements](verification/first-article.csv) |

The exact production BOM pushed at 0ae06e9 has a separately issued ASC-R2 assembly. It uses the synchronous LM5164-Q1 and its own copper. The ASC-R2B catch diode and LM5013-Q1 switching network belong together. Match orders, test results and board serials to the silk, assembly variant and firmware build. The project filenames retain the historical GR86_Rev1 stem for KiCad sheet linkage. [Exact-BOM ASC-R2 source and packet](https://github.com/tranquilWorks/gr86-cca-telemetry/tree/06223d54a8a1090ec3a87c729471597bcbce4661/rev2)

**First article and cost.** Follow the logger → screen → Honeywell → parked vehicle sequence in the [operator guide](assembly/first-article-guide.md). The [service drawing](drawings/service-legend.pdf) identifies both sides and all 40 probe pads. Public material estimates are $3,763.71 for 25 and $6,858.92 for material pooled for two lots including separate setup allowances. [Cost and supplier actions](production/cost-and-supply.md) · [System simulation](verification/system-simulation.json)

## Reproduce

Run `sha256sum -c SHA256SUMS` from this directory. Use a disposable copy for regeneration. KiCad exports contain timestamps. The issued 25-board packet can be reproduced byte-for-byte from its frozen inputs with `python3 tools/production_quote.py --zip /outside/the/checkout/ASC-R2B-25-for-quote.zip`.

Run `bash tools/replay.sh` with KiCad 9.0.9 and its pcbnew Python, ngspice 39.3, Gerbonara 1.5.0, Shapely 2.1.2 and PyMuPDF 1.26.7. Set KICAD_CLI, KICAD_PYTHON, NGSPICE, PDF_LIB or CAM_LIB for nonstandard install locations. Repeat the independent KiCad check with `python3 tools/compare_versions.py /path/to/9.0.9/kicad-cli /path/to/10.0.6/kicad-cli`. For supply and formal assessment replay see the production notes. [Production notes](production/README.md)

For firmware, extract the source archive into an empty directory and run `bash firmware/rev1/check.sh` and `bash firmware/rev1/build.sh`. The pinned toolchain is Arduino CLI 1.3.1, Arduino-ESP32 3.3.6 and vendored NimBLE-Arduino 2.3.6. The shared H3 profile 4 binary retains its original build identity. Compare the resulting application, bootloader, partitions, merged image and ELF to the rebuild hashes.

Rebuild the full electrical screen with `python3 tools/system_sim.py /new/scratch-path verification/system-simulation.json`. The path must not already exist. It retains generated decks and logs. Run `python3 tools/test_measure_excitation.py` for the first-article scope reader. Reproduce the service drawing and probe map using the KiCad pcbnew Python running `tools/service_artwork.py` against the parent 8ecde5a factory-Gerber ZIP. [Parent factory films](https://github.com/tranquilWorks/gr86-cca-telemetry/blob/8ecde5a53bc3b6cc7eb5ff5e92a4ef5a53259aa5/rev2/manufacturing/Factory-Gerbers-and-drills.zip)
