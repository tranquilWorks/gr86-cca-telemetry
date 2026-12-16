# GR86 Rev 2 · B3-E9.8

**Next local task** — [Persistent repair, verification and push](B3-E9/f450351/PERSISTENT.md). The independent [E9.8 review](B3-E9/f450351/README.md) found seven additional issues in the host decoder and inspection procedures. [Reproduce the baseline](B3-E9/f450351/replay.py) before implementing the fixes. Keep the PCB and embedded images as the quotation baseline. Manufacturing remains on hold.

**All eight E9.7 checks reproduced. E9.8 blocks all 18 additional negative cases and revises the R1403 fixture targets.** Use [engineering commit e1be1ca](https://github.com/tranquilWorks/gr86-cca-telemetry/commit/e1be1ca3493b9b4d774c4eeeaf235d43a8f06111) on `design/asc-r2d-e9`. Independent approval, supplier decisions and physical testing remain open.

[Action register](../qualification/E9/checks/07b/ACTIONS.csv) · [Design decisions](../qualification/E9/REVISION.md) · [Test summary](../qualification/E9/checks/07b/run.txt) · [Reproduce](../qualification/E9/VERIFICATION.md#e98-reproduction) · [Host log](../qualification/E9/checks/host-tests.txt) · [Compare with E9.7](https://github.com/tranquilWorks/gr86-cca-telemetry/compare/07bce86e280f257a67a24dad1c08065069d05033...e1be1ca3493b9b4d774c4eeeaf235d43a8f06111)

Read the [E9.7 handoff](B3-E9/6311d34/CLOSURE.md) with the [baseline admissions](../qualification/E9/checks/07b/before.txt) and [corrected outcomes](../qualification/E9/checks/07b/after.txt). These are deliberate synthetic faults. The 18 outcomes include both purchasing commands.

## Configuration to use

| Item | Current scope |
|---|---|
| PCB and factory data | Unchanged [E9.5 CAD](../qualification/E9/cad/), [schematic](../qualification/E9/E9-schematics.pdf), [assembly](../qualification/E9/assembly/) and controlled KiCad 9 quotation artwork. Keep alternate plots and the wide trial separate. |
| Logger and 28141 BOX | [Two fresh builds per target](../qualification/E9/checks/07b/build.txt) match the E9.6 applications and partitions. Keep the original flash set. |
| Desktop and inspection | Use [E9.8 reconstruction](../qualification/E9/desktop/reconstruct.py), [capture instructions](../qualification/E9/bench/first-article/CAPTURES.md), [lot procedure](../qualification/E9/bench/first-article/ROUTINE.md) and station v4. Use the new template with measured turnarounds, receiver, BLE and charge data. Preserve the actual A07 GR1 recording. |
| Fixture and sourcing | Use the [F98 targets](../qualification/E9/checks/07b/targets.csv) and drawing on [page 20](../qualification/E9/E9-visual-review.pdf#page=20). Keep 356 SMT and 10 manual placements at the factory and U401 with the owner. Retain [issue 52](https://github.com/tranquilWorks/gr86-cca-telemetry/issues/52). |

## Next decisions

1. Independently replay the [current controls](../qualification/E9/checks/07b/) and check the [returned results](../qualification/E9/checks/07b/independent.txt). The [original E9.6 observations](B3-E9/6311d34/README.md) and [replay](B3-E9/6311d34/replay.py) are preserved for comparison. Run the original replay on [dafe4bf](https://github.com/tranquilWorks/gr86-cca-telemetry/commit/dafe4bfeefd77c9059a1248c9c37a1cc0375d435) only.
2. Before a prototype order, review the [unsent RFQ](../qualification/E9/bench/procurement/RFQ.md), stack, films, coupons, tooling and assembly with the supplier. Confirm allocations, complete cost, funding and independent I01 disposition. The two-lot [purchase calendar](../qualification/E9/bench/procurement/README.md#purchase-calendar) and actual approvals remain blank. Historical materials alone exceed the $96 per-start limit.
3. On authorized hardware, prioritize the 12 V cold-start path, automatic recording recovery, current and settling, actual oil service during storage and dash rejoin. Keep the remaining [ITP](../qualification/E9/bench/first-article/ITP.md) and [ATP](../qualification/E9/bench/first-article/ATP.md) tests. The tentative 49.49 mV cold margin and 19.54 µm fixture excess remain modeled. No unit or lot has been approved.
