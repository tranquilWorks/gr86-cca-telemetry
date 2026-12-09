# Build the ASC-R2D candidate from the ASC-R2C review

**Assignment for the local agent:** Implement the next Rev 2 board in native KiCad and firmware, regenerate its factory order package, and push the candidate and its evidence on `design/asc-r2d-remediation`. Carry each finding below through design, implementation and verification. Finish the work available offline even while JLC answers or hardware is pending. Return the candidate commit, manufacturing files and specific open decisions so the owner can request an independent re-review.

**Current follow-up for PWR-E2.** Use the [U121 timing handoff](../ASC-R2D-U121-timing.md) for the next local engineering pass. It starts from the routed ECO and defines the offline and first-article closure criteria.

## Product to deliver

- Two factory assemblies of 25 boards per year. For each build JLC fits the ESP32-S3-WROOM-1-N8R2, connectors, fuses and all components in the machine/through-hole population. U401 PA1616D is the sole owner-soldered item. The normal owner workflow is incoming inspection, U401 installation, fixture flash, serial calibration and ITP. Avoid production bodge wires, hand-fitting shortages and per-board component tuning.
- Preserve the H2 ASC harness, passive vehicle CAN1 with open R301/R306, separate expansion CAN2, GNSS/PPS and antenna, onboard SD recording with the phone absent, RaceChrono BLE, IMU, USB/RS485, independent display cutoff and four shared sensor ports. Carry software calibration with each serial. Version the firmware profile if a pin, interface or persisted-data contract changes.
- Carry forward 4.90–5.10 V on the main 5 V rail and board-side sensor excitation, 4.75–5.25 V at the remote sensor with 75 mA total shared load, and continuing recording and valid healthy oil readings during display-only disturbances. Preserve the supported display and input range. List and submit any proposed product-limit change to the owner with its consequence, while pursuing a design that meets the original intent.

## Start from the correct board

Use a fresh worktree or clone on `design/asc-r2d-remediation`. Its starting point includes design `cb42716f9a52e11161cc26bf2aa5da7bcbe7226b` and review `fe8f88940aa5464e02c6d477477019cc4c2cdf1d`. R2C lives in `rev2/ASC-R2C/`. The files directly under `rev2/cad/`, `rev2/manufacturing/` and `rev2/production/` belong to an older candidate. Start the editable R2D issue at `rev2/ASC-R2D/` from the R2C sources, retaining the sealed R2C for comparison. Use the root `firmware/rev1/` for firmware edits and maintain compatibility with existing R2C hardware as applicable. Treat `ASC-R2D` as the new board/drawing identifier. Keep the physical harness revision and firmware profile independently versioned.

From the repository root, verify the starting issue and read the failed cases before copying any inputs. Re-create derived output in the new issue from the edited source. Ensure the candidate and all referenced Gerbers, BOMs, CPLs, firmware images and manifests identify the same revision.

```sh
(cd rev2/ASC-R2C && sha256sum -c --quiet SHA256SUMS)
git diff --stat cb42716f9a52e11161cc26bf2aa5da7bcbe7226b..fe8f88940aa5464e02c6d477477019cc4c2cdf1d -- rev2
```

[Independent review and evidence](README.md) · [R2C design record](../../ASC-R2C/README.md) · [Original four concerns](../../ASC-R2C/HUMAN-REVIEW-BEFORE-ORDERING.md)

## Work order

| When | Implement | Completion evidence |
|---|---|---|
| 1. Before choosing parts | Reproduce the failing core envelope, the possible supervisor reset, the copper/pressure margin and the high-line display recovery. Add failing tests for each. Agree design inputs for intended screen draw, enclosure temperature, sensor accuracy and measurement uncertainty. Where an owner value is missing, record a proposed range and run sensitivities in parallel. | One reproducible baseline with per-case values, schematic nodes and unmet limits. Show the expected failures before applying fixes. [Power and sensing](remediation/power-and-sensing.md) · [Display and firmware](remediation/display-firmware-and-itp.md) |
| 2. Before routing | Select a core regulator/network that passes static error and dynamic corners, cover U202 across temperature, and solve display rearm/fuse coordination. Budget all four sensor ports at the minimum copper thickness that will be ordered. For each changed part identify its exact MPN, footprint and supplier path for both lots. | One selected circuit with worst-case margins, sourceable part numbers and a defensible fallback. Commit native schematic edits, values, model inputs and part selection together. [Sourcing instructions](remediation/sourcing.md) |
| 3. Layout and quote | Route the selected circuit, fix R1402, pin the finished stack and fit tolerances, close the IMU/converter mask and stencil issues, verify factory assembly on both sides and run the formal checker with negative controls. | A revision-marked native board and reproducible Gerber/drill/stencil, BOM, CPL and comparison package. Include flagged references and exact questions for JLC. [Fabrication and assembly](remediation/fabrication-and-assembly.md) · [Assurance findings](remediation/assurance.md) |
| 4. Firmware and ITP | Implement and test recovery after upstream display cutoff, downstream overload, manual OFF and SD interruption. Prepare separate blank-board and calibration-preserving update flows. Translate each hardware claim into fixture stimulus, probe location, limits and an observable pass result. | Firmware from the editable source, matched archive, binary digest, host results, first-article worksheet and short repeatable production test. [Display, storage and ITP](remediation/display-firmware-and-itp.md) |
| 5. Independent review and build | Return the verified candidate and order packet. Obtain JLC's written dispositions for the exact package. If the remaining electrical question needs a board to resolve, record the hypothesis, measurement and competing outcomes and request an instrumented engineering build at the smallest supported quantity. | Separate statuses for local verification, JLC acceptance, first-article results and production release. Authorize the lot of 25 only after its applicable gates close. Repeat material and incoming verification for the next lot. |

