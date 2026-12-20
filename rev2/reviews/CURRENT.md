# GR86 Rev 2 • E9.16 power decision • HOLD

**Do not order. Replace U121 for the next engineering build.** [E9.16 results and closure tests](B3-E9/f4c8288/RESULTS.md) on `design/asc-r2d-e916-power-decision`. The physical board is still E9.13, tree `c86669ae021b219a9b6e173f3a81fd9aea3e728e`. The E9.14 manufacturing archive is unchanged and blocked. Neither the regulator trial nor the GNSS proposal is a production revision.

[Engineering overview](../qualification/E916/README.md) · [Power and recovery](../qualification/E916/power/README.md) · [Replacement study](../qualification/E916/power/REPLACEMENT.md) · [Factory and sourcing](../qualification/E916/manufacturing/README.md) · [Current inspection](../qualification/E916/operator/TRAVELER.md) · [Checks](../qualification/E916/VERIFICATION.md)

[Explicit leakage and restart checks](../qualification/E916/power/charge/README.md) confirm normal limiting. The 14 V write shows 189 early ends, including 187 in 566 complete periods. The smaller reservoir trial fails startup and the project recovery period rule. Prove the [replacement feedback window](../qualification/E916/power/REPLACEMENT.md#simultaneous-voltage-and-ripple-test) and U153 turnoff before reissuing hardware.

The [operator flow](../qualification/E916/operator/SEQUENCE.md) locks out nonblank devices, binds each write and power-off event and checks raw reset gaps against UART, SD and F1. [Catalog leads](../qualification/E916/manufacturing/README.md#catalog-leads-and-r155-comparison) still require JLCPCB intake. No physical qualification recorded. Two lots of 25, all factory assembly except U401 PA1616D. Keep supplier contact, purchasing, manufacturing, release and vehicle use on HOLD.

[Assignment](B3-E9/f4c8288/PERSISTENT.md) · [Incoming review](B3-E9/f4c8288/INDEPENDENT.md) · [Prior result](B3-E9/3747ddd/RESULTS.md) · [Previous index](https://github.com/tranquilWorks/gr86-cca-telemetry/blob/24a1b939ac279c402356609ba9afab049d6db987/rev2/reviews/CURRENT.md)
