# GR86 telemetry • Rev 2 E9.12

**Engineering review only. Hold fabrication, purchasing and vehicle use.** This is the B3-E9.12 logger paired with a separate Waveshare 28141 BOX. The [17 December sourcing review](../../reviews/B3-E9/3e4f6ba/jlc/offers/README.md) supplied the starting population. Electrical, fit and process checks changed the design beyond the proposed substitutions. Use the E912 artwork, parts, placement files and procedures together.

[Design and operating limits](REVISION.md) · [Limiting cases and failures](checks/limits.md) · [Reproduction](VERIFICATION.md) · [Purchasing review](sourcing/README.md) · [First article](bench/first-article/ITP.md)

## Review the board

1. Open the [21 sheets](E912-schematics.pdf) and the [assembly and routing book](E912-visual-review.pdf). Use the [schematic overlays](checks/review/schematic-overlays.pdf), [copper and film comparison](checks/review/copper-and-films.pdf) and [contact changes](checks/review/pins.csv) to compare with the sealed E9.11 baseline. Red and green differences include text and plot changes. Check connectivity against the [native pin map](checks/pin-map.csv).
2. Download and open the [offline locator](checks/review/locator.html) in a browser. Search by reference, net, MPN or JLC code. Select a result to inspect the contacts. Switch the owner population to see exactly which operation moves. The bottom view is mirrored. The [actual-size prints](checks/review/fit.pdf) have scale bars to check before trying loose parts. Use the [KiCad 9 project](cad/GR86_Rev1.kicad_pro) and [board](cad/GR86_Rev1.kicad_pcb) for dimensions. The historical file stem is intentional.
3. Start the electrical review at L121, C127/C128, the R128 distribution link and R151. The previous takeoff could meet the limit at TP122 while L121.2 exceeded it. Review the new sensing and power branches together. Then check input pickup, shutdown, latch timing, GNSS charging, the pressure path and the USB stack. The [counterexamples](checks/adverse.csv) identify conditions that can still fail.
4. Check the [full population](checks/population.csv), [44 group decisions](checks/decisions.csv), [57 reviewed positions](checks/positions.csv), [related changes](checks/related.csv) and [drawing register](tools/documents.csv). The [component model register](assembly/models.csv) identifies substitutes for physical shape. Use [the 3D view](assembly/layout-HOLD.glb) to plan access. Obtain actual drawings, samples, case and tool clearances before accepting fit.
5. Review the [plot and drill archive](checks/plots-HOLD.zip), [test netlist](checks/test.d356), [pad audit](checks/pad-audit.csv) and [placement contact landmarks](assembly/contact-landmarks.csv). No stack, stencil, machine setup, reel, shipping route or order is approved by these files.

## Build definition

Plan two JLCPCB assemblies of 25, six months apart. Every finished unit has 367 populated positions. JLCPCB sources all factory parts through its inventory, preorder or Global Sourcing. Use [the current worksheets](sourcing/README.md) to compare separate and pooled supply. Keep unconfirmed costs open. No consignment, distributor purchases on behalf of the factory or recurring repair step.

| Choice | JLCPCB | Owner |
|---|---|---|
| Preferred | [366 factory](assembly/BOM.csv) · [CPL](assembly/CPL.csv) · [manual operations](assembly/manual.csv) | [U401 PA1616D](assembly/owner.csv) |
| Signed C407 supply, assembly or shipping exception only | [365 factory](assembly/fallback/BOM.csv) · [CPL](assembly/fallback/CPL.csv) · [manual operations](assembly/fallback/manual.csv) | [U401 and C407](assembly/fallback/owner.csv) |

Keep the nine top through-hole connectors and all 356 SMT sites with JLCPCB. Solder the J1201 shell at the factory. **Never energize a board with missing or unverified R122 or R123.** C407 installation is a separate controlled manual operation after reflow. Use the same electrical and mechanical limits for both populations.

## Commissioning after approval

* Use a new [inspection record](bench/first-article/record.csv) with the [inspection and test plan](bench/first-article/ITP.md), [bench procedure](bench/first-article/README.md) and [acceptance test](bench/first-article/ATP.md). Every physical row starts blocked. Start on an isolated, energy-limited bench with the vehicle, external antenna and display disconnected. Resolve the charge-duty and protection gates before energized tests.
* Use the [unchanged software recipes](../E9/SOFTWARE.md), [image digests](../E9/checks/images/SHA256SUMS), [station v5](../E9/station/README.md) and [E9.12 evidence instructions](bench/first-article/CAPTURES.md). Hardware marking E9.12 retains profile 7. The E9.6 logger, E9.11 BOX firmware and E9.9 decoder remain paired. Keep the characterization image separate. No older board files, BOM, calibration constants or inspection results transfer to this revision.
* Verify cold start, service reset and first completed recording within five seconds. Calibrate both pressure channels together. Retest after soak, storage and power interruption. Keep CAN1 passive. R301 permits transmission electrically. Leave SJ301 open and R306 absent. Independently prove listen-only operation before vehicle integration.
* Use the [routine procedure](bench/first-article/ROUTINE.md) only after a qualified representative and documented approval of the actual build. A successful simulation or a signed quotation alone cannot release hardware.

Use [the file inventory](SHA256SUMS) with the matching repository revision. Keep subsequent supplier responses, inspection evidence and signoffs separate from the sealed analysis.
