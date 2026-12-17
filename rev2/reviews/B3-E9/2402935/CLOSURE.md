# GR86 Rev 2 · E9.11 closure record

[Assignment](PERSISTENT.md) · [Review](README.md) · [Original replay](baseline.txt)

Started on `design/asc-r2d-e9` at [87c650df1f93b2881ce53517139fdc7e490db8cb](https://github.com/tranquilWorks/gr86-cca-telemetry/commit/87c650df1f93b2881ce53517139fdc7e490db8cb). The base is [E9.10](https://github.com/tranquilWorks/gr86-cca-telemetry/commit/2402935af858844291e6a80098c7eb924db0ef34). This run covers dashboard presentation and both BOX builds, inspection and evidence, SD backoff accounting and deterministic verification. Keep the PCB, logger, partitions, desktop decoder, F98 coordinates and manufacturing configuration frozen.

| Finding | Reproduced failure | Required correction | Local status |
|---|---|---|---|
| Pressure expiry | Numeric at 249 ms, STALE at 279 ms | Clear numeric and LOW with a full optical timing budget, then verify the loaded rate and both builds | PASS locally |
| Power modes | The same timing accepted STALE and rejected DARK regardless of supply | Verify powered loss, extinguished BOX and retained BOX separately at both interruption phases | PASS locally |
| SD backoff | Canceled retry with count one rejected, false zero admitted | Independently reconstruct retry entry, clock selection, target errno and recovery | PASS locally |
| Reproduction | Redirected default output differed from the recorded text | Require strict full logs from both clean shell settings and test deliberate corruption | PASS locally |

Issue 52, I01, A09, physical measurements, procurement and release stay open. No supplier work, order, flashing, hardware operation, merge or signoff.

## Checkpoints

### Start and pinned replay

Shell Git could not resolve GitHub and the workspace lacked a writable object database. The GitHub connector confirmed a single new commit after 2402935, the 19 new packet files and CURRENT. Fast-forwarded the scoped Git mirror from `606c0a5a30e03296e1d0e11f4bf47e6c757c7b0b` to `e82226161444c8ca47916006577e85d74e5fac5e`. Its pinned E9 tree `df57ad0b23aa43ac29aba136e0addc989c912bec` matches both commits. Verified 1,206 engineering blobs and modes, three dependencies and all 20 incoming paths against GitHub.

Ran the [baseline](baseline.py) from the scoped repository root with Python 3, substituting only the matching scoped archive reference in memory. All packet and 1,205 engineering hashes passed. The [local transcript](../../../qualification/E9/checks/240/baseline.txt) matches the original except for that reference. The view missed all 30 phases with the fixture allowance, the dark case failed, the worker evidence was inverted and only the unbuffered transcript matched. The three time zones retained 16 checks each. Next repair the display predicate and test it against actual view and frame processing.

### Dashboard checkpoint

Working E9 tree `b8b12738aabe76d51e798a910f7a83c65f0ed3b9`. Kept protocol validity, grant handling, the wire and logger unchanged. Added [presentation gating](../../../qualification/E9/display/EXPIRY.md) and expiry tests for the actual view, queue and advisory. Ran `bash display/test.sh`, `python3 display/expiry.py`, its `--challenge` and `python3 display/rate.py .`. A 100 ms trial suppressed 352 healthy draws. The peak charged age of 103,880 µs supports 106 ms with no suppressed healthy draws. The enabled advisory test first assumed LOW must remain until pressure expiry. The independent RPM limit can end LOW sooner. The test now checks that condition and requires both signals off by expiry.

All 30 original phases requested STALE by 135 ms. The 12,976 extra sweeps and 1,000 tick boundaries held. The conditional optical budget totals 246,008 µs with 3,992 µs spare. The slowest 20-change span in 322 supported schedules was 930 ms. Both roles were [built twice](../../../qualification/E9/checks/240/build.txt) in fresh directories using Arduino CLI 1.3.1 and ESP32 core 3.3.6. The hooks still bracket the same frame call and single-slot queue write. Applications, ELFs, bootloaders, partitions and merged binaries matched per role, maps differed only in build paths. The profiles match and partitions remain frozen. Next separate power and traffic recovery in the operator and inspection paths. Physical optical timing and perturbation remain open.

### A06 checkpoint

Working E9 tree `5f70ace9a3c1d7f100cda657169d35ec1aa0d85d`. [GR86-BOX-2](../../../qualification/E9/bench/first-article/trace/OUTAGES.md) joins F1, J705, BOX supply and reset, logger identity, fresh conversions and camera samples on the original timeline. The producer, receipt, sealer and independent inspector validate six phase and interruption combinations. The first retest timeline collided with A07. The fixture now completes the rejected A06 at 12:05 and its independent correction at 12:11 before A07 and fresh I06 then I07. Ancestor camera reuse fails.

Ran `python3 bench/first-article/test.py` with `--only outage`, `--only box`, `--only review`, `--challenge-911`, `--challenge-910` and `--template` in separate invocations. All passed, including powered silence, actual loss and retained power, equality and +1 µs, rail ramps, ambiguous reset, stale redisplay, rejection and independent retest to manual review only. The 67 integrated and 35 challenge E9.10 observations still matched. Physical traces are pending. Next reconcile SD entry with measured contact history, then refresh the remaining operator materials and run the full clean gates.

### SD checkpoint

Working E9 tree `03f43fc0680ec0ea2bbdd022777ecdb9db5bd125`. The [new reconstruction](../../../qualification/E9/bench/first-article/sd_backoff.py) separates entry, lower-clock access, shutdown, removal and first durable sync. The supplied off edge at 875 ms and opening at 900 ms with detect at 1,027 ms rule out both a 150 ms delay starting at removal and a completed 500 ms wait. The correct 1 / 0 / 20,000 kHz tuple and timeout 116 now reconcile, with an explicit contact HOLD. The same record with only the count changed to zero fails. Ambiguous timing is withheld. Checked the four target errno constants against the pinned xtensa-esp-elf sys/errno.h. The logger stayed frozen.

Ran `python3 bench/first-article/test.py --only backoff`, `--challenge-911` and `--challenge`. The [disposable adapter](../../../qualification/E9/bench/first-article/backoff_test.py) compiled the unchanged worker and carried its attempt rows, clock choices, retained status and recording prefix through signed synthetic inspections. The first read high, both retryable causes, two nonrecoverable failures, stable recovery, canceled waits, second failures and reinsertion agreed. Challenges around 500 ms, 1 µs differences, wrong clocks, counts, unknown errors and host timeout 110 passed. Real bus, error, contact and recording captures remain open. Next compare complete transcripts, document the operator checks and run both clean passes.

### Reopened dashboard and report integration

Working tree `d2979795d3a05d0710b44c98f82439e60f05ea18`, with both earlier application pins pending replacement. The first unset-buffering pilot reached the old CAPTURES table and correctly failed a missing A06 artifact. Fixed the receipt table, A01 and A06 procedure and blank I06, A01 and A06 traveler rows. `python3 tools/revision.py` then passed. [Successor driver](../../../qualification/E9/tools/verify911.sh), [inventory check](../../../qualification/E9/tools/freeze911.py) and [strict comparison](../../../qualification/E9/tools/report911.py) are staged for end-to-end verification.

An extra same-boot HELLO test admitted an old packet after schema interruption. A previously unseen packet held for 80 ms could also renew the draw beyond its true cutoff. Kept both reproducers in [expiry.cpp](../../../qualification/E9/display/expiry.cpp). The live receiver now retains acquisition history on same-boot reconnect, clears a damaged or skipped frame and charges the maximum of packet age, elapsed HELLO timing and the original repeat deadline. Reviewed the new decode, skip and queue hooks again. Ran `bash display/test.sh`, both `display/expiry.py` modes and `python3 display/rate.py .`. All passed, including the compiled serial loop and 322 schedules with zero suppressed healthy draws. The first serial mock had a null queue handle. Setting it to a live handle made the test exercise the actual overwrite. Next rebuild and verify both roles twice, refresh all affected records and repeat the full passes. No earlier build can authorize this source.

### Rebuild and integration checkpoint

The revised [issued image](../../../qualification/E9/checks/240/issued.json) is `16b106bca230d8cff323289bc424094a7bc3a4651090306d64b0a11b608b49c0`. The [observer](../../../qualification/E9/bench/first-article/trace/profile.json) is `46ad185dee89fbe7c45601a66254e38d366b955dfc85762c542f6ce7aa1b42d6`. Reissued the profile with `identify.py` on freshly staged sources, then repeated the [four clean builds and comparisons](../../../qualification/E9/checks/240/build.txt). ELF identifiers match the binaries. Both partition hashes still match `1d9cca96de0fe07ad7fc0648b9878ddecd9ce565e38b589ad20fea698ed4c80c`. The logger remains `ff24673c4ff4c20aa6a100d4c1d3ace6d12bc125a50dc995a060addcade2c255`.

Further A06 tests initially admitted a HELLO ending 1 µs after the cut, reversed native conversions and a spurious calibration message during powered silence. Tightened order on both clocks, required the expected powered message and compared the typed summary. All six new mutations failed as intended. The [report recipe](../../../qualification/E9/VERIFICATION.md#updating-host-reports) ran in disposable copies with sibling E8. Template output repeated byte for byte, and all 336 test and 381 bench lines recur in the ordered 734-line host report. The 41 integrated and 80 challenge observations include seven deliberate transcript mutations. The earlier PPS and challenge reports matched exactly.

### Verification restart

Both first launches at local `76a2278362f4e6a2984157979d765b15c73db668` stopped before the suite because `git archive "$base:$e"` inherited the E9 subdirectory prefix. Reproduced Git's “current working directory is untracked” error. Anchored extraction at the repository root and verified all 1,205 baseline entries. The successor changes only that driver and its inventory relative to this failed attempt. Restarted both passes in fresh worktrees at local `abb122b32ff4e8d0988468aa4c18c7fad0e2c2e8`, E9 tree `a576d0bf82674cf92384fe4c27f157e2b2beba29`. Both completed successfully. The receipts below supersede all earlier trials.

## Verification on the same candidate

The tested scoped commit is `abb122b32ff4e8d0988468aa4c18c7fad0e2c2e8`, E9 tree `a576d0bf82674cf92384fe4c27f157e2b2beba29`. Both detached worktrees used this commit. The corresponding [GitHub engineering candidate](https://github.com/tranquilWorks/gr86-cca-telemetry/commit/e4aad1ae2f2ed83d41227777c4aeb2936906b233) is `e4aad1ae2f2ed83d41227777c4aeb2936906b233`, parent `87c650df1f93b2881ce53517139fdc7e490db8cb`. GitHub contains the complete repository. The scoped checkout contains E9 and its verification inputs, so its commit ID differs. Checked every E9 blob and mode, the runner dependencies and the exact 71 engineering paths before publication. The next commit changes only CURRENT.md, this record and the two pass receipts.

### Commands

The initial connector fetch supplied the base revision identifiers, packet and file bytes. For the scoped diagnostic, from the scoped repository root with the prior revision available, the only substitution was the archive reference.

~~~bash
export PYTHONDONTWRITEBYTECODE=1
PYTHONPATH=rev2/reviews/B3-E9/2402935 python3 - <<'PY'
import baseline
baseline.BASE = "606c0a5a30e03296e1d0e11f4bf47e6c757c7b0b"
baseline.main()
PY
~~~

The [report commands](../../../qualification/E9/VERIFICATION.md#updating-host-reports) and [build commands](../../../qualification/E9/checks/240/build.txt) ran outside the final worktrees. Final verification from the scoped clone used a new directory on the workspace volume.

~~~bash
set -euo pipefail
export PYTHONDONTWRITEBYTECODE=1
export E910_REF=606c0a5a30e03296e1d0e11f4bf47e6c757c7b0b
candidate=abb122b32ff4e8d0988468aa4c18c7fad0e2c2e8
e=rev2/qualification/E9
w=$(mktemp -d)
git worktree add --detach "$w/one" "$candidate"
git worktree add --detach "$w/two" "$candidate"
(cd "$w/one/$e" && env -u PYTHONUNBUFFERED bash tools/verify911.sh integrated "$w/first")
(cd "$w/two/$e" && PYTHONUNBUFFERED=1 bash tools/verify911.sh challenge "$w/second")
cmp "$w/first/normalized" "$w/second/normalized"
git diff --check "$E910_REF" "$candidate"
~~~

For a full clone use the [GitHub revision recipe](../../CURRENT.md#reproduce-from-the-repository-root). The default historical reference is 2402935. The [integrated](pass1.txt) and [challenge](pass2.txt) logs preserve the actual scoped identifiers and checksums.

### Results

* Git 2.39.5, GNU Bash 5.2.15, Python 3.11.2, GCC and G++ 12.2.0, OpenSSL 3.0.18, Arduino CLI 1.3.1 and ESP32 core 3.3.6.
* Both passes checked all 1,205 historical and 1,232 successor hashes twice, verified the exact allowed file delta and finished clean. Successor manifest SHA-256 `9e871c72aa24b7dbaab1cf33db1dad3afc6db28422aaa85f488a19a80d0b9f56`. All 1,162 carried-over entries are unchanged. The [71 changed paths](../../../qualification/E9/tools/freeze911.py) include the root manifest.
* Identical 734-line normalized host reports, SHA-256 `67e79aca60059d318f4ec6d14ef6e28a584c5c02e64a4da80fd63c82c78739ed`. Their only permitted variation was unittest duration. Exact inherited controls include 18 reasons, nine original and 64 additional PPS cases, 34 E9.9 challenges, 67 E9.10 observations and 35 E9.10 challenges.
* [41 integrated observations](../../../qualification/E9/checks/240/integrated.txt) and [80 challenge observations](../../../qualification/E9/checks/240/challenge.txt) matched. The faulty acquisition failed sealing and inspection. A corrected independent retest required fresh I06 and I07, ending at manual review. The complete [evidence register](../../../qualification/E9/checks/240/ACTIONS.csv) distinguishes measured work still pending.

### Remaining work

No unresolved local verification dependency. Independent I01 disposition, [issue 52](https://github.com/tranquilWorks/gr86-cca-telemetry/issues/52) and procurement remain open. After separate authorization measure panel expiry, actual traffic, rail and reset histories, receiver perturbation, contact and clock behavior, SD persistence and BLE timing, then complete the [inspection and acceptance procedures](../../../qualification/E9/bench/first-article/README.md). Reopen any exceeded assumption. A09 and release remain pending.