Follow the [regeneration instructions and runnable entry points](remediation/regeneration.md) on the local agent’s machine. The old replay can exit successfully while the 5 V rail is failing. The candidate’s local-design verdict must exercise the actual power model, material list, pad checker and firmware used for that board.

## Produce the factory order and test package

1. Include a single link to the candidate’s editable project, exported schematic, dimensioned fab drawing, 1:1 fit, assembly and orientation drawings, native films, **factory** films, IPC-D-356, drill/slot map, BOM, CPL and owner-install list. Include a change list from R2C, both-side overlays, MPN/land decisions and a footprint-by-footprint assembly preview checklist. Identify which ZIP goes into the order form. Hash the actual submission files.
2. Prepare a quote worksheet for the engineering batch and for **25 now + 25 later**. Give JLC the finished four-layer stack and tolerances, drill and connector tolerances, both fine-pitch copper/mask/paste details, through-hole services, rear-side retention, inspection needs and exception for U401 top paste. Request exact material allocation, loading allowances, lead time, reference-by-reference substitution approval and pricing with factory labor, fees and freight broken out. Check the quantities against the PCB serial count plus attrition. Preparing the packet lets the owner seek a quote before any purchase.
3. Link command lines, tool versions, model parameters, raw results and measurement tables. For each outlier supply the original failure, candidate change, evidence path, measured or predicted worst value, limit, margin, and remaining supplier/physical action with owner. For a failed case include the next design change. Keep historical results associated with their original revision.
4. Convert the existing FA01–FA35 worksheet into a usable first-article procedure, preserving applicable tests and identifying each test as design qualification, per-lot or per-serial. Include a fixture hookup, supply limits and known loads, software commands, calibration method and a result sheet. For every production serial use the short FA32 functional ITP, capture board/loom/firmware IDs, calibration, GNSS after U401 installation and a readable recorded session. Perform destructive or extended characterization on qualification units. The owner needs a repeatable programming/test operation on routine batches.

**Make the routine operator workflow demonstrable.** Provide a single documented factory flash/ITP entry point that accepts a serial and fixture port, verifies image identity and readback, applies the existing serial calibration, reads back the saved values, runs the fixture-supported loopbacks and parses a real test recording. It should stop on a mismatched board or failed check, explain the failing reference or interface, and save a per-serial traveler with numeric measurements, calibration, version and result. Reuse the existing readers, CLI and test pads. State the minimum fixture equipment and which stimuli genuinely need an operator (for example, an external GNSS signal). Demonstrate the command on one known-good unit and one deliberate benign fixture fault before using it for 25. Reserve full pressure-reference, thermal and vehicle characterization for qualification except where the approved serial calibration requires an individual measurement.

## Release decisions

| Decision | Minimum evidence |
|---|---|
| Ready to request JLC DFM/quote | Editable, routed and revision-marked candidate, coherent upload set, known deviations and dated material worksheet. The quote can proceed while first-article tests await hardware. |
| Ready to propose an engineering build | Candidate-specific model and DFM results, identified unresolved risks, supplier-accepted physical build process and materials, instrumented procedure with decision limits, and owner authorization for that quantity. |
| Ready for 25 | Electrical requirements closed with corner analysis correlated to the bench, physical pressure accuracy and display/storage continuity demonstrated, supplier acceptance tied to exact package, critical formal findings dispositioned, fit/harness checks complete, and serial flash/calibration/ITP proven. Record any deviation and its authorized scope. |
| Second run | Refresh exact MPN stock and PCN/PDN status, confirm the same accepted stack, stencil, processes and firmware, reprice the 25, and requalify any changed material or process according to its impact. |

The local-agent handback should start with the candidate commit and links to the order ZIP, BOM/CPL, verification summary and still-open decisions. The owner can then assess an actual board revision and see precisely which claims have reached hardware.
