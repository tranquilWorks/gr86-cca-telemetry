# E6 follow-up on the 51 open findings

**Order hold remains.** The [assessment](assessment.csv) covers the exact 51 IDs from the E6 snapshot, bound to PCB SHA-256 `a5a07af8eed671a70717b2f4721c3a69691d8131fd1b8423bd3559b525651daf`. The [drawing review](results/Service-insert.pdf) completes D05 at the document level. **50 findings remain open.** No board was energized and no supplier approval was inferred. This supplement leaves the E6 fabrication files and firmware unchanged.

## What the checks found

### R01 and R02 · Return paths

We expanded the original 597 selected trace segments to [1,535 on 95 nets](results/runs.csv) using IPC-labelled copper polygons with drilled openings removed. The screen covers all prior nets plus CAN logic, serial, GNSS logic, interrupts, card control, RS485, display control and other selected timing and feedback routes. The projection totals 2,849.04 mm of centerline, with 831.89 mm off the closest ground projection. About 246.32 mm also lack the second checked ground projection. These totals include pad exits and local holes. They are not lengths of electrically open conductors.

Each of the [1,049 continuous interruptions](results/gaps.csv) has a transverse electrostatic [field calculation](results/field.csv) at the sampled point farthest from adjacent ground. The [ranked table](results/return-review.csv) starts with the longest openings. For each cut we compare actual ground regions against the same geometry with an uninterrupted adjacent reference. The ratio is estimated capacitance per length divided by that restored value. Lower ratios indicate stronger geometric sensitivity to the interruption. A restored plane here is a hypothetical comparison. Adding it in CAD would conflict with some existing copper.

* CAN2_SCK on In2 has a 14.013 mm opening in rear reference coverage. At X 59.039, Y 31.612 mm the fine-grid result is 63.46 pF/m versus 125.24 pF/m with a continuous adjacent reference. First investigate moving this stretch over a continuous plane and rerouting the displaced slow conductors. Check the clock, MOSI and interrupt together. Rerun coupling, edge and receiver tests before accepting any reroute.
* CAN_TX_MCU on In1 has a 6.850 mm opening with no projected ground on either checked layer at the selected section. Review it before tuning length elsewhere. The raw [cross sections](results/profiles.txt) record intervals per copper layer, ascending from front to back. Coordinates are lateral distances from the cut center in mm.
* The solver uses a finite-volume solution of the electrostatic equation with zero flux at the box edges. Only ground is held at zero and the selected strip at 1 V. The model omits other nets, barrel inductance, loss, mask, package and end effects. Nominal copper thicknesses 70/35/35/70 µm are represented by 68/34/34/68 µm. The three dielectric gaps are 0.203/1.02/0.203 mm with relative permittivity 4.4/4.6/4.4. The transverse box is 6.8 mm wide with 1.02 mm of air each side.
* The 34 µm mesh and the 17 µm refinement both reproduce the [parallel-plate reference](results/field.log) of 1,305.01 pF/m. The ten longest gaps were rerun at fine resolution. The largest ratio change was 0.0131. The maximum fractional charge imbalance was below 0.000011. This checks the numerical solution for the stated geometry. It cannot establish a 90 Ω differential impedance, receiver eye or compliance. The board still needs a physical stack and edge validation.

### D05 · Drawing review

The [original drawing and packet tests](results/packet.log) ran again in a clean copy. Checks covered all 21 sheets, 536 PDF destinations, 411 assigned symbols, 266 supplemental printed values and 369 location entries including the 222 hidden factory labels. The new A4 insert uses at least 9 pt type. All three pages were inspected at the rendered layout and [rasterized at 300 dpi](results/print.csv) with zero text box collisions. Verify the 50 mm scale bar on any physical print.

