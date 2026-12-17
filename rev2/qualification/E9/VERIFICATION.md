# B3-E9 evidence and release gates

**[E9.11 dashboard and first-article verification](REVISION.md) · Engineering hold.** The unused U153 PG is grounded. U152 still drives 3V3_ENABLE.

[Sourcing and RFQ](bench/procurement/README.md) · [E9 retention](bench/retention/README.md) · [ITP](bench/first-article/ITP.md) · [ATP](bench/first-article/ATP.md) · [Traveler](bench/first-article/record.csv). Run python3 bench/verify.py for numerical and negative controls. Physical testing follows the first build. Purchasing and stack confirmation remain open.

Based on the [handoff](../../reviews/B3-E8-next-agent.md), [hardware plan](../../reviews/B3-E8-successor-hardware.md) and [acceptance plan](../../reviews/B3-E8-successor-telemetry.md) at 04755fdb. E8 hardware remains unchanged. [Change inventory](changes.csv) lists E9 paths new or changed from E8 with hashes. E8-only records remain in E8. Model and host results cover the tested cases only.

| Issue | Evidence in this candidate | Disposition |
|---|---|---|
| S1 #51 | [BOM](assembly/BOM.csv), [SMT](assembly/SMT.csv), [manual](assembly/manual.csv), [cost](assembly/budget.csv), [ratio](checks/ratio.csv) | Analysis complete. 111 of 156 lines priced historically. Purchasing owns remaining quotes. |
| S2 #52 | [Unallocated lines](assembly/sourcing.csv), [RFQ and coupon geometries](HARDWARE.md) | Factory first, up to three owner placements including U401. All seven splits checked. Quotes, stock and stack still pending. |
| S3 #53 | [Station procedure](station/README.md), [simulated run](station/simulated.json), [DC sweep](station/trim.csv) | Software and fixture design tested. 21 adverse station cases refused with outputs off. Actual nest, instrument adapter, residuals and installed harness remain with #64. |
| S4 #54 | [Two C123 edits](delta.json), [CAM](checks/ipc.json) and [review overlay](E9-visual-review.pdf) | Native rebuild matched byte for byte. Both DRC versions pass under the existing project rules. |
| H1 #55 | [Connectivity](checks/pins.json), [load cases](checks/harness.csv) and [wire drawing](HARDWARE.md) | 41 newly fitted display positions. Actual load, pinout and fault checks with #64. |
| H2 #56 | [E9 ngspice results](bench/retention/results.csv) | Single removable C407 selected. First crank from empty misses 2 V and is characterized as cold recovery. The 300 s charge and 1800 s outage gives 2.455 V nominal and 0.498 V in aged hot stress. Qualify any retention claim via A02–A03. |
| H3 #57 | [Assembly](assembly/CPL.csv), [CAN1 path](HARDWARE.md), [profile identity](firmware-source/firmware/rev1/SOURCE_MANIFEST.json) | R301 fitted and passive software. Physical bus behavior with #64. |
| H4 #58 | [Thermal](checks/heat.csv), [return sections](checks/fields.csv), [USB](checks/modes.csv), [steps](checks/steps.csv) and [regulator](checks/regulator.csv.gz) | Review complete. At 8 V and 85 °C the 43.4 °C/W reference case reaches 140.85 °C at 0.99 A. The 70 °C/W high-loss stress case reaches 175.07 °C. Neither supports a 125 °C target. Keep this operating point excluded pending #64. |
| F1 #59 | [Display](display/), [host emulator](display/emulator.cpp), [both builds](checks/builds.txt) | Host and compile pass. No real screen evidence. |
| F2 #60 | [Wire and BLE contract](SOFTWARE.md), [loss and expiry test](firmware-source/firmware/rev1/tests/test_heartbeat.py) | Host pass. Phone filters and analyzer trace pending. |
| F3 #61 | [Worker tests](firmware-source/firmware/rev1/tests/test_storage_worker.py), [download](firmware-source/firmware/rev1/tools/download.py) and [partitions](checks/images/partitions.csv) | Host pass. Full media, power cuts and simultaneous throughput need bench repeats. No signed OTA release. |
| F4 #62 | [Oil metadata](firmware-source/firmware/rev1/cca_telemetry/src/recording/session_record.h), [clock regression](desktop/test_replay.py) | Synthetic intervening conversion and timing faults pass. No inferred UTC without phase proof. |
| F5 #63 | [Examples](desktop/example/), [test log](checks/host-tests.txt) and [CLI guide](SOFTWARE.md) | Synthetic replay pass. Worst smoothed straight-line error 0.0492 m across 48 masked predictions. No real-world accuracy claim. |
| V1 #64 | [ITP](bench/first-article/ITP.md) and [ATP](bench/first-article/ATP.md) | Transferred to serialized test records. All physical rows unexecuted. |

