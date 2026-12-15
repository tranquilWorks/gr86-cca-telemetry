# GR86 B3-E9 · Profile 7 · Engineering hold

**Three open gates** • [RB1 test board and leakage limits](bench/retention/README.md) · [Quotation schedules and cost update](bench/procurement/README.md) · [First-article checks](bench/first-article/README.md) · [Regression results](bench/results.txt)

RB1 is a separate bench design. E9 still fails first-crank retention. The expanded 50-start historical estimate is $97.30 per logger for 115 material lines, above the $96 allowance before the other 41 lines, fabrication or assembly.

[21-sheet schematic](E9-schematics.pdf) · [PCB and assembly review](E9-visual-review.pdf) · [KiCad project](cad/GR86_Rev1.kicad_pro) · [Candidate BOM](assembly/BOM.csv) · [CPL](assembly/CPL.csv) · [Supplier exceptions](assembly/sourcing.csv)

E9 adds the J705 powered interface, R301 and the rear FMR0H104ZF GNSS reservoir. Order nothing from this branch. The 356 SMT and 10 factory manual positions exclude the owner-installed PA1616D. The display is sold separately. Protect the unpowered CAN tap by keeping SJ301 open and R306 absent. R301 makes transmission physically possible. Verify passive operation independently.

This is a provisional routing trial using E8's six-layer rules. Supplier confirmation, keeper clearances, the 12 mm rear envelope and physical qualification remain open. The E6/E8 order and station identities do not apply.

## What to review

[Hardware analysis and unsent RFQ](HARDWARE.md) · [Logger, screen and desktop](SOFTWARE.md) · [Calibration fixture](station/README.md) · [Test record and remaining evidence](VERIFICATION.md) · [File changes from E8](changes.csv) · [Checksums](SHA256SUMS)

The routed reservoir misses first-crank retention. The two-stage study is a possible redesign, outside this CAD. The voltage model passes its programmed cases but timing margin approaches zero, and the hot-load model exceeds the junction target. Supplier, thermal, signal integrity, assembly and vehicle decisions are open. This is an engineering candidate. No purchase or road-use release.

Use [the schematic](E9-schematics.pdf) for circuit review, [the assembly and copper views](E9-visual-review.pdf) for orientation, [the numbered contact landmarks](assembly/contact-landmarks.csv) for machine placement review and [the display harness drawing](HARDWARE.md#wiring-drawing--h2-display-accessory) for wiring. The [plot archive](checks/plots-HOLD.zip) is the electrical comparison input. No supplier-specific rotation correction or fabrication approval is implied. Preserve the earlier [E8 baseline](../E8/README.md).
