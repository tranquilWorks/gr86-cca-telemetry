# ASC-R2B production review

Use the ASC-R2B 25-board packet and the matched native CAD in this directory's parent. First article, supplier process review and the ACT/APT release gate are open. The proposed cadence is 25 assemblies per lot, two separate lots per year. Each board has 128 top and 173 bottom factory placements plus the owner-installed U401. [Engineering quote packet](ASC-R2B-25-for-quote.zip) · [Engineering disposition](layout-review.md) · [Assembly instructions](assembly-order.md)

The selected variant records all eight affected designators relative to the pre-production ASC-R2 assembly. U101 and U202 are the two selections brought forward from the pushed BOM. ASC-R2B additionally changes U121, L121, R121, R124 and C126, and adds D121. “Native MPN” in the variant register identifies the earlier part and “Footprint” identifies the issued land. The issued native assembly export is byte-identical to BOM-for-quote.csv. [Designator changes](quote-variant.csv) · [BOM](BOM-for-quote.csv)

1. Use the current exact-code stock sheet to request a 25-board source match including losses. Record the matched part, inventory pool, quantity, carrier, lead time and second-lot coverage. Keep unresolved positions on the engineering hold. Earlier lifecycle, distributor and alternate registers under this directory are dated research for the preceding BOM. Use the separate quote-stock sheet for the current build. [Current coverage](stock-25x2-quote.csv) · [Distributor research](distributor-recheck.csv)
2. Review the matched CPL and finished stencil, D121 stripe, U201 thermal windows, rear Q1102 retention, through-hole process and final CAM. The STEP file contains the board and four component envelopes. Check mated cables, access and full assembly clearances on the actual enclosure. [Factory process request](assembly-order.md)
3. Use a current-limited isolated first article, instrument MAIN and the regulator directly, then check fault coordination, thermal behavior, ignition sense, acquisition, recording and app behavior. The Hakone service diagrams identify the factory fuse and shared returns. Verify spare current, loaded voltage and return drop against the H2 schedule. Bind measurements to a serial, H2 loom and firmware hash. [Measurement sheet](../verification/first-article.csv)
4. Complete independent electrical, layout, manufacturing, mechanical, interface and requirements reviews and the supplier process disposition before order approval. [Assurance evidence](../verification/assurance)

## Refresh stock and assurance

From rev2, run the following with the KiCad, Python and firmware toolchains described in the project README. For a new public stock sample, use an empty cache directory.

```sh
python3 tools/catalog.py manufacturing/by-designator.csv /outside/checkout/empty-cache verification/JLC-catalog.json
python3 tools/production_stock.py verification/JLC-catalog.json production/stock-25x2-quote.csv
python3 tools/cost.py
python3 tools/assurance_inputs.py /outside/checkout/r2b-audit /opt/kicad9/bin /opt/kicad10/bin
pcb-assure validate --project /outside/checkout/r2b-audit/inputs
PATH="/opt/kicad10/bin:$PATH" pcb-assure audit --project /outside/checkout/r2b-audit/inputs --out /outside/checkout/r2b-audit/audit
pcb-assure verify-evidence --run /outside/checkout/r2b-audit/audit
python3 tools/replay_ignored_checks.py /outside/checkout/r2b-audit/audit /outside/checkout/r2b-audit/all-rules --kicad-cli /opt/kicad10/bin/kicad-cli
/opt/kicad9/bin/python3.11 tools/check_unnumbered_pads.py /outside/checkout/r2b-audit/audit cad/GR86_Rev1.kicad_pcb
python3 -m zipfile -e manufacturing/Factory-Gerbers-and-drills.zip /outside/checkout/r2b-audit/films
/opt/kicad9/bin/python3.11 tools/check_rule_findings.py . /outside/checkout/r2b-audit/all-rules /outside/checkout/r2b-audit/films manufacturing/by-designator.csv /outside/checkout/r2b-audit/traces.json
```

The two KiCad directories must include their matching pcbnew Python 3.11. Use the pcb-assure 0.2.1 executable. The workflow and the executable have separate pinned revisions. [Layout and procurement workflow](https://github.com/tranquilWorks/pcb-design-assurance/tree/3d8e24b7cb9434468a00b81ee783f7704ae7bccc) · [Assurance engine](https://github.com/tranquilWorks/pcb-design-assurance/tree/34c10d302306e10af7b7a5fe64210d7f07569eec)

To inspect the exact sealed run, use the issued checkout and run `python3 tools/assurance_archive.py unpack /outside/checkout/restored-audit`. Then run `pcb-assure verify-evidence --run /outside/checkout/restored-audit`. The compact archive references identical project files by path and hash. The integrity receipt gives the verified count and root hash for this issue. [Archive](../verification/assurance/sealed-run.tar.xz) · [Integrity receipt](../verification/assurance/integrity.json)
