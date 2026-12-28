# C407 selection and backup reserve

**Keep Eaton PHV-5R4V474-R.** Its vertical pack fits the existing drawing, has an explicit polarity and keeps one assembly choice in the [BOM](../order/BOM.csv). Factory selection is open. The [last authenticated review](../../../briefs/E923/README.md) excluded C407 despite a catalog indication. There is no authenticated session for this issue. The only exception worth pricing is the same two leads installed by the owner if the factory declines them. A bare C407 site is never a working configuration.

## Package decision

| Candidate | Public indication / preorder floor on Dec 28 UTC | Reason |
|---|---|---|
| [C2620686](https://jlcpcb.com/partdetail/C2620686) | 3 / 2 | Exact [Eaton vertical PHV](https://www.eaton.com/content/dam/eaton/products/electronic-components/resources/data-sheet/eaton-phv-supercapacitors-cylindrical-pack-data-sheet.pdf#page=2), 0.47 F, 5.4 V, −40 to +65 °C. Manual solder listing with zero listed loss. Two needed. Confirm PCBA eligibility, shipping and handling before counting either. |
| [C5251033](https://jlcpcb.com/partdetail/C5251033) | 566 / 7 | CDA CHT-5R5L474R-TW, 5.5 V. Listing says D9 × L27 mm, at odds with the [CHT drawing and table](https://en.cda-cap.com/wp-content/uploads/2025/09/EN_Bus_Elx_DS_4037_CHT_Series.pdf#page=3). The family rating to +85 °C is attractive. Exact DA construction, leakage at first use, assembly and shipping are unconfirmed. |
| [C27636819](https://jlcpcb.com/partdetail/C27636819) | 50 / 5 | /CA denotes wired terminations. A catalog body size cannot qualify the lead form. Reject. |

[Rear drill pattern](holes.csv) in front coordinates with +Y up, in mm. Positive pin 1 at (42.08, 4.57), negative pin 2 at (30.28, 4.57). The 2.60 lands have 1.50 finished holes. For simultaneous free insertion, use the [regular finished-hole and position limits](https://jlcpcb.com/capabilities/pcb-capabilities) and allow both hole centers to move apart by 0.075 each. Center the part between the holes. Radial spare along the pitch axis is half of minimum hole minus maximum wire minus worst differential pitch error.

- Eaton 11.8 ±0.5 pitch, 0.50 ±0.02 wire. (1.42 − 0.52 − 0.50 − 0.15) / 2 = **0.125 mm**. Long lead positive. If each axis can move independently, also allowing 0.15 mm relative transverse shift leaves 0.116 mm. Check actual hole finish and coplanarity.
- CDA DA 11.5 ±0.5 pitch, 0.60 ±0.05 wire. (1.42 − 0.65 − 0.80 − 0.15) / 2 = **−0.090 mm**. Its maximum body is 17 × 9 × 15.5 mm. Even a pitch change leaves 1 mm too much height. Do not force the leads, relax the enclosure limit or invent a dual footprint.

The Eaton maximum 17.3 × 9.0 × 14.5 mm body uses the entire assigned height. Centered on the holes, the XY box spans 27.53–44.83 and 0.07–9.07. That leaves 0.93 mm to the nominal board edge, 0.73 mm at 0.20 trim alone. Rear TP303 at (26.8, −2.4) is 2.58 mm from the box and [2.218 mm from the courtyard](../order/test-points.csv). Verify seating, sleeve, vent space, lid clearance including stand-off, nonconductive restraint, vibration, body displacement and loaded probe access on actual parts. Reject a lid or restraint bearing on the vent. Verify cell temperature remains ≤65 °C at the 60 °C pilot ambient. Only 5 °C separates those values.

## Electrical check

[Sheet 5](../Schematic.pdf#page=5) routes PRE_BUS through R401 to GPS_VIN. CORE_RAILS_GOOD enables [U405 TPS70936QDBVRQ1](https://www.ti.com/lit/ds/symlink/tps709-q1.pdf). Its 3.6 V output feeds R413 180 Ω, C407 and then R412 330 Ω to [U401 PA1616D](https://www.adafruit.com/product/5186) pin 4. R414 1 MΩ and C409 4.7 µF sit on the regulator side, C406 100 nF on the receiver side. U403 supplies the main receiver. The [calculation and transient deck](c407.py) adapt the [original check](../../E921/auxiliary/hold.py) and assert the connections and nine MPNs against the exported netlist.

The regulated envelope 3.42–3.78 V reserves 180 mV each way. The regulator's 1% term plus 10 mV line and 50 mV load terms total 96 mV in the specified conditions. Verify at the actual low load, shared R401 drop, temperature, EN transitions and dropout. Empty-pack current ≤3.78 / 171 = 22.11 mA, ≤83.6 mW in the 250 mW R413. Separately allow up to 27.72 µC for 7.332 µF of C409 at 3.78 V. R413 does not limit that pulse. Check U405 stability with actual capacitance at bias (target ≥2.2 µF effective, ≤47 µF, ESR ≤0.2 Ω), ramp, current limit and partial input bias. The rail transitions assume regulation. Capture startup dynamics separately.

Use 300 s powered with 298 s of effective charge and 1,800.025 s off, 189 Ω charge, 340.89 Ω feed, 0.8 Ω series resistance and 0.2961–0.7943 F (−10/+30% initial followed by ±30% aging). Assume 45 µA receiver, 150 µA pack, 10 µA board. These are **qualification ceilings**. The receiver's 18 µA at 3 V, Eaton's 13 µA after 100 h, AC ESR and TI's typical 100 nA at 3 V with VIN and EN zero cannot guarantee them. The 990 kΩ bleed consumes up to 3.82 µA, leaving 6 µA modeled for reverse and surface leakage. Test early hot leakage and the intermediate bias states as well as a long soak.

For an empty start the conservative cell voltage after charge is (3.42 − I × 189.8) × (1 − exp(−298 / (189.8 C))). Subtract I × 1800.025 / C, the ESR drop and receiver drop through R412. The result is concave in 1/C, so check both endpoints. The separate transient network includes the bleeder and local capacitors. Read [all 20 cases](backup.csv), including failures, in volts.

| At 0.2961 F, µA in receiver / cell / board | Analytic minimum | ngspice minimum | 2.05 V floor |
|---|---:|---:|---|
| 45 / 150 / 10 | 2.10253 | 2.11207 | +52.53 mV conservative |
| 45 / 165 / 10 | 2.00850 | 2.01835 | Fail |
| 55 / 150 / 10 | 2.03644 | 2.04618 | Fail |
| 45 / 150 / 30 | 1.97716 | 1.99087 | Fail |

The budget case rejoins at 2.17459 V after 1.975 s. The modeled passive rail ceiling of 3.78 V leaves 470 mV to the 4.25 V upper limit. At minimum C, about 218.42 effective seconds are needed from empty, 163.08 after the first outage. A 60 s return with 58 effective seconds can end the next outage at **1.669 V**. Repeat the full 300 s qualification cycle. Check automatic cold acquisition and a timestamped gap after short cycles. Never promise a hot start there.

Run from the issue folder with KiCad CLI, Python 3 and ngspice 39. Use the checked CSV for comparison. Complete the [instrumented tests](../BENCH.md) on both assemblies.

```sh
kicad-cli sch export netlist --format kicadxml -o /tmp/E923.xml cad/GR86_Rev1.kicad_sch
python3 checks/c407.py /tmp/E923.xml
```
