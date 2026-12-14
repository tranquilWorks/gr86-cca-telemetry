# GR86 Rev 2 | Release blockers

**HOLD both the first article and the 25-board order.** This is a review candidate. It fixes the exposed drill geometry, assembly print clipping and the demonstrated station false accepts. The 5 V design still fails electrical screening. The brownout change is a separate schematic prototype. No physical test, supplier agreement, procurement or human approval is represented here.

The baseline is the E1 drawing revision of ASC-R2D BASE-3 at ce1834ecd88f3e2347ed5982f8ff7b13d6ebae1a, with original PCB hash 0d8e5f67… . The [routed board](cad/GR86_Rev1.kicad_pcb) has SHA-256 c0e5a642e8527b3f0056b8131650be6db397007b44517dee3f27afeeb771423f. It retains the control BOM, CPL and profile-6 firmware. No power trial is fitted to that board.

| ID | Work completed | Outstanding evidence or change |
| --- | --- | --- |
| A01 | Moved six open vias, removed the seventh and moved the J201 near miss. [All bore gaps](evidence/webs.csv) are at least 0.100 mm nominal. ERC, DRC, parity, drill matching and film connectivity are clean. | Fabricator registration budget, solder inspection, SW branch current and noise with the single remaining via. |
| A02 | Replaced both cropped drawings. [Front](cam/drawings/assembly-top.pdf) and [rear](cam/drawings/assembly-bottom.pdf) cover 315 factory parts, U401 and 47 DNP sites. Both pages per side rasterized. | CM visual review, 1:1 print scale and package facing. |
| A03 | Reconciled 134 material lines and prepared [ten special requests](forms/exceptions.csv). | Written exact-part allocation, loss, lead time and price for the chosen build. Nothing reserved. |
| A04 | Split 307 machine and eight manual positions. Checked all original contact coordinates. | Machine library transforms and [orientation return](forms/orientation.csv) with both-side preview and signed keying checks. |
| D01 | [First-article form](forms/article.csv) and tested [return validator](tools/gate.py). Blank evidence correctly blocks approval. | All 35 physical checks remain untested. Keep signed raw evidence for the correct serial, loom, firmware and board. |
| P01 | [Separate restart schematic](prototype/P01.pdf) passes ERC and the intended netlist comparison. Scaled feedback passed 24 recovery profiles and 146 follow-ups including the two solver retries. | Validate threshold, leakage and gate drive, qualify actual parts, route the accepted circuit and test on a physical H2 harness. |
| P02 | Unified timing and voltage decisions. The [corrected run](evidence/full-common.csv) rejects 335 of 13,632 positive cases. All 32 negative controls rejected. Four of 720 combinations cleared the small screen and all four failed additional cases. | A new power solution with robust rail and switching margins is still required. No BOM substitution was promoted. |
| P03 | The [packaged station](H2-station-review.zip) passed 48 host unit tests and the service exercise. The clean capture passed and [nine bad captures](evidence/mutations.csv) were rejected. | Correlate actual pin timing, discharge, mount, header, resumed recording and prior-card integrity on hardware. |

## Review path

1. Start with [power results](Power.md). Resolve P01 and P02 before committing a new layout or placing an order.
2. Use [manufacturing review](Manufacturing.md) for placement, sourcing and return forms. Treat cam/factory as inspection data. Do not send it to production. Rebuild after the next design change.
3. See [replay instructions](Replay.md), [verification results](evidence/verification.txt), [unfilled gates](evidence/hold.json) and [file hashes](SHA256SUMS). The station ZIP has its own integrity manifest.

This packet covers the eight release blockers. It does not dispose of lower-priority items in the earlier board audit. The original files remain separate.