## First-article record • all rows blocked

Record each run with board serial and revision, loom version, both firmware hashes, unit calibration CRC and revision, media, software revision, environment, supply profile, equipment IDs and calibration dates. Attach raw traces, fault chronology, observed limits, pass/fail and reviewer. Start the recording and radio timers at the first 12 V lower-bound F1 crossing with ignition asserted on each cold or restored cycle. The targets are provisional.

| Owner | Required observables and acceptance |
|---|---|
| EE and manufacturing | Compare the chosen split (baseline 356 SMT and 10 manual placements), edit log and paste to DFM. Check C407 height, polarity, post-reflow process, U401 fit, crest orientation and contact landmarks. Independent human schematic, layout, CPL and fixture review. |
| Power lab | Repeated ignition ramps, crank and steady threshold dwells. Scope F1, U121, 3V3, TP505, interlock, SD rail, reset, display and reservoir. At most one clean reset per dip, no repeated resets at steady input. Verify actual feedback, transient, ripple and timing margins. Derate and measure enclosure temperature at sustained load and recharge. Require junction estimate ≤125 °C for the approved envelope. |
| Interface lab | Both USB cable orientations and launch TDR versus approved coupon, host-only power, VBUS removal and backfeed. Scope SCK/MOSI/MISO at receivers under simultaneous SD, CAN, display, BLE and USB. Measure overshoot and settling against device limits. |
| Vehicle and CAN | Independent analyzer with an acknowledging peer. No CAN1 ACK, active errors or TX during boot, reset, faults, upgrade or normal operation. Verify acquisition ≤2 s with traffic, Gen2 decode, opt-in CAN2 GJP, flex independence, failure isolation, actual phone filtering, loss and reconnect. |
| Display | Use [two distinct image runs](bench/first-article/trace/README.md). Correlate external data with camera timing and check receiver service and age on the bench build. Verify received 28141 BOX, automatic start, idle/turnaround ≥200 µs at each grant edge, 20 Hz full view, contrast day/night, cable loss, empty socket, reboot, threshold commissioning and independent phone expiry. Check reset with retained MCP GPIO and stalled SPI. Measure fuse, SOA, fault currents and logger immunity on protected loads. |
| Calibration | Complete [station v5](station/README.md#utc-acquisition-day) reboot and shutdown within the UTC day. Connect the 15 ft loom while off, challenge the new installed boot at both ends of the uninterrupted recording, then test hot drops, concurrent loads and open/short recovery separately. Check calibrated oil ≤3 s with valid stimulus. Measure physical endpoints, step/ramp delay, multiplexer skew and rejection rates. Check IMU bias, six orientations, installation and antenna lever arm. |
| Navigation | Capture TP403 and MCU edge against dated RMC, polarity and buffering. Measure retained and discharged startup, no-sky restart, rail leakage and repeated outages. Under good reception target cold fix ≤60 s, retained hot fix ≤5 s when prior data exists. Record actual cadence and time to trustworthy UTC separately. Compare to E8 and independent trajectory reference. |
| Storage and performance | Match [UART, bus and power](bench/first-article/SD-CAPTURE.md). Require first successful telemetry sync and automatic BLE service response each within 5 s including both timing errors with healthy media. Retain continuous powered evidence beyond both. Interrupt expendable cards at mount/write/sync/rollover. Verify discharge, limited retries, new family, full/damaged media, no stale healthy state, interrupted USB and previous-file integrity. Capture SD stalls, FIFO gaps/generations, CAN delay and clock mapping, CPU, memory and queue peaks. Review measured gaps and unknown durations. |

## Review follow-up

[Repair record and power limits](REWORK.md) supersede the single-branch current assumptions above. The older issue table records the original scope. No new physical pass is implied.

## Reproduction

Run from E9 in a clean checkout. Use a separate scratch directory and absolute paths. PY selects the Python environment with KiCad 9.0.9 pcbnew. K9 and K10 point to KiCad CLI 9.0.9 and 10.0.6. CAM selects Python with numpy, shapely, gerbonara, Pillow and reportlab. Set NGSPICE to ngspice 39.3. Also provide Python 3.11+, a C++17 compiler, gzip and rsvg-convert. See [software steps](SOFTWARE.md) for pinned Arduino builds. Recheck supplier DFM before incorporating any production rules.

```sh
sha256sum -c SHA256SUMS
python3 bench/retention/simulate.py
python3 bench/procurement/split.py
bash tools/test.sh
bash tools/native.sh
w=$(mktemp -d)
sh tools/cam.sh "$w"
sh tools/models.sh "$w"
sh tools/power.sh "$w"
"$PY" tools/dfm.py
"$CAM" tools/paths.py "$w/geometry.json"
python3 tools/review_power.py
python3 tools/refine.py "$w"
alt=$(mktemp -d)
bash bench/procurement/alternate.sh "$alt"
gzip -dc bench/procurement/wide.csv.gz | cmp - "$alt/results/fullEnvelope.csv"
gzip -dc checks/regulator.csv.gz | cmp - "$w/results/fullE9.csv"
python3 tools/sourcing.py
"$K9" sch export pdf -o "$w/schematic.pdf" cad/GR86_Rev1.kicad_sch
sh tools/render.sh "$w"
```

Regeneration writes assembly and review outputs. The native script rebuilds E8 into a fresh scratch E9, including filled zones, then compares the CAD tree, parts and delta. It repeats ERC, DRC, connectivity and parity and compares an independently exported XML netlist after removing only the date and checkout path. See [ERC](checks/erc), [9 DRC](checks/drc), [10 DRC](checks/drc10) including inherited ignored categories. Both versions report zero violations, unconnected pads and footprint errors. One ERC exclusion covers the unused open-drain PG on GND. PCB rules are unchanged. The CAM script makes a separate stencil copy and compares the plotted copper and drills against IPC D-356. The model scripts consume this geometry. The recorded E9 regulator file matches all 13,664 rows including the expected negative controls. Filenames, timestamps and rendering environments can change binary plot hashes. Compare new plots to a fresh electrical export before replacing the frozen set. The candidate SHA256SUMS covers all E9 files except itself and local tool caches.

## December 15 review replay

The [review response](ROUTING-RESPONSE.md) records the baseline, measured differences in software and open decisions. Run the host tests above with assertions enabled. The optional control for station/corners.py is an unmodified trusted copy of cca_telemetry.ino at 894fe28. To rerun the additional analyses, retain the completed original cam.sh output in $w and use these commands from E9. Use exact 9.0.9 for PY and K9. The K10 control used 10.0.6.

```sh
"$PY" tools/access.py > "$w/access.json"
"$CAM" tools/stack_review.py "$w/geometry.json"
python3 tools/review_power.py --catalog
scratch=$(mktemp -d)
bash bench/outer160/replay.sh "$scratch/outer"
# Expected hold status 2 after validating the nine land gaps
bash tools/cam_replay.sh "$scratch/audit" "$w" "$scratch/outer"
# Expected hold status 2 after both KiCad 10 plots fail classification
```

Run the last two commands separately. Inspect the reports and the hold message. A missing input, unexpected violation count or failed assertion needs investigation. The comparison uses the same absolute IPC test coordinates for the two plot generators. Compare geometry and counts across runs because Gerber headers carry timestamps. The [unclassified polygon records](checks/routing/original-10.json) use Gerber coordinates, with Y inverted from KiCad. The board manifest covers E9. The shared copper6.py and rails.py are tracked in the parent directory by Git.

## E9.3 baseline and shared reproduction steps

Use the order above in an isolated checkout. Preserve checks/native.xml from 4add210 as BEFORE_XML. The trial must use the new PCB and project hashes. A clean helper run requires an unmodified copy of the independent review under rev2/reviews/B3-E9/4add210. Run after the native, CAM, models and power steps, with the same shell variables.

```sh
python3 tools/pg_test.py "$BEFORE_XML"
"$PY" tools/fit46.py
"$CAM" tools/mask46.py "$w"
"$CAM" tools/coupon.py "$w"
"$CAM" tools/paths.py "$w/geometry.json"
"$CAM" tools/stack_review.py "$w/geometry.json"
"$CAM" tools/sense.py "$w/geometry.json"
python3 tools/review_power.py
python3 tools/review_power.py --catalog
python3 tools/refine.py "$w"
python3 bench/procurement/lots.py
python3 bench/first-article/test.py --template
bash tools/test.sh
python3 tools/inventory.py
sha256sum -c SHA256SUMS
```

For a new issue, copy the matching native XML, IPC, section files and plots together. Run tools/margins.py with the CAM directory to replace the ZIP. Regenerate the matching trial and both export controls. Rebuild both applications, bind station and traveler to the images, and refresh the draft RFQ hashes. Synthetic station challenges are random. Paths, report times and Gerber metadata may vary. Preserve the issued data separately from reruns.

## E9.11 reproduction

[Assignment](../../reviews/B3-E9/2402935/PERSISTENT.md) · [Pinned failures](checks/240/baseline.txt) · [Register](checks/240/ACTIONS.csv) · [Results](checks/240/run.txt) · [Integrated](checks/240/integrated.txt) · [Independent](checks/240/challenge.txt) · [Closure](../../reviews/B3-E9/2402935/CLOSURE.md)

Use the [Linux prerequisites](#e99-reproduction) and [E9.10 additions](#e910-reproduction) with Python 3.11 or newer, Bash, Git and GNU tar. The [pinned BOX builds](SOFTWARE.md#build-and-regression) use Arduino CLI 1.3.1 and esp32:esp32 3.3.6. Host testing uses simulated adapters, a pseudoterminal and the real worker and display sources. It requires no connected device. Physical qualification and procurement remain pending.

The [baseline diagnostic](../../reviews/B3-E9/2402935/baseline.py) runs from the repository root with `python3 rev2/reviews/B3-E9/2402935/baseline.py`. Run the historical probes only against their original tree. The pinned E9.10 commit is `2402935af858844291e6a80098c7eb924db0ef34`, E9 tree `df57ad0b23aa43ac29aba136e0addc989c912bec`. The [successor driver](tools/verify911.sh) extracts and verifies all 1,205 baseline hashes. A scoped mirror may identify an ancestor via `E910_REF` only with that exact tree, manifest digest and historical content.

Follow the [two detached worktree recipe](../../reviews/CURRENT.md#reproduce-from-the-repository-root) on the tested engineering commit. Begin integrated with `PYTHONUNBUFFERED` unset and challenge with it set. The driver and [host entry point](tools/test.sh) set it before any Python child. Each pass requires an empty Git status before and after, the [exact permitted file delta](tools/freeze911.py), complete inventories, equality to the entire [host archive](checks/host-tests.txt) in order, 18 original reasons, 9 and 64 PPS controls, 67 E9.10 and 41 E9.11 observations. Require identical normalized files between worktrees. [Only unittest durations](tools/report911.py) are normalized.

Challenge also replays the 34 E9.9 and 35 E9.10 cases unchanged, then 80 E9.11 observations. These include compiled pressure and LOW, sub-tick timing, independent power and traffic interruptions, age at 250,000 and 250,001 µs, re-signed SD counter substitutions, a failed A06, independent correction through fresh I06 then I07, manual review and transcript corruption. Earlier positive and negative results remain pinned. GR86-BOX-2 supersedes the [two unqualified power summaries](../../reviews/B3-E9/2402935/README.md) with [six bound captures](bench/first-article/trace/OUTAGES.md). The old optical and SD failures are paired with [new view](display/expiry.cpp) and [worker](bench/first-article/backoff_test.py) assertions. The earlier [timing grids](checks/631/display.csv) remain intact beside the [current presentation sweep](checks/240/display.csv).

For a focused check from E9 use `python3 display/expiry.py --challenge` or `python3 bench/first-article/test.py --only outage`. Substitute `backoff` for the SD fixture. Use both full passes for verification. No synthetic record can authorize a release.

## E9.10 reproduction

This section applies to the [E9.10 snapshot](https://github.com/tranquilWorks/gr86-cca-telemetry/tree/2402935af858844291e6a80098c7eb924db0ef34/rev2/qualification/E9). Its older dashboard and pins remain part of that replay.

[Independent findings](../../reviews/B3-E9/0192b7f/README.md) · [Closure](../../reviews/B3-E9/0192b7f/CLOSURE.md) · [Four controls](checks/019/ACTIONS.csv) · [Results](checks/019/run.txt) · [Integrated](checks/019/integrated.txt) · [Challenge](checks/019/challenge.txt)

Use the Linux tools and adjacent Rev 2 inputs listed in [E9.9 reproduction](#e99-reproduction), plus zoneinfo data for America/Phoenix. The trace host test needs a pseudoterminal. It never opens a hardware port. The [separate Arduino rebuild](bench/first-article/trace/README.md#rebuild-without-device-access) is available with the pinned toolchain. The normal host checks compare the staged sources, running ELF identifier and exact binary digest to the [profile](bench/first-article/trace/profile.json).

The one-time baseline ran `python3 rev2/reviews/B3-E9/0192b7f/baseline.py` from the repository root. Its [result](checks/019/baseline.txt) includes the four earlier defects. Historical probes run only on their original inputs. To reproduce the completed candidate, follow the [two-worktree commands](../../reviews/CURRENT.md#reproduce-from-the-repository-root) using the historical E9.10 engineering SHA and driver in its own checkout.

[verify910.sh](tools/verify910.sh) checks the E9.9 tree and protected paths, then runs the original [verify99.sh](tools/verify99.sh) integrated or challenge mode. Both verify every file before and after, require the exact 18 earlier reasons and nine PPS decisions, compare 67 new diagnostic lines and repeat the [64 additional clock cases](checks/019/pps.txt). The challenge worktree also repeats the original 34 cases and runs `python3 bench/first-article/test.py --challenge-910`. Its 35 independent observations include the operator CLI retest through a new I06 and I07. Both full host transcripts must match the archive after normalizing only unittest durations. A scoped Git mirror may set `E98_REF` and `E99_REF` only with matching pinned engineering trees.

For a focused developer check run `python3 bench/first-article/test.py --only sd`, substituting `box`, `review`, `routine` or `utc` for the other paths. Use the full passes for the candidate. A successful simulated inspection ends at manual review. No physical observations or signatures have been supplied.

## E9.9 reproduction

[Review](../../reviews/B3-E9/f450351/README.md) · [Closure and tested revision](../../reviews/B3-E9/f450351/CLOSURE.md) · [Action register](checks/f45/ACTIONS.csv) · [Results](checks/f45/run.txt) · [Integrated transcript](checks/host-tests.txt) · [Second challenge](checks/f45/challenge.txt)

Use a trusted Linux checkout, Python 3.11 or later with assertions enabled, Bash, a C++17 compiler, OpenSSL, gzip and the [host prerequisites](#reproduction). Preserve the three adjacent Rev 2 inputs in [the original runner](../../reviews/B3-E9/f450351/replay.py) and the review directory. Work in two clean checkouts of the **same engineering revision** from [the handoff](../../reviews/CURRENT.md). Place evidence outside the worktrees.

From the repository root first run `python3 rev2/reviews/B3-E9/f450351/replay.py`. This replays the seven old defects from f450351. Its [baseline result](checks/f45/baseline.txt) includes an expected inner PPS exit 1 with four false accepts. A successful reproduction leaves 1,133 original manifest entries verified. The old bench driver depends on the historical schema. It is only for the baseline.

~~~bash
set -euo pipefail
export PYTHONDONTWRITEBYTECODE=1
scratch=$(mktemp -d)
engineering=$(git rev-parse HEAD)
git worktree add --detach "$scratch/one" "$engineering"
git worktree add --detach "$scratch/two" "$engineering"
e=rev2/qualification/E9
(cd "$scratch/one/$e" && bash tools/verify99.sh integrated "$scratch/first")
(cd "$scratch/two/$e" && bash tools/verify99.sh challenge "$scratch/second")
diff -u "$scratch/first/host.log" "$scratch/second/host.log" || test "$?" -eq 1
for which in first second; do
  sed -E 's/^(Ran [0-9]+ tests in )[0-9.]+s$/\1<elapsed>/' "$scratch/$which/host.log" > "$scratch/$which/normalized"
done
diff -u "$scratch/first/normalized" "$scratch/second/normalized"
~~~

Inspect **every** log difference. Only transient values such as test elapsed time or temporary signing material may vary. Review the normalized comparison in the closure record. Use the tested engineering SHA in place of HEAD when working from another revision. The current E8 comparison ledger uses LF line endings so Git can check the entire patch with its standard whitespace rules. The [driver](tools/verify99.sh) verifies the pinned E9.8 Git tree, protected paths, full SHA-256 inventory before and after, clean checkout, both host logs, the sorted [original 18 outcomes](checks/07b/after.txt) by exact reason and the nine unmodified [PPS observations](checks/f45/pps.txt). A scoped mirror can supply `E98_REF` only if it gives the identical E9.8 tree. No source or hardware replacement is part of this procedure.

The extra pass runs `python3 bench/first-article/test.py --challenge` and `python3 desktop/test_clock.py --challenge`. The [operator tests](bench/first-article/challenge99.py) vary the phase, a high-bit boot token, opening and removal timing, the restored F1 crossing, a delayed display reply, current probe zero and a failed seal and recovery in a disposable synthetic folder. The [timing oracle](desktop/test_clock.py) sums oscillator bounds between all pairs of observations independently of the implementation. `E99` identifies new cases. `PROBE` remains the original 18. A successful synthetic unit always stops for manual review. The [failed intermediate challenges](checks/f45/challenge-before.txt) explain additional repairs.

Repeat the E9.7 independent commands below through `power.py` for the [51 applicable lines](checks/f45/independent.txt). Use `python3 tools/fixture_budget.py` for the F98 geometry. The old final centered-contact script applies only to F96. Recheck [native CAD and 15 controlled films](checks/f45/native.txt), [DFM, retention, termination and split replays](checks/f45/process.txt), [stack and signal calculations](checks/f45/stack.txt), [regulator and refinement](checks/f45/regulator.txt) with the [native commands](#reproduction) in a separate copy. Use `python3 tools/compare_cam.py` on the original KiCad 9 plots as detailed below. The single deliberate excluded PG conflict remains visible with ERC severity all. [Both clean builds](checks/f45/build.txt) used the [pinned build recipe](SOFTWARE.md), compared all four files byte for byte and kept the dependency-header warnings. No plot, image or manufacturing change is needed.

### Updating host reports

For a new host revision regenerate only the current evidence in a disposable copy with the sibling E8 baseline present. Keep raw captures, historical review transcripts, quotation films and binary releases separate. Run the host checks before promoting a file. Review all new output and the differences against the prior revision. A repeated simulation should reproduce its controlled report. Do not overwrite adverse results.

~~~bash
set -euo pipefail
export PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
tmp=$(mktemp -d)
python3 desktop/test_replay.py --examples
python3 station/test.py
python3 station/corners.py
python3 bench/first-article/test.py --template > "$tmp/tests.txt"
python3 bench/verify.py > "$tmp/results.txt"
PYTHONPATH=desktop python3 ../../reviews/B3-E9/f450351/pps_chain.py > "$tmp/pps.txt"
{
  python3 bench/first-article/test.py --challenge
  python3 desktop/test_clock.py --challenge
} > "$tmp/challenge.txt"
diff -u checks/f45/pps.txt "$tmp/pps.txt"
diff -u checks/f45/challenge.txt "$tmp/challenge.txt"
python3 bench/first-article/test.py --challenge-910 > "$tmp/new.log"
PYTHONPATH=desktop python3 ../../reviews/B3-E9/0192b7f/pps.py > "$tmp/pps64.txt"
diff -u checks/019/challenge.txt "$tmp/new.log"
diff -u checks/019/pps.txt "$tmp/pps64.txt"
python3 display/expiry.py > "$tmp/expiry.txt"
{
  python3 display/expiry.py --challenge
  python3 bench/first-article/test.py --challenge-911
  python3 tools/report911.py --challenge
} > "$tmp/independent.txt" 2>&1
env -u PYTHONUNBUFFERED bash tools/test.sh > "$tmp/host.log" 2>&1
python3 tools/report911.py --inherited "$tmp/host.log"
grep '^E910 | ' "$tmp/host.log" | diff -u checks/019/integrated.txt -
grep '^E911 | ' "$tmp/host.log" > "$tmp/integrated.txt"
~~~

After review archive tests.txt in bench/first-article, results.txt in bench and host.log as checks/host-tests.txt. Verify the complete test and bench logs occur in the same order in the host transcript. Preserve checks/019, checks/f45 and all earlier records. In checks/240 retain expiry.txt and integrated.txt and use independent.txt as challenge.txt. The template refreshes the synthetic [example packet](checks/240/examples.json) and [routine example](checks/240/routine-example.json). Check that the station, desktop, E8 inputs and older files did not change. Refresh the register, run `python3 tools/inventory.py` and `sha256sum --quiet -c SHA256SUMS` from E9, then repeat both clean passes.

## E9.8 reproduction

Use the original E9.8 checkout for this historical procedure.

[E9.8 results](checks/07b/run.txt) · [Action register](checks/07b/ACTIONS.csv) · [Baseline](checks/07b/baseline.txt) · [Negative cases](checks/07b/after.txt) · [Inspection transcript](bench/first-article/tests.txt)

The [handoff](../../reviews/B3-E9/6311d34/CLOSURE.md) at 07bce86 contains the E9.7 engineering tree from 964c92c. Use a disposable checkout of E9.8 and a second trusted checkout of the pinned handoff. Retain rev2/ASC-R2C and rev2/qualification/procurement.py in each. Start at the E9.8 repository root. Host replay used Python 3.11.2, GCC 12.2, OpenSSL 3.0.18 and assertions enabled.

~~~sh
set -eu
scratch=$(mktemp -d)
git worktree add --detach "$scratch/handoff" 07bce86e280f257a67a24dad1c08065069d05033
old="$scratch/handoff/rev2/qualification/E9"
cd rev2/qualification/E9
export PYTHONDONTWRITEBYTECODE=1
( cd "$old" && sha256sum --quiet -c SHA256SUMS && bash tools/test.sh && sha256sum --quiet -c SHA256SUMS )
python3 tools/replay97.py "$old" > "$scratch/reproduction"
grep '^PROBE' "$scratch/reproduction" | LC_ALL=C sort | diff -u checks/07b/before.txt -
sha256sum --quiet -c SHA256SUMS
bash tools/test.sh > "$scratch/current" 2>&1
grep '^PROBE' "$scratch/current" | LC_ALL=C sort | diff -u checks/07b/after.txt -
sha256sum --quiet -c SHA256SUMS
~~~

[Replay helper](tools/replay97.py) checks the baseline manifest, copies that tree and adds calls to the same [synthetic input generator](tools/challenge98.py) in the four test drivers. It leaves the validators and source checkout unchanged. An admitted case means only that its old gate returned success. The E9.8 tests require the specific failure reason. Additional checks cover actual retry histories, changes in filtered pressure, turnarounds, power and evidence reuse. Temporary signing keys and runtime durations may vary.

Repeat the independent probes in the next section on E9.8. The last external script models F96 centred contacts only. Use the new sweep for F98. For native geometry use the KiCad and CAM setup above with KiCad 9.0.9 and 10.0.6. Save fresh exports outside the checkout.

~~~sh
bash tools/native.sh
sh tools/cam.sh "$scratch/cam"
"$CAM" tools/cam_review.py "$scratch/cam" "$scratch/cam/geometry.json" "$scratch/cam/original-9.json"
python3 tools/compare_cam.py "$scratch/cam" "$scratch/cam/original-9.json"
"$PY" tools/fit46.py
"$CAM" tools/toes.py "$old"
python3 tools/fixture_budget.py
python3 tools/revision.py
sha256sum --quiet -c SHA256SUMS
~~~

[CAD checks](checks/07b/cad.txt) cover the single agreed ERC exclusion and both rule checks. The 20-page visual packet uses the original assembly and layer images. All 24 embedded image and transparency streams matched by extraction. Page 20 uses the [F98 targets](checks/07b/targets.csv) and freshly computed margins. [Build evidence](checks/07b/build.txt) covers two independent output directories per target using the [software recipe](SOFTWARE.md). Compare the application and partition binaries with checks/images. The build reported missing-initializer warnings in dependency headers. No program changes or replacement image set.

## E9.7 reproduction

This section describes the historical E9.7 tree only. Use 07bce86 for the original checks and the original visual packet. The independent commands below can also be run on E9.8.

[Pre-hardware closure](../../reviews/B3-E9/6311d34/CLOSURE.md) · [Eight actions](checks/631/ACTIONS.csv) · [Summary](checks/631/run.txt) · [Log](checks/host-tests.txt)

Use a disposable clean checkout of 964c92c. The run used Linux, Python 3.12.16 with assertions enabled, C++ 14.2.0, OpenSSL 3.5.10 and the host dependencies above. Run from the repository root. Keep the adjacent procurement module and ASC-R2C production references. No equipment or network connection is required for these tests.

~~~sh
set -eu
cd rev2/qualification/E9
export PYTHONDONTWRITEBYTECODE=1
sha256sum --quiet -c SHA256SUMS
bash tools/test.sh
sha256sum --quiet -c SHA256SUMS
r=../../reviews/B3-E9
PYTHONPATH=desktop python3 "$r/6311d34/late_mount.py" --fixed
PYTHONPATH=desktop python3 "$r/82e1431/boot_overlap.py" --fixed
PYTHONPATH=desktop python3 "$r/82e1431/withdrawal_gap.py" --fixed
python3 "$r/82e1431/validate.py"
python3 "$r/82e1431/power.py" .
python3 "$r/6311d34/fixture_registration.py" checks/82e/targets.csv
~~~

The main command exercises the actual inspector, routine qualification, allocation and costing entry points with synthetic fixtures. Read the [separate probe output](checks/631/independent.txt), [bench transcript](bench/results.txt) and [first-article transcript](bench/first-article/tests.txt). Temporary signing material, record hashes and timing lines in captured logs can vary. Verify assertions and regenerated manifest entries. The approval calendar, supplier register and traveler are intentionally empty or blocked. Never copy synthetic records into an acceptance package.

Compare the controlled design and programming files from the repository root. In a disposable copy of cad, repeat the two native checks. The recorded [ERC](checks/631/erc.txt) and [DRC](checks/631/drc.txt) used KiCad CLI 10.0.8 with the project rules and existing PG exclusion. No new target builds or plot exports were issued.

~~~sh
git diff --exit-code 6311d344da386272392efb4046358f2cb6e07169 HEAD -- \
  rev2/qualification/E9/cad rev2/qualification/E9/assembly rev2/qualification/E9/firmware-source \
  rev2/qualification/E9/display/dash rev2/qualification/E9/checks/images \
  rev2/qualification/E9/checks/plots-HOLD.zip rev2/qualification/E9/checks/test.d356 \
  rev2/qualification/E9/E9-schematics.pdf rev2/qualification/E9/E9-visual-review.pdf
cd rev2/qualification/E9/cad
kicad-cli sch erc --severity-all -o /tmp/e97-erc.txt GR86_Rev1.kicad_sch
kicad-cli pcb drc --refill-zones --severity-all --all-track-errors --schematic-parity -o /tmp/e97-drc.txt GR86_Rev1.kicad_pcb
~~~

The full [E9.6 replay](../../reviews/B3-E9/6311d34/replay.py) asserts the original failures and pins the old manifest. Run it from the root of the review-only commit dafe4bf, with `python3 rev2/reviews/B3-E9/6311d34/replay.py .`. Use the older instructions below only on the identified baseline versions.

## E9.6 reproduction

The [E9.6 register](checks/82e/ACTIONS.csv) uses the IDs in the December 16 [handoff](../../reviews/B3-E9/82e1431/CLOSURE.md). Earlier registers describe their respective baselines. See [the review index](../../reviews/CURRENT.md) for the tested commit. Keep the reviewed 82e1431 E9.5 tree separate from the successor.

1. Use disposable clean trees with Python assertions enabled. Before edits, the review was run at handoff 0b99a56608253bd25abdc861d4b8e4b9dee67173. Reproduce from that repository root. The tree contains the unchanged 82e1431 design plus the independent review. Combine stdout and stderr to include live diagnostics.

~~~sh
r=rev2/reviews/B3-E9/82e1431
python3 "$r/replay.py" . >/tmp/e95-replay.log 2>&1
cmp "$r/results.txt" /tmp/e95-replay.log
~~~

2. In a separate clean copy of the tested successor, use C++17, OpenSSL 3, Python and the host prerequisites above. Python 3.11.2 was available here. The requested 3.12 interpreter was unavailable. Run from the successor root. The [host tests](checks/host-tests.txt) include the bench inspection, station, timing, telemetry, procurement and routine invalidation cases. The script regenerates deterministic outputs. Do not point the baseline-only failure probes at the successor.

~~~sh
cd rev2/qualification/E9
r=../../reviews/B3-E9/82e1431
sha256sum --quiet -c SHA256SUMS
bash tools/test.sh
sha256sum --quiet -c SHA256SUMS
PYTHONPATH=desktop python3 "$r/boot_overlap.py" --fixed
PYTHONPATH=desktop python3 "$r/withdrawal_gap.py" --fixed
python3 "$r/validate.py"
python3 "$r/power.py" .
~~~

3. Repeat [both builds](SOFTWARE.md) in two distinct output directories. Compare each application and partition binary with cmp and checks/images. Verify source manifest and run python3 tools/images.py. Keep random station challenges unique. The deterministic host fixture uses test challenges only. For production use new report filenames and preserve all outputs.

4. Set E95 to the unmodified 82e1431 E9 directory and use the pinned CAD environment above. Run in the successor E9 directory. Archive results outside the tree.

~~~sh
scratch=$(mktemp -d)
w="$scratch/cam"
mkdir "$w"
bash tools/native.sh
sh tools/cam.sh "$w"
"$CAM" tools/cam_review.py "$w" "$w/geometry.json" "$w/original-9.json"
python3 tools/compare_cam.py "$w" "$w/original-9.json"
"$CAM" tools/sense.py "$w/geometry.json"
"$CAM" tools/mask46.py "$w"
"$PY" tools/fit46.py
"$CAM" tools/toes.py "$E95"
sh tools/render.sh "$w"
python3 bench/procurement/split.py
mkdir "$scratch/reg"
sh tools/power.sh "$scratch/reg"
cmp "$scratch/reg/results/fullE9.csv" <(gzip -dc checks/regulator.csv.gz)
~~~

Use Bash for process substitution. The wide routing and alternate export commands in the December 15 section were repeated. Both exited 2 with the specified holds. [Native and film replay](checks/82e/cam.txt) includes the alternate observations and unchanged board and ZIP digests. Reuse existing plots only after the independent comparison succeeds. Native rules, original placement orientation, D-356 and the schematic remain frozen. Use the new fixture page in the visual review.

5. Only for a deliberate new issue, regenerate the example manifests with python3 desktop/test_replay.py --examples, the station dry run and both images. Regenerate run-template.json with python3 bench/first-article/test.py --template, then the complete host and bench logs. Run python3 tools/inventory.py with the sibling E8 baseline present, followed by a clean replay. The [delta ledger](checks/82e/delta.csv) compares E9.6 with E9.5. The root changes.csv retains the historical comparison to E8.

Local success covers synthetic or file-based evidence only. The [capture contract](bench/first-article/CAPTURES.md), [signed lot workflow](bench/first-article/ROUTINE.md) and [draft RFQ](bench/procurement/RFQ.md) define the evidence still required. No supplier contact, physical measurement or independent approval was performed.
