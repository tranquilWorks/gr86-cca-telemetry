# GR86 R2D B3-E4 | Release review

**Hold orders.** [Read the 59 findings](Findings.md) and [engineering notes](Engineering.md) first. Four specific defects are fixed, 32 findings are partially addressed, one requires layout work, 14 require bench work and eight await supplier data. The eight earlier blocker checks still pass in software. All 35 physical checks and six approvals remain open.

[Compare E3 and E4](review/Changes.pdf) · [See all measured changes](review/delta.csv) · [Review rejected inputs](evidence/faults.csv)

Twelve placements changed and 18 capacitor labels were corrected. No fitted part, firmware binary or pin assignment changed. The power replay matched all 13,664 rows of the baseline including deliberate faults. Seven of 105 additional timing trials missed the ripple guard. Review the [individual cycles](review/cycle-minima.csv), USB entry layout, sensor recovery and Hachi threshold before signoff.

[Oil input before and after](review/Oil-entry.pdf) · [Board locator](review/Locator.pdf) · [Current CAM](cam/factory/) · [BOM](evidence/BOM.csv) · [Placement](evidence/CPL.csv) · [Firmware source](firmware-source/) · [Profile 6, H2 rebuild](review/rebuild.json) · [Findings CSV](review/findings.csv)

Start with the [one-page power comparison](Power-review.pdf) and [verification log](evidence/verification.txt). Review the [assembly changes](evidence/assembly-changes.csv). The new rear legend is **GR86 R2D B3-E4**. Use [this project](cad/GR86_Rev1.kicad_pro) and its [schematic](cam/drawings/schematic.pdf). The inherited filename does not identify the revision. The [identity record](service/control-identity.json) binds PCB, netlist, CAM, BOM, CPL and firmware.

| Blocker | Engineering result | Remaining release evidence |
|---|---|---|
| P01 | Routed independent UV and OV ladders and gate feedback. Reduced C102 to 4.7 nF after reproducing a late stop. All 24 recovery and 255 threshold runs passed. | Confirm the intended restart range, inrush, gate stress, leakage, clean shutdown and card recovery on the H2 loom. |
| P02 | Changed the timing, ripple, divider and damped output branches. All 13,632 required switching runs passed. All 32 deliberate faults were rejected. | Measure rail, SW, FB, ripple, branch currents and thermal headroom under uncertainty. Check both branches are fitted. |
| P03 | Enforced the new board marking. 54 host tests, the service exercise and all capture controls passed. | Correlate real reset timing, storage recovery and prior-card records. |
| A01 | All 1,560 via-face checks passed nominally. Zero reported DRC, ERC, unconnected or parity findings. Plotted copper and drills matched the electrical test data. | Obtain fabrication tolerances and inspect joints. Verify the single SW via under load. |
| A02 | Regenerated [top](cam/drawings/assembly-top.pdf) and [bottom](cam/drawings/assembly-bottom.pdf) prints and checked all 368 locations. | Confirm physical print scale, polarity and package facing. |
| A03 | Reconciled [137 material lines](forms/material.csv), including [18 priority requests](forms/exceptions.csv). | Obtain exact allocations, prices, loss and lead time. The $100–150 selling-price goal remains unverified. |
| A04 | Bound 312 machine and eight manual placements to the final board and all 933 paste apertures. | Obtain actual machine transforms, both-side previews and keying approval. |
| D01 | Prepared the [physical traveler](forms/article.csv), identity checks and [evidence validator](tools/gate.py). | All 35 physical checks remain untested. Six approvals remain unsigned. |

[Power methods](Power.md) · [Manufacturing handoff](Manufacturing.md) · [Bench instructions](First-article.md) · [Replay](Replay.md) · [Open evidence](evidence/hold.json) · [Hashes](SHA256SUMS)

B3-E4 supersedes B3-E3 for engineering review. All previous packets are historical. The eight rows above summarize cumulative changes since the audit. Prior and reference inputs are for comparison only. Use the E4 forms and identity together. No authorization to order, build or qualify a vehicle is included.
