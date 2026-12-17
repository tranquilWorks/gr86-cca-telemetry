# GR86 B3-E9 · Profile 7 · Engineering hold

**[E9.11 dashboard and first-article verification](REVISION.md) · Engineering hold.** The unused U153 PG is grounded. U152 still drives 3V3_ENABLE.

[Four verification findings](../../reviews/B3-E9/2402935/CLOSURE.md) · [Current register](checks/240/ACTIONS.csv) · [Reproduction results](checks/240/run.txt) · [Previous verification](../../reviews/B3-E9/0192b7f/CLOSURE.md) · [Earlier routing review](ROUTING-RESPONSE.md)

Use the [E9.11 dashboard](display/EXPIRY.md) and [traveler](bench/first-article/CAPTURES.md) with the E9.6 logger, E9.9 decoder, station v5 and E9.5 PCB. The unchanged E9.8 quotation packet and F98 contact drawing remain current for supplier review. Keep sealed earlier evidence with its original procedure. Confirm the proposed 0 dBm profile, ≤240 mA module and ≤180 mA card on hardware. The 930 mA ceiling remains. A 12 V return depends on the actual cold path drop. See the [operating conditions and failure controls](REVISION.md#power-and-recovery).

Use [first-sync evidence](bench/first-article/SD-CAPTURE.md) and the [two-run display procedure](bench/first-article/trace/README.md). GR86RX10 is a separate characterization build. Use the [current image digests](checks/images/SHA256SUMS). Require [six issued interruptions](bench/first-article/trace/OUTAGES.md) in addition to the two healthy runs. Obtain fresh qualification and independent review on each representative. No synthetic result authorizes release.

[Factory sourcing](bench/procurement/README.md) · [Onboard GPS backup](bench/retention/README.md) · [Inspection and test plan](bench/first-article/ITP.md) · [Acceptance procedure](bench/first-article/ATP.md) · [Regression results](bench/results.txt)

**[Independent review response and test limits](REWORK.md)** • Hold the order for power, mechanical fit, DFM and purchasing (#52). The purchased display is the 28141 BOX. Request factory sourcing and installation of 366 parts. U401 goes to the owner. If required, [reviewed alternatives](bench/procurement/splits.txt) permit at most two more owner placements. Supplier allocation, pricing and fabrication approval are outstanding. The historical pooled estimate of $97.30 per start already exceeds the $96 allowance before 41 lines and all services.

[21-sheet schematic](E9-schematics.pdf) · [PCB and assembly review](E9-visual-review.pdf) · [KiCad project](cad/GR86_Rev1.kicad_pro) · [Candidate BOM](assembly/BOM.csv) · [CPL](assembly/CPL.csv) · [Supplier exceptions](assembly/sourcing.csv)

E9 adds the J705 powered interface, R301 and the rear FMR0H104ZF GNSS reservoir. Order nothing from this branch. The 356 SMT and 10 factory manual positions exclude the owner-installed PA1616D. The display is sold separately. Protect the unpowered CAN tap by keeping SJ301 open and R306 absent. R301 makes transmission physically possible. Verify passive operation independently.

This is a provisional routing trial using E8's six-layer rules. Supplier confirmation, keeper clearances, the 12 mm rear envelope and physical qualification remain open. The E6/E8 order and station identities do not apply.

## What to review

[Hardware analysis and unsent RFQ](HARDWARE.md) · [Logger, screen and desktop](SOFTWARE.md) · [Calibration fixture](station/README.md) · [Test record and remaining evidence](VERIFICATION.md) · [File changes from E8](changes.csv) · [Checksums](SHA256SUMS)

Use the existing removable C407 on the logger only. Expect a cold start from empty. After five minutes powered the nominal model gives 2.455 V after 30 minutes off. Cold and aged stresses can miss 2 V. Physical measurements belong in the ITP and ATP. Regulator timing residuals depend on timestep. The high-load model exceeds current and junction limits. Supplier, thermal, signal integrity, assembly and vehicle decisions are open. This is an engineering candidate. No purchase or road-use release.

Use [the schematic](E9-schematics.pdf) for circuit review, [the assembly and copper views](E9-visual-review.pdf) for orientation, [the numbered contact landmarks](assembly/contact-landmarks.csv) for machine placement review and [the display harness drawing](HARDWARE.md#wiring-drawing--h2-display-accessory) for wiring. The [plot archive](checks/plots-HOLD.zip) is the electrical comparison input. No supplier-specific rotation correction or fabrication approval is implied. Preserve the earlier [E8 baseline](../E8/README.md).