Independent sample paths from board pads and XML include F1.3 → F101.1 and F101.2 → FUSED_12V, J701.1/2/3 → excitation/return/oil signal, J706.3 → raw frequency, and C131/C136 positive pads → 5V_SOURCE with separate damping returns. The insert verifies every listed cavity against pad nets, reverses columns for wire entry and labels all eight [Kingbright green indicators](https://www.kingbrightusa.com/images/catalog/SPEC/APT1608SGC.pdf) with pad 1 as cathode. The [Molex housing drawing](https://www.molex.com/content/dam/molex/molex-dot-com/products/automated/en-us/salesdrawingpdf/430/43025/430250800_sd.pdf) and [header drawing](https://www.molex.com/content/dam/molex/molex-dot-com/products/automated/en-us/salesdrawingpdf/430/43045/430451000_sd.pdf) distinguish the two mating faces. The plate uses the receptacle view. Verify the physical key and circuit 1 before use. These are drawing checks only. First-article inspection remains required.

### D02 and D04 · Probing and recovery

The [94 measurement pairs](returns/probe-plan.csv) give positive and negative node coordinates in board mm, +Y down, including rear sites. Local pad dimensions are unrotated. Confirm accessibility under the intended fixture. The first 58 rows retain the previous nearby-ground survey. The dedicated groups add differential paths. In particular keep U501 RTN isolated from GND and use differential probes across R131, R136 and U122. Do not attach grounded clips to floating terminals. The probe sheet records photos, calibration and repeated configurations separately. See the [voltage and timing limits](Voltage.md) for measurement references, uncertainty and recovery semantics. The missing product restart and data-loss limits cannot be inferred from a test profile.

### S09 and D08 · Input decoding and firmware

The unchanged interrupt queue took [147,456 synthetic edges](results/pulses.csv) across 288 fitted timing cases. All 73,728 cycles passed through the host harness with no drop. The largest width discrepancy from rounding modeled edge timestamps to integer microseconds was 0.948 µs. That value excludes analog delay and MCU scheduling. The test also exercises the shipped queue-overflow test and the [GJP driver and file reader](results/firmware.log). The latter uses simulated controller traffic and the specific Gen2 v3.3.4 interpretation. The raw J706.3 path stores edge timing. It has no independently validated Hachi ethanol or fuel temperature calibration. No mapping was borrowed from the CAN profile.

The [integrated host suite](results/host.log) also passed the pin map check, 30 protocol tests, 43 discovered tests and the C++ analog, queue, monitor and vehicle checks. Card interruption, actual controller timing, source voltages, field calibration and installed behavior still require the specified equipment.

## Returns and controls

The supplier worksheets cover [935 deposits](returns/transfers.csv), [1,578 mask and paste faces](returns/registration.csv), [15 hole families](returns/sections.csv) and [109 courtyard pairs](returns/tooling.csv). The $100–150 price range remains a planning range. No dated quotes, feeder loss agreement, yield or warranty target was available to establish margin.

Use a separate copy of [the evidence list](returns/evidence.csv) for the 50 unresolved items. Keep the original E6 article, approval, orientation and material returns with it. No evidence list can authorize a build by itself. Preserve physical raw measurements, lot or serial linkage and signed assessments against each original acceptance criterion.

## Verification

Keep this directory alongside the original E6 engineering directory. The first check verifies the two manifests, original criteria, print checks and evidence rejection tests. The second reports missing entries in an optional separate copy of the returns. Exit 2 means evidence is incomplete. File hashes cannot establish that the measurements are authentic or pass technical review.

    python3 -B tools/check.py ../ASC-R2D-B3-E6-engineering
    python3 -B tools/check_returns.py returns

To repeat the analysis, run the following in a disposable copy with the E6 CAM Python environment, C++17 and Poppler. The geometry step needs Gerbonara, Shapely 2 and NumPy. The insert needs ReportLab. Use an empty returns directory for fresh templates. Never replace completed records with generated forms.

    E6=../ASC-R2D-B3-E6-engineering
    python3 tools/sections.py "$E6"
    c++ -std=c++17 -O3 tools/field.cpp -o field
    ./field < results/profiles.txt > results/field.csv 2> results/field.log
    python3 tools/plates.py "$E6"
    python3 tools/printcheck.py pdftotext pdftoppm
    python3 tools/pulses.py "$E6"
    python3 tools/fixture.py "$E6"
    python3 tools/assess.py "$E6"

The host suite ran in a separate copy of firmware-source using firmware/rev1/check.sh. The drawing checks ran in a copied E6 tree using tools/docs_check.py, tools/values.py and tools/check_packet.sh. The run logs are retained in results. The original manifests remain untouched.
