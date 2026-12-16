# GR86 Rev 2 · B3-E9.5

**Engineering hold.** [Current design and limits](../qualification/E9/REVISION.md) · [Response to the 5bf72ed findings](../qualification/E9/checks/234/ACTIONS.csv) · [Tested commit](https://github.com/tranquilWorks/gr86-cca-telemetry/commit/31010cb03669ad4d192f838290ff232732b82568) · [Verification](../qualification/E9/checks/234/run.txt) · [Host tests](../qualification/E9/checks/host-tests.txt)

E9.5 catches paired calibration errors, preserves chronological GPS endpoints, withdraws delayed voids, checks both display streams per second and times recording through the first successful data sync. It adds sealed failed travelers and supplier allocation checks. The board extends the four outer contact toes with the original stencil apertures. Use the [current images](../qualification/E9/checks/234/images.txt), [schematic](../qualification/E9/E9-schematics.pdf), [assembly and probe drawing](../qualification/E9/E9-visual-review.pdf#page=20) and [capture contract](../qualification/E9/bench/first-article/CAPTURES.md) together.

The 0 dBm profile requires measured ESP plus BLE ≤240 mA and SD ≤180 mA. Under those assumptions [modeled U121](../qualification/E9/checks/234/load.csv) reaches 811.10 mA settled, 855.85 mA with a renewed 816 µF ramp and 890.35 mA in the wider stress case. The earlier 360 mA assumption can still exceed 1 A. Reject charging during writes. Verify actual current, cold restart, thermal behavior, mount, antenna, fixture, USB coupons, screen and receiver on hardware. [Supplier acceptance, allocation and cost](https://github.com/tranquilWorks/gr86-cca-telemetry/issues/52) are outstanding. No orders are authorized.

## Independent E9.5 review at 82e1431

**[Start the next revision here](B3-E9/82e1431/CLOSURE.md).** Copy the [action register](B3-E9/82e1431/ACTIONS.csv) into the successor evidence directory. It separates local tests, supplier responses, bench results and independent disposition for each finding. Keep the board as the comparison baseline and resolve the telemetry, calibration and acceptance issues first.

The [review](B3-E9/82e1431/README.md) includes the measured-data requirements, fixture alternatives and cost constraints for 25 starts twice a year. Run the [baseline replay](B3-E9/82e1431/replay.py) before editing and compare the [recorded output](B3-E9/82e1431/results.txt). The replay intentionally reproduces adverse cases. The temporary GPS and display trials have not been applied to the product.

```sh
python3 rev2/reviews/B3-E9/82e1431/replay.py .
```

## Archived E9.4 handoff

**Engineering hold.** [E9.4 candidate](https://github.com/tranquilWorks/gr86-cca-telemetry/blob/5bf72eda438553f1762a90cd3c196a8eb4dda58b/rev2/qualification/E9/REVISION.md) · [Response to 8820b5a](../qualification/E9/checks/882/ACTIONS.csv) · [Tested commit](https://github.com/tranquilWorks/gr86-cca-telemetry/commit/290ff76cb084faa5dfa21dee832b00ed5a87cc41) · [Verification](../qualification/E9/checks/882/run.txt) · [Regression log](../qualification/E9/checks/host-tests.txt)

The E9.3 PCB and controlled films are unchanged. E9.4 fixes GPS stop handling and withdrawals, lap visibility, displayed sample age and calibration checks. Use the new [logger and display images](../qualification/E9/checks/882/images.txt) with the matching decoder and [first-article instructions](../qualification/E9/bench/first-article/CAPTURES.md). [Schematic](../qualification/E9/E9-schematics.pdf) · [Assembly and film packet](../qualification/E9/E9-visual-review.pdf)

Keep prototype and production orders on hold. The settled write model leaves 4.83 mA to the 930 mA trial ceiling. A full renewed ramp during a write models at 969.91 mA at the specified 816 µF maximum and 1,004.42 mA in the separate 1,432.08 µF stress case. Verify the actual load limits and restart behavior, C206 temperature, finished geometry and stack, tooling, fit, exact supply and cost. No hardware pass, live quote or supplier acceptance is recorded.

## Independent E9.4 review at 5bf72ed

**[Original review instructions](B3-E9/5bf72ed/README.md).** Preserve the passing regressions and the existing PCB while addressing the paired pressure readings, GNSS event order and late withdrawals, per-second display rate, startup evidence, failed travelers and allocation checks. Resolve fixture access, power margin, stack acceptance and cost separately. The display timing and pad changes in the review are disposable experiments.

Run these from the repository root with the unmodified E9.4 qualification files. The [replay results](B3-E9/5bf72ed/results.txt) include intentionally reproduced defects. Add corrected expectations to the successor’s tests. Compare the [power and probe calculations](B3-E9/5bf72ed/margins.txt) and the optional [KiCad clearance trial](B3-E9/5bf72ed/geometry.txt) separately.

```sh
python3 rev2/reviews/B3-E9/5bf72ed/replay.py .
python3 rev2/reviews/B3-E9/5bf72ed/margins.py .
# Optional with KiCad CLI 10.0.8
python3 rev2/reviews/B3-E9/5bf72ed/geometry.py .
```

## Independent E9.3 review at 9a9f76d

**[Findings and remediation instructions](B3-E9/9a9f76d/README.md) for the E9.3 baseline.** The independent review reopens GNSS trip coverage and withdrawals, lap visibility and sample age, calibration bounds, and first-article evidence checks. Preserve the verified U153 correction. Reconcile the power assumptions, manufacturing limits, fixture access and purchasing evidence before any order.

Run the [baseline replay](B3-E9/9a9f76d/replay.py) against a checkout of 9a9f76d. Compare with the [recorded results](B3-E9/9a9f76d/results.txt). A successful replay reproduces the defects on the reviewed version. Add tests for the corrected behavior to the successor and record any pending supplier or physical verification separately.

```sh
python3 rev2/reviews/B3-E9/9a9f76d/replay.py .
```

## Archived handoff after 4add210

**Start with the [complete remediation handoff](B3-E9/4add210/NEXT.md)** and copy its [20-item checklist](B3-E9/4add210/ACTIONS.csv) into the next revision’s evidence directory. The [independent review](B3-E9/4add210/README.md) includes nine [replayable probes](B3-E9/4add210/replay.sh). Preserve the historical baseline and implement the corrected assertions in the successor.

Isolate [U153 pin 7 grounding and CAM verification](B3-E9/4add210/Hardware.md) first. Keep U152 pin 7 on 3V3_ENABLE. Proceed with [power](B3-E9/4add210/Power.md), [station and inspection](B3-E9/4add210/Station.md), [timing and display](B3-E9/4add210/Telemetry.md) and [production](B3-E9/4add210/Production.md) work in parallel. The changes described here are pending. Keep the order on hold.

## December 15 implementation

[Review response and regression results](../qualification/E9/ROUTING-RESPONSE.md) · [Tested revision 36be2d0](https://github.com/tranquilWorks/gr86-cca-telemetry/commit/36be2d0ae61fdfb51c4806e1d069257f1d8d11a1) · [Independent review](B3-E9/GR86_E9_894fe28_Review.md)

The original E9 is the [quotation baseline](../qualification/E9/bench/procurement/RFQ.md). Keep J401 empty for the proposed tests and confirm C206 has settled before reset release. The [0.160 mm routing study](../qualification/E9/bench/outer160/README.md) retains nine land gaps. Keep KiCad 9.0.9 for plots. KiCad 10.0.6 produces three unclassified polygons on each design. Supplier allocation, process approval, cost, fit and measured power and recovery evidence remain outstanding.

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
