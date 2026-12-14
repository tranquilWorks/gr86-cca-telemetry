# GR86 R2D B3-E2 | Release review

**Hold the first article and production orders.** The revised board passes the defined software checks. The smallest modeled rail margin was 1.74 mV before the measurement allowance. No prototype measurements, written material allocations or assembly-house approvals are included.

Start with the [one-page power comparison](Power-review.pdf) and [verification log](evidence/verification.txt). Review the [assembly changes](evidence/assembly-changes.csv). The new rear legend is **GR86 R2D B3-E2**. Use [this project](cad/GR86_Rev1.kicad_pro) and its [schematic](cam/drawings/schematic.pdf). The inherited filename does not identify the revision. The [identity record](service/control-identity.json) binds PCB, netlist, CAM, BOM, CPL and firmware.

| Blocker | Engineering result | Remaining release evidence |
|---|---|---|
| P01 | Routed independent UV and OV ladders and gate feedback. Reduced C102 to 4.7 nF after reproducing a late stop. All 24 recovery and 255 threshold runs passed. | Confirm the intended restart range, inrush, gate stress, leakage, clean shutdown and card recovery on the H2 loom. |
| P02 | Changed the timing, ripple, divider and damped output branches. All 13,632 required switching runs passed. All 32 deliberate faults were rejected. | Measure rail, SW, FB, ripple, branch currents and thermal headroom under uncertainty. Check both branches are fitted. |
| P03 | Enforced the new board marking. 49 host tests, the service exercise and all capture controls passed. | Correlate real reset timing, storage recovery and prior-card records. |
| A01 | All 1,498 via-face checks passed nominally. Zero reported DRC, ERC, unconnected or parity findings. Plotted copper and drills matched the electrical test data. | Obtain fabrication tolerances and inspect joints. Verify the single SW via under load. |
| A02 | Regenerated [top](cam/drawings/assembly-top.pdf) and [bottom](cam/drawings/assembly-bottom.pdf) prints and checked all 368 locations. | Confirm physical print scale, polarity and package facing. |
| A03 | Reconciled [137 material lines](forms/material.csv), including [18 priority requests](forms/exceptions.csv). | Obtain exact allocations, prices, loss and lead time. The $100–150 selling-price goal remains unverified. |
| A04 | Bound 312 machine and eight manual placements to the final board and all 933 paste apertures. | Obtain actual machine transforms, both-side previews and keying approval. |
| D01 | Prepared the [physical traveler](forms/article.csv), identity checks and [evidence validator](tools/gate.py). | All 35 physical checks remain untested. Six approvals remain unsigned. |

[Power methods](Power.md) · [Manufacturing handoff](Manufacturing.md) · [Bench instructions](First-article.md) · [Replay](Replay.md) · [Open evidence](evidence/hold.json) · [Hashes](SHA256SUMS)

This package supersedes the previous **review** for the eight release blockers. It does not approve production, represent a vehicle qualification or clear the other two audit categories. Files under reference preserve earlier inputs. Use only the current forms and evidence for B3-E2.
