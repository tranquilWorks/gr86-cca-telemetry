# GR86 Rev 2 • B3-E9.13

**Engineering HOLD. No purchasing, fabrication or vehicle use.** The [current candidate](../qualification/E913/README.md) on `design/asc-r2d-e913-finalize` resolves the two placement findings and incorporates five dated JLCPCB identities. [U121 current limiting](../qualification/E913/checks/power/README.md) remains an engineering blocker at a credible permitted write corner. No change to rated load, operating limits or firmware was assumed.

[Decisions and evidence](B3-E9/918be7e/RESULTS.md) · [Assignment](B3-E9/918be7e/PERSISTENT.md) · [Commands and timings](B3-E9/918be7e/jobs.csv) · [Offline check](B3-E9/918be7e/verify_focus.py)

1. Inspect the [J701 and D501 return path](../qualification/E913/checks/placement/D501-HOLD.png) and [C532 clearance](../qualification/E913/checks/placement/C532-HOLD.png) on both faces. The [controlled plots](../qualification/E913/checks/plots-HOLD.zip) are for engineering inspection only.
2. Review [current-limit counts separately from voltage](../qualification/E913/checks/power/operating-mode.csv). The [time-step challenge](../qualification/E913/checks/power/edge-resolution.csv) shows repeated clipping at nominal on-time with the specified minimum threshold. Keep the 0–60 °C prototype operation and storage restriction and accepted crank interruption with automatic recovery and a timestamp gap.
3. Use the [E9.13 sourcing review](../qualification/E913/sourcing/README.md) with matching files. Prefer 366 factory placements and U401 by owner. Only a documented C407 exception permits 365 plus U401 and C407. Live confirmations, R155 and C407 intake, assembly, stack, cost, physical qualification and [issue 52](https://github.com/tranquilWorks/gr86-cca-telemetry/issues/52) remain open.

The E9.13 product tree is `c86669ae021b219a9b6e173f3a81fd9aea3e728e`. The [manifest](../qualification/E913/SHA256SUMS) includes the reviewed CAD and evidence. This focused pass defers the integrated/challenge pair, broad grids and full container build to the next qualification decision.

## Sealed E9.12 reference

[Previous index at 918be7e](https://github.com/tranquilWorks/gr86-cca-telemetry/blob/918be7e1f5ac8ee170505450d1de78477e2ad38a/rev2/reviews/CURRENT.md) · [E9.12 product](../qualification/E912/README.md) · [17 December offers](B3-E9/3e4f6ba/jlc/offers/README.md) · [Receipts](B3-E9/3e4f6ba/E912/CLOSURE.md) · [Readback](B3-E9/3e4f6ba/E912/READBACK.md) · [Prior ITP](../qualification/E912/bench/first-article/ITP.md) · [Prior ATP](../qualification/E912/bench/first-article/ATP.md)

The previous drawings and two 27-job runs apply to E9.12 only. Use [E9.13 native CAD](../qualification/E913/cad/GR86_Rev1.kicad_pro) and the [change ledger](B3-E9/918be7e/changes.csv) for this review.
