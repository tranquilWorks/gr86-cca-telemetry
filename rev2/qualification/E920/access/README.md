# E9.20 secondary solder access

**Both lots remain on HOLD.** These are conditional projections on the [issued board](../cad/GR86_Rev1.kicad_pcb). Request a fixture and process review before committing to the assembly. JLCPCB would perform all 52 secondary joints after both SMT passes. The owner would add only the PA1616D.

## Joint clearance

The [joint table](secondary-HOLD.csv) reconciles all [52 plated contacts](../checks/manual-joints-HOLD.csv) on the face opposite insertion. Forty-six require rear access. The two C407 leads and four J1201 shell stakes require front access. The [process table](../factory/process-HOLD.csv) and [unsent inquiry](../factory/RFQ.md) remain in force.

* Coordinates in mm follow board X right, Y down. Negative coordinates are intentional. Directions are counterclockwise from +X in the **unmirrored front view**. A direction identifies a point on the annulus. It does not specify tip tilt, rear-side machine coordinates or the angle of insertion.
* Recreate the [KiCad extraction](../design/replay.sh) without refill. Check both KiCad versions for the same solder mask opening shapes. Use the actual copper pad polygons, the nominal drill or obround and the intended opening to project exposed rings. For each joint, include all other pad and hole outlines on the solder side, all other mask openings and the [continuous placement sweep](../factory/body_screen.py) of all bodies on that side. Keep the later PA1616D placement in this conservative screen.
* Test rays at 15° increments. At each ray, measure the midpoint from the nominal drill edge to the exposed outer edge. Require more than 60 µm nominal clearance to the inner and outer boundaries. Select the point furthest from foreign obstacles. Retain independent radial sensitivities for landing within the exposed ring and for projection of the tool envelope. These are proposed fixture studies. Supplier capability remains unknown.
* The 50 µm combined radial landing allowance leaves at least **46.041 µm**. At 100 µm all four USB stake positions have zero or negative reserve, worst **−3.959 µm**. Bound drill and mask registration, etch, thermal distortion, protrusion, tool repeatability, profile extraction error and ring wetting together. Measure actual openings and position after assembly.
* With 0.50 mm projected tool radius plus 0.10 mm combined allowance to foreign obstacles, all 52 selected points have positive reserve. The smallest is **+0.746849 mm** at J1201 S1 (23.82, −3.22) toward R162.1. A 1.50 mm radius plus the same allowance misses there by **0.253151 mm** and at J203.2 by **0.060 mm**. Require a qualified small contact profile at those sites. The candidate points exclude interference with neighboring shapes only. Verify the actual interface to the intended pin and plated barrel separately, including solder feed, fixture travel, angle, shaft, tip wear, heat transfer, solder spread, underside supports, panel rails, tool access around the edge and inspection line of sight.

| Local review | Limiting projection | Proposed check |
|---|---|---|
| J706.7 beside D1001.2 | 0.322592 mm nominal land gap | Check the remote contact at 135°. Avoid sweeping the tip toward D1001. |
| J706.6 beside D1001.1 | 0.380142 mm nominal land gap | Check the remote contact at 225°. Both selected points retain 1.620227 mm to the nearest obstacle before tool allowance. |
| J701.1 beside D501 | 0.897295 mm from land to swept body | Verify rear access and inspect D501 after secondary solder. |
| J1201 beside R1207 | 0.503600 mm from stake land to swept body | Confirm front-only access and optical visibility at both stake lengths. Require all four apertures dry. |
| C407.2 beside C168 | 0.621602 mm from land to swept body | Use the qualified floating fixture and polarity support. Keep the capacitor out of reflow. |

Moving D1001 increased the J706.7 nominal land gap by 0.108891 mm and J706.6 by 0.090907 mm. The earlier 0.213701 and 0.289235 mm results remain adverse controls. Keep both previous contact directions when equal-clearance choices arise.

## Placement

The [body pairs](placement-HOLD.csv) use the [model landmarks](../factory/landmarks-HOLD.csv) and verified STEP sources. The radial calculation allows both parts independent ±50 µm per axis and ±1°, then ±100 µm and ±2°. The continuous polygon sweep encloses the latter translations and rotations, including arcs between samples. The broad radial result at C405/L121 remains adverse at −0.058171 mm. The tighter geometric enclosure leaves +0.126833 mm. Preserve both results.

The continuous spares are +3.816774 mm at J706/R1215, +0.945390 mm at J706/R1214 and +0.184042 mm at C407/R151. Confirm actual package, cable and mating latch gauges, shock loads, [connector tolerances](../factory/CONTACTS.md), tool proof, restraint, solder process and shipping approval before using these projections. Nothing here qualifies the parts or creates assembly coordinates.

## Replay

Run `bash access/replay.sh` from E920 with the same pinned `PY`, `K9`, `K10` and `CAM` as [native verification](../design/replay.sh). The [checker](secondary.py) binds the CAD, parts, extraction, manual joint list and model landmarks. It compares both tables and exercises 11 altered joint, position and mirror controls. Use `--write` only for deliberate draft regeneration after verifying the inputs.
