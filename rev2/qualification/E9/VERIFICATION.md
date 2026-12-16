# B3-E9 evidence and release gates

**[E9.5 response to 5bf72ed and current decision](REVISION.md) · Engineering hold.** The unused U153 PG is grounded. U152 still drives 3V3_ENABLE.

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

Record each run with board serial and revision, loom version, both firmware hashes, unit calibration CRC and revision, media, software revision, environment, supply profile, equipment IDs and calibration dates. Attach raw traces, fault chronology, observed limits, pass/fail and reviewer. Start timing at stable restored input with ignition asserted. The targets are provisional.

| Owner | Required observables and acceptance |
|---|---|
| EE and manufacturing | Compare the chosen split (baseline 356 SMT and 10 manual placements), edit log and paste to DFM. Check C407 height, polarity, post-reflow process, U401 fit, crest orientation and contact landmarks. Independent human schematic, layout, CPL and fixture review. |
| Power lab | Repeated ignition ramps, crank and steady threshold dwells. Scope F1, U121, 3V3, TP505, interlock, SD rail, reset, display and reservoir. At most one clean reset per dip, no repeated resets at steady input. Verify actual feedback, transient, ripple and timing margins. Derate and measure enclosure temperature at sustained load and recharge. Require junction estimate ≤125 °C for the approved envelope. |
| Interface lab | Both USB cable orientations and launch TDR versus approved coupon, host-only power, VBUS removal and backfeed. Scope SCK/MOSI/MISO at receivers under simultaneous SD, CAN, display, BLE and USB. Measure overshoot and settling against device limits. |
| Vehicle and CAN | Independent analyzer with an acknowledging peer. No CAN1 ACK, active errors or TX during boot, reset, faults, upgrade or normal operation. Verify acquisition ≤2 s with traffic, Gen2 decode, opt-in CAN2 GJP, flex independence, failure isolation, actual phone filtering, loss and reconnect. |
| Display | Verify received 28141 BOX, automatic start, idle/turnaround ≥200 µs at each grant edge, 20 Hz full view, contrast day/night, cable loss, empty socket, reboot, threshold commissioning and independent phone expiry. Check reset with retained MCP GPIO and stalled SPI. Measure fuse, SOA, fault currents and logger immunity on protected loads. |
| Calibration | Follow station procedure through reboot, 15 ft loom, hot drops, concurrent loads and open/short recovery. Check calibrated oil ≤3 s with valid stimulus. Measure physical endpoints, step/ramp delay, multiplexer skew and rejection rates. Check IMU bias, six orientations, installation and antenna lever arm. |
| Navigation | Capture TP403 and MCU edge against dated RMC, polarity and buffering. Measure retained and discharged startup, no-sky restart, rail leakage and repeated outages. Under good reception target cold fix ≤60 s, retained hot fix ≤5 s when prior data exists. Record actual cadence and time to trustworthy UTC separately. Compare to E8 and independent trajectory reference. |
| Storage and performance | Target sustained recording and BLE advertising ≤5 s with healthy media. Interrupt expendable cards at mount/write/sync/rollover. Verify discharge, limited retries, new family, full/damaged media, no stale healthy state, interrupted USB and previous-file integrity. Capture SD stalls, FIFO gaps/generations, CAN delay and clock mapping, CPU, memory and queue peaks. Review measured gaps and unknown durations. |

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

## E9.5 replay

The [independent reproducer](../../reviews/B3-E9/5bf72ed/replay.py) expects the exact 5bf72ed tree. Run it against that checkout only. Keep its negative results. The [E9.5 log](checks/host-tests.txt) uses the successor harnesses. Run with Python assertions enabled.

1. Follow [the pinned build recipes](SOFTWARE.md) twice in distinct output directories. Compare each application and partition binary. Verify the source digest, image checksums and slots with tools/images.py.
2. Use the E9.5 controlled artwork. Set E94 to a separate E9 directory from the pinned 5bf72ed commit. For a fresh comparison run the following after tools/native.sh, with the environment above.

```sh
w=$(mktemp -d)
sh tools/cam.sh "$w"
"$CAM" tools/cam_review.py "$w" "$w/geometry.json" "$w/report.json"
python3 tools/compare_cam.py "$w" "$w/report.json"
"$CAM" tools/sense.py "$w/geometry.json"
"$PY" tools/fit46.py
"$CAM" tools/toes.py "$E94"
python3 bench/procurement/lots.py
python3 bench/first-article/test.py --template
bash tools/test.sh
sha256sum -c SHA256SUMS
```

Only creation timestamps may differ in these Gerber and drill comparisons. Preserve both export controls and the supplier hold. The station simulation artifact contains fresh challenges when regenerated. Keep it separate from hardware records. The [verification summary](checks/234/run.txt) distinguishes the reruns from archived results.

See the [E9.5 matrix](checks/234/ACTIONS.csv) and [artifact comparison](checks/234/cam.txt). Rerun \`sh tools/power.sh "$w/reg"\` in a new directory after creating it and compare the resulting results/fullE9.csv with decompressed checks/regulator.csv.gz. The old 360 mA, 3.20 V, 12 V fixed diode and 50 ms scheduler cases remain deliberate negative controls. \`tools/power95.py\` evaluates the new limits against both stack models. A report row labeled operation_permitted_by_model cannot release any hardware. Require independent measurement through the [updated acceptance procedure](bench/first-article/CAPTURES.md).
