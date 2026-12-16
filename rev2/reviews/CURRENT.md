# GR86 Rev 2 · B3-E9.7

**All eight pre-hardware corrections passed local checks. Independent review, supplier confirmation and physical acceptance remain open.** Use [engineering commit 964c92c](https://github.com/tranquilWorks/gr86-cca-telemetry/commit/964c92ccaac0d779dcd73c13ef16d42d6884d245) on `design/asc-r2d-e9`. Start with the [eight checks and closure criteria](B3-E9/6311d34/CLOSURE.md).

[Action register](../qualification/E9/checks/631/ACTIONS.csv) · [Design decisions](../qualification/E9/REVISION.md) · [Test summary](../qualification/E9/checks/631/run.txt) · [Reproduce](../qualification/E9/VERIFICATION.md#e97-reproduction) · [Host log](../qualification/E9/checks/host-tests.txt) · [Compare with 6311d34](https://github.com/tranquilWorks/gr86-cca-telemetry/compare/6311d344da386272392efb4046358f2cb6e07169...964c92ccaac0d779dcd73c13ef16d42d6884d245)

## Configuration to use

| Item | Current scope |
|---|---|
| PCB and factory data | Unchanged [E9.5 CAD](../qualification/E9/cad/), [schematic](../qualification/E9/E9-schematics.pdf), [assembly](../qualification/E9/assembly/) and controlled KiCad 9 quotation artwork. Keep alternate plots and the wide trial separate. |
| Logger and 28141 BOX | Same [E9.6 images](../qualification/E9/checks/82e/images.txt) and firmware sources. No target code or hardware changes. Existing identities checked without a fresh target rebuild. |
| Desktop and inspection | Use [E9.7 reconstruction](../qualification/E9/desktop/reconstruct.py), [capture instructions](../qualification/E9/bench/first-article/CAPTURES.md), [lot procedure](../qualification/E9/bench/first-article/ROUTINE.md) and station v4. A07 needs the actual GR1 pressure recording. |
| Fixture and sourcing | Use the F96 drawing on [page 20](../qualification/E9/E9-visual-review.pdf#page=20). Keep 356 SMT and 10 manual placements at the factory and U401 with the owner. Retain [issue 52](https://github.com/tranquilWorks/gr86-cca-telemetry/issues/52). |

## Next decisions

1. Independently replay the [current controls](../qualification/E9/checks/631/) and check the [returned results](../qualification/E9/checks/631/independent.txt). The [original E9.6 observations](B3-E9/6311d34/README.md) and [replay](B3-E9/6311d34/replay.py) are preserved for comparison. Run the original replay on [dafe4bf](https://github.com/tranquilWorks/gr86-cca-telemetry/commit/dafe4bfeefd77c9059a1248c9c37a1cc0375d435) only.
2. Before a prototype order, review the [unsent RFQ](../qualification/E9/bench/procurement/RFQ.md), stack, films, coupons, tooling and assembly with the supplier. Confirm allocations, complete cost, funding and independent I01 disposition. The two-lot [purchase calendar](../qualification/E9/bench/procurement/README.md#purchase-calendar) and actual approvals remain blank. Historical materials alone exceed the $96 per-start limit.
3. On authorized hardware, prioritize the 12 V cold-start path, automatic recording recovery, current and settling, actual oil service during storage and dash rejoin. Keep the remaining [ITP](../qualification/E9/bench/first-article/ITP.md) and [ATP](../qualification/E9/bench/first-article/ATP.md) tests. The tentative 49.49 mV cold margin and 7.54 µm fixture excess remain modeled. No unit or lot has been approved.
