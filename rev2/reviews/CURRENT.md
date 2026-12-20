# GR86 Rev 2 · E9.17 redesign assignment · HOLD

**[Start the E9.17 redesign](B3-E9/e6a6e9c/PERSISTENT.md)** on `design/asc-r2d-e917-power-redesign`. [Independent review](B3-E9/e6a6e9c/INDEPENDENT.md) · [Input check](B3-E9/e6a6e9c/check_inputs.sh) · [Reproduction](B3-E9/e6a6e9c/GR86_E916_Checks_e6a6e9c.py) · [Original engineering brief](B3-E9/8d9e71d/PERSISTENT.md)

The [newer E9.16 evidence](https://github.com/tranquilWorks/gr86-cca-telemetry/blob/e6a6e9c6355325e79b450f044093fbc212917817/rev2/reviews/B3-E9/f4c8288/RESULTS.md) lives on a separate branch. Use the two inputs independently. This handoff adds no hardware revision or order approval.

## Previous E9.16 baseline on this branch

**Do not order. Replace U121 for the next engineering build.** [E9.16 results and closure tests](B3-E9/f4c8288/RESULTS.md) on `design/asc-r2d-e916-power-decision`. The physical board is still E9.13, tree `c86669ae021b219a9b6e173f3a81fd9aea3e728e`. The E9.14 manufacturing archive is unchanged and blocked. Neither the regulator trial nor the GNSS proposal is a production revision.

[Engineering overview](../qualification/E916/README.md) · [Power and recovery](../qualification/E916/power/README.md) · [Replacement study](../qualification/E916/power/REPLACEMENT.md) · [Factory and sourcing](../qualification/E916/manufacturing/README.md) · [Current inspection](../qualification/E916/operator/TRAVELER.md) · [Checks](../qualification/E916/VERIFICATION.md)

The issued circuit still limits normal writes. The smaller reservoir trial fails startup and the project recovery period rule. E9.16 adds per-target blank and write records, shutdown sequence and paired UTC gap validation. No physical qualification recorded. Two lots of 25, all factory assembly except U401 PA1616D. Keep supplier contact, purchasing, manufacturing, release and vehicle use on HOLD.

[Assignment](B3-E9/f4c8288/PERSISTENT.md) · [Incoming review](B3-E9/f4c8288/INDEPENDENT.md) · [Prior result](B3-E9/3747ddd/RESULTS.md) · [Previous index](https://github.com/tranquilWorks/gr86-cca-telemetry/blob/24a1b939ac279c402356609ba9afab049d6db987/rev2/reviews/CURRENT.md)
