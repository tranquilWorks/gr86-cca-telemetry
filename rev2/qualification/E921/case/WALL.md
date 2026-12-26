# E9.21 enclosure and cooling · HOLD

**Require an independently validated heat path before accepting the enclosure.** Retain the [mechanical analysis](../../E920/case/README.md) as a constraint on mounting, tolerances and travel. The proposal is a removable, insulated spreader on both faces. No chassis or vehicle cooling credit has been verified. Keep the radios, antenna, wiring and connector sweeps clear. Remove the shrouds for inspection, programming, service and owner GNSS installation.

The [solver](wall.py) uses the six-layer E9.21 native extraction, 903 bores, and each side's actual mask and ink from the archived [CAM](../quote/CAM-HOLD.zip). All [237 projections](fit-HOLD.csv) retain the connector, mounting and GNSS keepouts at the guarded 0.5 mm XY check. Check Z and tool access separately with the actual hardware. The [dual-face readback](mask.py) compares the [supports](supports-HOLD.csv) and identifies [five local changes](changed-HOLD.csv) in clearance to a surface land. No prior hole or fill recommendation is a supplier approval.

The calculation retains both [heat budgets](../../E920/thermal/loads.py) and all seven lead splits, with another 14 mW applied continuously at each of R203 and R1407. This is an adverse constant source. Use 60 °C local ambient. Hold the U201 package path at 35 K/W. The comparison uses 3 mm aluminum at 120 W/m·K, two external bond regions at 5,000 W/m²·K, clipped contact overlap after registration, and a common wall. Use the complete [matrix](wall-HOLD.csv) with [balance residuals](balance-HOLD.csv).

| Housing | Gap and air W/m²·K | Wall K/W | D1111 K/W | Inside limits | Least spare K |
|---|---|---:|---:|---:|---:|
| End lands | 3 and 10 | 1.0 | 50 | 0/14 | −5.950 |
| Local lands | 3 and 10 | 1.0 | 50 | 0/14 | −4.468 |
| Local lands | 15 and 15 | 0.5 | 50 | 14/14 | +1.728 |
| Local lands | 15 and 15 | 0.5 | 65 | 14/14 | +0.831 |
| Local lands | 15 and 15 | 0.75 | 65 | 13/14 | −0.046 |
| Local lands | 15 and 15 | 0.5 | 75 | 11/14 | −1.924 |

[Conditional 35/65 cases](paths-HOLD.csv) require a wall carrying up to 4.429 W at 62.215 °C. The U201 and D1111 package and joint budgets after the insulation and post are 8.414 and 19.501 K/W rounded up. Use the full values before rounding. D1111 lead, U201 land and C407 pad reach 99.169, 83.274 and 80.407 °C. U121 retains 4.071 K/W against 43.4. Allow for actual body-to-land rise, thermal stack, component losses, duty, distribution, contact aging and instrument uncertainty. Sub-degree model slack is insufficient to claim margin in the car.

For a discriminating test use the proposed mounting points, worst registered contact areas, positive stops and the actual receiver and cable clearances. Measure both paths under simultaneous rated heat with independent junction estimates, lead temperatures, capacitor body, fuses, installed ambient and wall temperatures, dissipated power and air flow. Verify force, joint travel, insulation, humidity, electrical leakage into high-impedance nodes and vibration before assigning thermal credit. Reject any stack exceeding the thermal limits after uncertainty, and any assembly relying on PCB flex for preload. A modeled 0.75 A display workload does not qualify branch electrical limits.

From E921, run `"$CAM" -B case/wall.py "$NATIVE_EXTRACT"` using a fresh K9 board JSON from the design replay. The input signature is checked before solving. The [power review](../power/README.md) and [factory gates](../factory/CATALOGUE.md) remain independent.
