# ASC-R2D review before ordering

**Use the package for a quote. Hold both lots of 25.** Three measurements can change the circuit or loom selection.

| What to double-check | Why it matters | Proposed fix or decision |
| --- | --- | --- |
| Scope TP122 at 8 V and 16 V input during the actual SD, BLE and switched-bank startup loads. Record source current and thermal extremes. | The normal main-rail model passes with just 1.05 mV of low-side margin. The separate 0.15→0.99 A step reaches 4.8514–5.1124 V. | If the measured load exceeds the modeled normal case, qualify the wider envelope or redesign U121 with a compensated synchronous buck. Keep 4.90–5.10 V as the acceptance window. |
| Load J701–J704 from 0 to 75 mA total. Capture TP505, connector supply-to-own-return, sensor B−A, C−A and A-to-board return together. | All 72 passive checks pass. Only 28 of 48 assumed control-loop cases pass. At the 95 mV loom-loss allowance, the modeled electrical pressure error alone reaches −3.61 psi. | Measure converter response and U501 drop first. Shorten or lower the resistance of both loom legs, qualify the crimped contacts and repeat FA29. If return variation persists, qualify remote excitation/return sensing or change the harness. |
| Identify the screen, measure its startup current and establish absolute input rating. Repeat display-branch-only faults at 9.5, 13.5 and 16 V with the logger recording. | The modeled high-line rearm margin is 0.330 V. The upper disconnect can reach 18.225 V before dynamic overshoot. | Match measured voltage, fuse pulse energy and FET temperature to the screen and parts. Change the protection setting or screen if these bounds conflict. |
| Get JLC’s written acceptance against the factory ZIP, BOM and CPL hashes. | Exact material, through-hole labor, two-sided retention, the IMU common opening and the converter’s 0.15 mm gaps affect buildability. | Resolve each exception in the quote and review the placement preview. U401 is the sole owner-installed part. |
| Demonstrate the service command on one real board and with one disconnected fixture lead. | Host flash tests preserve calibration. A real serial, GNSS/PPS, actual GR1 file and fixture fault have yet to be demonstrated together. | Save the two travelers. Complete qualification and the H2 vehicle checks before authorizing the production lot. |

Owner decisions are the screen model and loading, operating temperature, pressure accuracy and instrument uncertainty. The proposed FA29 limit is ±3.0 psi including measurement uncertainty. Use the [numerical evidence](verification/qualification.md), [first-article worksheet](verification/first-article.csv), [service procedure](assembly/serial-itp.md) and [supplier packet](production/assembly-order.md).

