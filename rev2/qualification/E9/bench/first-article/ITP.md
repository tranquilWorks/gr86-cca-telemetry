# B3-E9 inspection and test plan

Use this plan for first articles and repeat the unit checks on every serialized build. Physical tests start when hardware exists. They do not block completion of the design task. Supplier DFM, purchasing approval and technical acceptance remain separate decisions.

Start a traveler from [record.csv](record.csv) and a fresh [evidence directory](README.md) per unit. Enter the serial, lot, build and selected factory and owner lists, firmware hashes, harness revision, operator, date and instrument IDs with calibration expiry. Mark each row PASS, FAIL or BLOCKED, attach raw evidence and record observed limits including uncertainty. Keep failed data through rework. Assign a new run ID for each retest.

| ID | When and owner | Inspection or test and disposition |
|---|---|---|
| I01 | Each lot, purchasing and manufacturing | Before ordering, close [power, DFM and fit decisions](../../REWORK.md) and reconcile exact parts and allocation, quote, tolerances, stack, IMU stencil and USB coupons against [RFQ](../procurement/RFQ.md). Match signed factory plus owner counts to 367. Reject substitutions or more than three owner placements. Verify pick rotations, drawing, pin 1 and selected paste pair. Require human layout, schematic, CAM and BOM review. |
| I02 | Each unit, receiving | Record lot markings, orientation, solder quality, exposed pad inspection and connector keying. Compare fitted references and omissions against the chosen split. Check U401 antenna clearance and C407 polarity, post-reflow process and rear clearance. Inspect mounting and strain relief. |
| I03 | Each unit, technician, unpowered | Fit missing owner positions. Inspect R122 1.33 kΩ and R123 15.8 kΩ exact grades, joints and feedback continuity before any powered test. Check supply shorts, ground returns, R301 continuity, SJ301 open and R306 absent. Compare harness to [mating faces](../../HARDWARE.md). Verify no crossed wires or shorts, hot display loop ≤0.20 Ω. |
| I04 | Each unit, electrical lab | Use a current-limited isolated supply. Check input, regulated rails, ripple, reset, interlocks and branch current before adding loads. Abort on unexpected current, instability, heating or backfeed. Capture TP404, R412 both sides and TP405. Verify C407 charges with correct polarity and isolation on power loss. Capture R401-open isolation only on a depowered, reconfigured first article. |
| I05 | Each unit, station | Verify both image hashes, profile 7 and H2 identity, board serial and media. Follow the [station procedure](../../station/README.md) with a commissioned fixture. Store pressure calibration, CRC and independent verification after reboot. Check IMU orientation, storage, passive CAN, screen, phone and navigation startup. |
| I06 | First article per build change, qualification lead | Complete [ATP](ATP.md) before extending qualification to a lot. Repeat affected rows after any part, process, software, load, enclosure or harness change. |
| I07 | Each unit, reviewer | Check operator records, calibration, traces and any deviations. Sign with date, disposition and scope. Quarantine any open failure or missing required result. A design issue closure never marks a unit accepted. |

Record limits and actual readings separately. Do not copy simulated values into a traveler. The engineering candidate has no signed physical record.
