# GR86 Rev 2 • B3-E9.12

**Ready for human engineering review. Keep purchasing, fabrication and vehicle use on hold.** The [E9.12 candidate](../qualification/E912/README.md) is on `design/asc-r2d-e912-bom`. Its [engineering commit](https://github.com/tranquilWorks/gr86-cca-telemetry/commit/b6e9ac530c073067a3dee8e9c0df5f4e54c2a35c) contains the new product directory. The following commit adds this index and the review record. Use the product files together.

[17 December offers](B3-E9/3e4f6ba/jlc/offers/README.md) · [Closure and receipts](B3-E9/3e4f6ba/E912/CLOSURE.md) · [Independent readback](B3-E9/3e4f6ba/E912/READBACK.md) · [How to reproduce](../qualification/E912/VERIFICATION.md) · [Previous E9.11 index](https://github.com/tranquilWorks/gr86-cca-telemetry/blob/09695a99caf568877d6b26acf7d9ded55ee1a14d/rev2/reviews/CURRENT.md)

## Focused follow-up

[Run the E9.13 persistent assignment](B3-E9/918be7e/PERSISTENT.md) on `design/asc-r2d-e913-finalize`. The 90-minute limit applies to this follow-up only. E9.12 remains the review baseline and both orders remain on hold.

## Review first

1. Compare [21 schematics](../qualification/E912/E912-schematics.pdf), the [22-page assembly and routing guide](../qualification/E912/E912-visual-review.pdf), [sheet overlays](../qualification/E912/checks/review/schematic-overlays.pdf) and [copper differences](../qualification/E912/checks/review/copper-and-films.pdf). Download the [offline locator](../qualification/E912/checks/review/locator.html) to search all 420 references. The bottom view is mirrored. Use the [native project](../qualification/E912/cad/) for dimensions.
2. Read the [design limits](../qualification/E912/REVISION.md) and [limiting results](../qualification/E912/checks/limits.md). C127 and C128 retain TDK CGA6M1X7S1A336M200AC, C3833292. Their new lands have 2.08 mm gap, 1.08 mm length and 2.30 mm width. Verify the new 5 V sense branch at L121.2 as well as TP122. Never power a board before confirming R122 and R123.
3. Check [all 29 proposed placements](B3-E9/3e4f6ba/E912/CLOSURE.md#offer-decisions) and [related changes](../qualification/E912/checks/related.csv). Fourteen placements use the offer as proposed. Fifteen changed during engineering. All ten protected incumbents remain. Both software images and the sealed E9.11 control remain unchanged.
4. Follow the [purchasing review](../qualification/E912/sourcing/README.md). Use JLCPCB only for factory parts. Prefer [366 factory placements](../qualification/E912/assembly/CPL.csv) and owner-installed [U401](../qualification/E912/assembly/owner.csv). C407 may move to the owner only after a documented, approved supply, assembly or shipping exception. Keep 356 SMT sites and the nine top through-hole sites at the factory. No third owner item, consignment or planned production repair.

## What passed locally

Both clean runs on product tree `9a0c5783ab2cbd8fff2ad932e291db378d6af21d` rebuilt the same 330 machine outputs. [Integrated receipt](B3-E9/3e4f6ba/E912/verification/integrated.json) · [Challenge receipt](B3-E9/3e4f6ba/E912/verification/challenge.json) · [Comparison](B3-E9/3e4f6ba/E912/verification/comparison.txt) · [Additional regulator run](B3-E9/3e4f6ba/E912/extra.json).

KiCad 9 and 10 reported zero DRC violations and zero unconnected pads. Both film reconstructions have 279 nets and no opens or shorts. Review the [U153 PG exclusion](../qualification/E912/checks/all-erc.json), [ignored categories](../qualification/E912/checks/drc10.txt) and separate manufacturing checks. The assurance selection was tested in plan mode. Native review files came from the KiCad runs.

## What remains open

* **Supply and cost.** Obtain exact suffix confirmations, seven outstanding JLCPCB part IDs, loss and allocation terms for two lots of 25 six months apart. The mixed-date partial material estimate is $97.41 per start before 60 factory lines, PA1616D and 13 services. The illustrative $150 retail case allows $96 per start for the entire build. Obtain complete pricing and funding before an order.
* **Build approval.** Require a signed compensated six-layer 2 oz / 1 oz stack and 81–99 Ω USB results, process and stencil acceptance, actual enclosure and fixture checks, C407 charge-duty and shipment approval, and independent I01 disposition. Keep [issue 52](https://github.com/tranquilWorks/gr86-cca-telemetry/issues/52) open. The stricter E9.12 owner limit above supersedes the earlier three-position allowance.
* **Hardware.** Follow the [ITP](../qualification/E912/bench/first-article/ITP.md) and [ATP](../qualification/E912/bench/first-article/ATP.md) only after authorization. Prioritize protection, thermal and current limits, 5 V ripple, sequencing, U1401 stability, paired calibration, GNSS cold starts, recording, the installed harness and display. A precharged crank result gives no 30-minute retention guarantee. All [physical rows](../qualification/E912/bench/first-article/record.csv) remain blocked. No supplier approval, allocation, order or qualification is recorded.
