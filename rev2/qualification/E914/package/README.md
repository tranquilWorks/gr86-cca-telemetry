# HOLD • GR86 Rev 2 • 25 starts • engineering review only

**Do not order or upload this archive.** U121 current margin, supplier acceptance and independent approval remain open. This E9.14 review uses the existing E9.13 board, including L121 7443551600. No experimental winding is approved. Use one controlled copy for each of two lots six months apart. Revalidate every quote and signoff before reuse.

Source [66abbcd00f33f77388e4cd3d2705429298e5a52f](https://github.com/tranquilWorks/gr86-cca-telemetry/tree/66abbcd00f33f77388e4cd3d2705429298e5a52f/rev2/qualification/E913) • tree `c86669ae021b219a9b6e173f3a81fd9aea3e728e` • native PCB SHA-256 `4ccea7685a29d970b7bd8790f4d8f46f35624d0ebdffa6034cc4f5894863bb6d`. Check [MANIFEST.json](MANIFEST.json) against all other files after extraction.

## Review in order

1. Read the [21 schematic sheets](review/E913-HOLD-schematics.pdf) and [24 visual pages](review/E913-HOLD-visual-review.pdf). Pages 1–4 cover both assemblies and component locations, 5–18 the details, 19–24 copper, mask, paste and legends. Zoom the [top](review/Top-CPL-HOLD.svg) and [mirrored underside](review/Bottom-CPL-HOLD.svg) overlays. Open locally to hover or search by reference. The cross is the footprint datum. The ring marks the indexed contact. The colored outline is a courtyard. Check library reel zero and actual centroid independently. Use the [40 test points](review/probes.csv) for fixture review.
2. Check the [unsent process and sourcing questions](RFQ.md), [manufacturing settings](#order-settings) and [signoff list](SIGNOFF.md). The complete purchase population is 366 factory positions, including ten manual parts. Only [U401](factory/owner-HOLD.csv) is owner-installed. The populated logger uses 155 top and 212 rear positions. The BOX display, cables, media, fixture and housing are outside these PCB placements.
3. Compare each [factory landmark](factory/contact-landmarks-HOLD.csv) with the proposed vendor import. Factory coordinates use absolute mm, X right and Y up, including negative values, same datum for both sides. The native KiCad Y in the joint and probe lists has the opposite sign. Never mirror the numeric rear data again. Require overlays for both faces and resolve any rotations or library offset with an approved mapping.

## Order settings

| Purpose | Controlled files and intended use after a future release |
|---|---|
| PCB | [Gerber and NC](fabrication/E913-Gerber-NC-HOLD.zip) only. Single routed outline, six copper layers, two each mask, paste and legend, separate PTH and NPTH. Confirm 15 files against [hashes](review/film-hashes.csv). No rescaling or origin shift. |
| All factory components | [BOM](factory/BOM-HOLD.csv) and [CPL](factory/CPL-HOLD.csv) cover all 366. They are the matching and quotation authority. Require written handling of the manual positions before any import. Retain leading zeroes, exact suffix and text fields. |
| Machine setup | [SMT BOM](machine/BOM-SMT-HOLD.csv) and [SMT CPL](machine/CPL-SMT-HOLD.csv) contain 356 placements only. Same population, filtered for the machine. Never import both pairs or combine a full BOM with a filtered CPL. A split import requires written confirmation of all remaining factory procurement and work. |
| Factory rider | [52 plated joints](factory/manual-joints-HOLD.csv) per board, 1,300 per lot. Ten manual placements plus the four J1201 ground stakes on one SMT component. Identify each stake by its coordinates. Keep these jobs at JLCPCB. |
| Process | Quote standard professional double-sided assembly with controlled impedance, 1.60 mm target, 70/35/35/35/35/70 µm finished copper, filled and capped specified vias, compensated plated slots, electrical test, SPI, AOI and X-ray. Require signed material, finish, mask, legend, foil, panel, fiducial, tooling and separation details. No automatic process substitutions. |

The CSV names do not authorize a manufacturing choice. Keep the review documents, placement aids and manual data out of machine feeds. No substitute list, diagnostic board, other owner split, programming images or trial parts are included.
