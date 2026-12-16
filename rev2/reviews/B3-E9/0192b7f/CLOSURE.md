# E9.10 verification record

[Assignment](PERSISTENT.md) · [Findings](README.md) · [E9.9 before repairs](../../../qualification/E9/checks/019/baseline.txt)

Started on `design/asc-r2d-e9` at [5494a44](https://github.com/tranquilWorks/gr86-cca-telemetry/commit/5494a4450293d844e5bd84ce9a42b5263bb07f12). The review compares against [0192b7f](https://github.com/tranquilWorks/gr86-cca-telemetry/commit/0192b7ff40c137b9eee9db5f14eca1620d07cc29). Keep the PCB, F98 coordinates, manufacturing files, embedded product sources and images unchanged. No supplier work, fabrication, flashing, operation, merge or release. I01, A09 and physical evidence stay open.

| Item | Failing input and expected decision | Implementation, controls and status | External evidence |
|---|---|---|---|
| 1 · SD | E9.9 admitted 25 and 40 ms after mount. Reject impossible fsync times and a compiled 5.178020 s recovery. Admit an honest worker and a late first write followed by an eligible sync. | **PASS locally.** [Raw UART, attempt and bus checks](../../../qualification/E9/bench/first-article/sd_start.py) matched the compiled worker. Both early cases and the late worker failed. The 2.078020 s control and a write 1 ms before the eligible sync reached manual review. | Unedited console, calibrated clocks, bus and power, real sync and recovery |
| 2 · Display | Identical public observations hid 1,914 distinct receiver ages. Check them on a separately identified target while retaining the issued run. | **PASS locally.** [Separate issued and bench captures](../../../qualification/E9/bench/first-article/trace/README.md) preserved all 1,914 differences. The issued-only check left internal timing pending. | Real BOX timing, probe effect, clock fit, visibility and expiry |
| 3 · Retest | The same 08:00 review or a new 11:00 review passed for a noon retest. Require fresh qualification and review in order. | **PASS locally.** [Ancestry and evidence digests](../../../qualification/E9/bench/first-article/dispositions.py) blocked both early decisions. Fresh I06 at 12:30 then I07 at 13:00 reached manual review. | Independent custody, qualification and reviewer identity |
| 4 · UTC | A 01:30 UTC acquisition took the prior Phoenix date. Use the UTC acquisition date for station, certificates, phase and review. | **PASS locally.** [UTC tests](../../../qualification/E9/bench/first-article/utc_test.py) matched across both zones. A certificate due at rollover failed at midnight. An active sweep retained its failed I05. | Calibrated UTC reference and real instrument certificates |

## Checkpoints

These entries describe the iterations in order. The [final commands](../../CURRENT.md#reproduce-from-the-repository-root) supersede the development selectors below.

### Baseline

The workspace provided no Git object database and shell Git could not reach GitHub. The GitHub connector fetched all 19 incoming paths. Only the review packet and CURRENT changed. Local scoped Git mirror `10bd67b7feb6f1013725de92c52c6998ac0a323a` includes that change. Both the starting tip and the prior handoff matched all 1,172 E9 blobs and modes and the three adjacent sources. Verified original E9 tree `1152c42a7e91e36e7ef73e9c1c5e97dcd31a3747`.

Ran the [baseline](baseline.py) once with only its archive reference redirected in memory to the matching scoped export `be602b965d1648af509d75031c15ca2abf0d8297`. All 15 packet hashes and 1,171 original engineering hashes held. All six diagnostics matched [replay.txt](replay.txt), including 46 rejections and 18 acceptances for the independent clock controls. The original packet remains immutable. Next reconcile SD UART stamps to the physical cycle, then characterize the dashboard, sequence reviews and test UTC.

### SD checkpoint

Working E9 tree `2726b227f1ca0ede21d4dda5d6d1e66a62dd1a54`. Ran `python3 bench/first-article/test.py --sd`, `--challenge-910` and the original `--challenge`. Recompiled the actual recorder, including its status output and first three GR1 records. The 2.078020 s case entered manual review. The delayed 5.178020 s case and both 25 and 40 ms fabrications were rejected. A first write just 1 ms before an eligible sync qualified. Both the integer tick and measured header boundaries and corrected 5 s and +1 µs controls agreed. The initial short stimulus ended before the phone reply and one draft delay used the wrong time origin. Extending the fixture and using the original F1 crossing isolated the intended decisions. The old successful mounted retry credited sync only 788 ms after mount. Corrected its fixture to 1,008 ms and moved the restored trigger 1 s later to make room for UART readout. The preserved review packet is unchanged. Next build separate receiver characterization and issued-image coverage.

### Display checkpoint

Working E9 tree `065f7ce46a659f9bc9e30ae207241441c253f531`. The issued sketch exposes neither loop entry nor elapsed service. There is no demonstrated nonintrusive measurement of those locals. The bench build stages the same receiver in a temporary tree and stores loop and frame timestamps and the resulting state before post-run USB export. Two separate builds of the final programmable-span observer produced the [same application and ELF hashes](../../../qualification/E9/bench/first-article/trace/profile.json). Only external behavior is attributed to the issued image.

Ran `python3 bench/first-article/test.py --only-box`, `--challenge-910`, the E9.9 challenge and the integrated operator controls. A real C++ sender, receiver, binary producer, PTY host collector, converter and CLI inspector exercised the protocol. The default workload exported 2,166 receiver events with 602 TX anchors. Both 3,564-packet schedules matched the original public digest. All 1,914 internal ages differed by exactly 100 µs. Overflow, clock error, role, image, age-preserving substitution, incorrect glyph, stale display and manual recovery controls failed as intended. The issued-only command left receiver timing pending. The physical observer allowance still needs measurement. Next test whether a later acquisition can inherit either qualification or review.

### Retest checkpoint

Working E9 tree `bef9649a021249bedaf963190f31813483aae84c`. The digest for I06 covers the actual originals, metadata and ordered traveler fields through qualification. I07 also covers the completed I06 attachment and its own row. A09 is a separate decision. A retained measurement must still match its immediately preceding receipt. New work is ordered after prior observations and their recorded precision. Independent custody and identities remain external.

Ran `python3 bench/first-article/test.py --only-review`, `--only-routine`, `--challenge`, `--challenge-910` and the integrated first-article suite. Both sealing and direct inspection rejected the old 08:00 attachment, a newly identified 11:00 decision and a substituted original despite a new outer hash. Noon A01, 12:30 I06 and 13:00 I07 admitted manual review only. Simultaneous and rounded receipts failed, a genuine 1 µs separation at six decimal places passed. The re-signed premature A09 and same-time routine start were rejected. The original failed A01, I03 and late partial controls and three-generation history still held. A first test for a duplicate reviewer also changed a pressure plan identifier. Duplicating the qualification lead instead isolated the intended check. Next bind station, phase and receipt timestamps in UTC and repeat the full matrix.

### UTC checkpoint

Working E9 tree `17218022af2fdceeb8184aca4f297d4de94a6065`. The v5 station pins the start day, saves meter and shutdown instants and aborts on reversal, timeout or crossing midnight. Phase v2 binds both challenge starts and preserves timing after station shutdown. Fresh station and phase receipts must bracket the actual acquisition in step order. The first-article and routine paths use the same UTC reader. The old v4 export is untouched and matches the new compiled sweep on every pre-existing value other than the version.

Ran `python3 station/test.py`, `python3 station/corners.py`, `python3 bench/first-article/utc_test.py` and `--challenge`, plus the full operator suite. UTC and Phoenix host settings returned identical complete records at 01:30Z on December 17. Station, phase identity and the sealed traveler agreed. Due at midnight passed the last microsecond before and failed exactly at and after midnight. Rollover during a reading and at final shutdown left outputs off and preserved I05 failures. Explicit historical replay and fixed simulation dates held. New focused commands use `test.py --only setup|sd|box|review|routine|utc`. Next independently challenge the repaired interfaces, refresh procedures and reports and verify one immutable candidate in both worktrees.

### Report checkpoint

Working E9 tree `77a36c604d8a335d3780e0b076fec006f0d9bb09` before report promotion. Confirmed the scoped worktree still starts at `10bd67b7feb6f1013725de92c52c6998ac0a323a`. The operator templates, procedure tables and trace build guide now follow the repaired interfaces. Three disposable copies independently generated 297 first-article lines, 342 bench lines and 659 host lines with identical overlapping output. The separate protocol comparison retained the nine PPS decisions and all 34 E9.9 challenges. A half-tick worker accepted 999,500 µs and rejected 999,499 µs. Next check parent observer reuse, bus completion relative to the record and recovery after reboot before freezing the candidate.

### Candidate checkpoint

The [first draft](../../../qualification/E9/checks/019/challenge-before.txt) let three additional cases advance. The [new challenge](../../../qualification/E9/checks/019/challenge.txt) retains each input. It now rejects first-data completion before the chained record's timestamp, a clean conversion predating the logger boot and a new display measurement that borrows an ancestor's observer receipt. All other challenge results held. Both operator reports reproduced byte for byte. The 659-line host output changed only in two unittest durations across the last two report generations. The E8 sibling was populated when regenerating the inventory.

Staged 70 E9 paths and checked all filenames, blob IDs and modes. Candidate `7121459b0e850f0a64e41e0f63181e9a38dec870` has E9 tree `df57ad0b23aa43ac29aba136e0addc989c912bec`. Both fresh worktrees verified 1,205 file hashes, the original E9.8 and E9.9 trees and frozen engineering paths before starting their suites. Next compare the two passes and the GitHub engineering tree, then publish the handoff after a fresh branch check.

## Verification on the same candidate

GitHub engineering commit [`b6453ea8239eed36d42f84e810bb4f9b973106d3`](https://github.com/tranquilWorks/gr86-cca-telemetry/commit/b6453ea8239eed36d42f84e810bb4f9b973106d3) and the two local checkouts share E9 tree `df57ad0b23aa43ac29aba136e0addc989c912bec`. The [engineering diff](https://github.com/tranquilWorks/gr86-cca-telemetry/compare/5494a4450293d844e5bd84ce9a42b5263bb07f12...b6453ea8239eed36d42f84e810bb4f9b973106d3) contains 70 paths, all under E9. The next commit is limited to CURRENT, this closure and both pass records.

The shell could not contact GitHub. A local Git mirror covered the required scope. The GitHub connector supplied the branch and original content. The local scoped commit `7121459b0e850f0a64e41e0f63181e9a38dec870` has a different parent history. Checked every one of the 1,206 E9 Git blob IDs and modes plus the three adjacent dependencies against the GitHub engineering commit. Read back all 69 changed text files and the 370,192-byte characterization binary and compared each byte to the local source. GitHub's comparison confirmed the expected parent, all 70 paths, 12,585 additions and 284 deletions. No deletions of files or other path changes. The original 15 review-packet checksums still match.

Use the [full-clone commands](../../CURRENT.md#reproduce-from-the-repository-root) with the GitHub SHA. The scoped mirror used the following commands under a fresh scratch directory. The driver verifies the historical tree IDs before running the unchanged [E9.9 driver](../../../qualification/E9/tools/verify99.sh).

~~~bash
export PYTHONDONTWRITEBYTECODE=1
export E98_REF=3ce1006a55c7fdc565f1c7137ac96fdf99bb9e4b
export E99_REF=be602b965d1648af509d75031c15ca2abf0d8297
engineering=7121459b0e850f0a64e41e0f63181e9a38dec870
e=rev2/qualification/E9
git worktree add --detach "$scratch/passA" "$engineering"
git worktree add --detach "$scratch/passB" "$engineering"
(cd "$scratch/passA/$e" && bash tools/verify910.sh integrated "$scratch/resultA")
(cd "$scratch/passB/$e" && bash tools/verify910.sh challenge "$scratch/resultB")
diff -u "$scratch/resultA/normalized" "$scratch/resultB/normalized"
~~~

[Integrated pass](pass1.txt) and [challenge pass](pass2.txt) both exited successfully with clean checkouts. Both verified 1,205 [manifest entries](../../../qualification/E9/SHA256SUMS) before and after. The original [18 reasons](../../../qualification/E9/checks/07b/after.txt), [nine PPS cases](../../../qualification/E9/checks/f45/pps.txt) and [34 E9.9 outcomes](../../../qualification/E9/checks/f45/challenge.txt) matched exactly. Both repeated [64 independent clock trials](../../../qualification/E9/checks/019/pps.txt) and [67 E9.10 observations](../../../qualification/E9/checks/019/integrated.txt). Pass two also matched the separate [35 challenge observations](../../../qualification/E9/checks/019/challenge.txt), including rejection at both the sealer and inspector followed by a genuine retest with new evidence and fresh decisions.

Each host transcript has 659 lines. The only difference between worktrees was the 45-test duration, 8.174 s and 8.138 s. Compared with the [archived transcript](../../../qualification/E9/checks/host-tests.txt), the 30-test duration was also different. Removing only unittest elapsed times gave the same SHA-256 for all three, `27a72be3f7c241b70cb23d5720c67fd9f63d414c890eb9bd1269076064a3b614`.

## Disposition

All four local repairs are complete. The [action register](../../../qualification/E9/checks/019/ACTIONS.csv) distinguishes local verification from open measurements. No physical run, supplier contact, order, flashing, merge or release took place. No synthetic record authorizes a unit.

Keep I01 open for independent lot review. After authorization the bench team still needs real power, card and UART captures, BOX identity and readback, clock and perturbation measurements, optical response under load, current limits and station references. Confirm the signatures, custody and actual measurements through [ITP](../../../qualification/E9/bench/first-article/ITP.md) and [ATP](../../../qualification/E9/bench/first-article/ATP.md). A09 stays separate and open. The owner decides when to proceed.
