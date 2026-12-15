# GR86 Rev 2 · B3-E9

**B3-E9 is on engineering hold. Do not order.** See the [review response, power limits and regression evidence](../qualification/E9/REWORK.md). Review the [candidate](../qualification/E9/README.md), [schematic](../qualification/E9/E9-schematics.pdf), [assembly and copper views](../qualification/E9/E9-visual-review.pdf) and [verification matrix](../qualification/E9/VERIFICATION.md). The routed GNSS reservoir misses the first-crank target. Supplier approvals, thermal limits and physical qualification remain open.

## Next revision after `894fe28`

Start with the [independent routing review and remediation instructions](B3-E9/GR86_E9_894fe28_Review.md). The [0.160 mm trial](../qualification/E9/bench/outer160/README.md) clears the routing violations. Its expected exit code is 2 for nine remaining pad gaps. Keep the original E9 as the [quotation baseline](../qualification/E9/bench/procurement/RFQ.md).

- **Hardware.** Evaluate JLC061621-7628B alongside the requested stack. Confirm finished copper, tolerances, U1301 and U1401 land and mask rules, and both USB cross-sections before committing a reroute. Keep trial plots out of fabrication. Check the KiCad refill discrepancy before changing export tools.
- **Work that can proceed now.** Exercise the full `CAL REF` command through reboot, align GNSS to validated solution time, flag disputed session gaps and clear stale lap deltas. Include the antenna and C206 charging in the startup budget. A crank reset is acceptable if the logger and display recover automatically and the log preserves the dropout.
- **Return with the revision.** Identify the tested commit, include before/after regression results and list supplier, mechanical and bench decisions still pending. Preserve the engineering hold until those decisions are supported by evidence.

## Earlier E9 baseline

**Independent review of E9 at `454fa06`** — Read the [findings and repair handoff](B3-E9/README.md) and run the [five additional checks](B3-E9/reproduce.py) against the baseline before changing it. Compare [expected results](B3-E9/evidence/probes.txt). The first-article order remains on hold pending the power budget, supplier review and mechanical fit checks.

---

## Earlier B3-E8 handoff

**Engineering hold. Do not order.** Start with the [E8 design and verification notes](../qualification/E8/README.md) and [21-sheet schematic preview](../GR86-B3-E8-schematic-preview.pdf). The [KiCad project](../qualification/E8/cad/GR86_Rev1.kicad_pro) and [engineering archive](../GR86-B3-E8-engineering-HOLD.zip) contain the six-layer candidate. The E6 purchase files and station identity apply only to E6.

**Next revision** — Start with [the complete engineering handoff](B3-E8-next-agent.md). Carry forward the four open production items and use the new [powered RS485, GNSS retention and CAN requirements](B3-E8-successor-hardware.md) and [firmware, post-processing and acceptance plan](B3-E8-successor-telemetry.md). These describe the successor. E8 hardware and binaries are unchanged.

## Historical B3-E6 · H2 follow-up

**Hold for evidence.** The [follow-up](ASC-R2D-B3-E6-follow-up/Review.md) reviewed all [51 original findings](ASC-R2D-B3-E6-follow-up/assessment.csv). The D05 drawing review is complete. **50 findings remain open** across 28 partial, 14 bench and 8 supplier items. The original fabrication files are unchanged.

[Combined review ZIP](GR86-Rev2-B3-E6-51-review-HOLD.zip) · [Service and polarity sheets](ASC-R2D-B3-E6-follow-up/results/Service-insert.pdf) · [Timing limits](ASC-R2D-B3-E6-follow-up/Voltage.md) · [Return paths](ASC-R2D-B3-E6-follow-up/results/return-review.csv) · [Outstanding evidence](ASC-R2D-B3-E6-follow-up/returns/evidence.csv)

Combined ZIP SHA-256 is `ae83ec548008e9fd42592cf79135d25438982d3976346f10750e2ff8de88b775`.

## Original E6 snapshot

**Do not order.** E6 resolves the 4,734 previous 5 V model failures. All 13,632 required cases and 2,132 timing checks pass. The tightest guarded upper margin is 4.6 mV. In a separate thermal sensitivity, nine cases at 105 °C ambient exceeded the U121 junction limit. Confirm the mounting environment, actual losses and current limiting before accepting this design.

The original E6 snapshot includes the [engineering review](ASC-R2D-B3-E6-engineering/README.md), [power summary](ASC-R2D-B3-E6-engineering/Power-review.pdf) and [51 findings before follow-up](ASC-R2D-B3-E6-engineering/review/open-actions.csv). The [59-row audit](ASC-R2D-B3-E6-engineering/Findings.md) originally covered 8 fixed, 29 partial, 14 bench and 8 supplier items. The earlier P0 evidence is tracked separately in the engineering review.

The [E6 archive](GR86-Rev2-B3-E6-HOLD.zip) includes [CAD](ASC-R2D-B3-E6-engineering/cad/GR86_Rev1.kicad_pro), [manufacturing files](ASC-R2D-B3-E6-engineering/Manufacturing.md), [service maps](ASC-R2D-B3-E6-engineering/qualification/Service.pdf), [first-article instructions](ASC-R2D-B3-E6-engineering/First-article.md), [firmware identity](ASC-R2D-B3-E6-engineering/service/control-identity.json) and [verification](ASC-R2D-B3-E6-engineering/evidence/verification.txt). A clean extraction passed the packet checks. Earlier packets remain archival.

Archive SHA-256 is `141fb3e347ee7da0bd5509b25baf430e02ce47a566b27fffe7d58802bd96057b`.
