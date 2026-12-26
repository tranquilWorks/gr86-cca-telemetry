# U501 timing capacitor qualification

**HOLD for differential charge, leakage and discharge evidence.** Keep the 10 + 4.7 µF pair pending lot data. It has the strongest supported combination of timing and current reserves among the simple options tested. Some realistic deratings fail. The [electrical ledger](sensor_bank.py) derives required behavior from the [three-second clock and signed inrush limits](OIL.md). It never certifies either marked part by calculating nominal capacitance.

## Exact components

| Item | Published conditions | What remains unknown |
|---|---|---|
| C501, [KEMET C0805C106J8RACAUTO](https://www.tme.com/Document/2b76ced4b7fb8971849fdda2a9093492/C0805C106J8RACAUTO.pdf) | 10 µF ±5%, X7R 10 V, 48 h referee, 3% loss per decade hour, 10 MΩ. The [series specification](https://content.kemet.com/datasheets/KEM_C1023_X7R_AUTO_SMD.pdf#page=5) assigns 1 kHz and 1.0 ±0.2 Vrms for this value. | Differential charge at the U501 slope, low AC amplitude behavior, simultaneous temperature and ageing, hot leakage |
| C533, [Samwha CS2012X7R475K250NRE](https://robu-prod-media.s3.ap-south-1.amazonaws.com/uploads/2024/09/C513766.pdf#page=2) | 4.7 µF ±10%, X7R 25 V, 1 ±0.1 kHz and 1 ±0.2 Vrms on the part sheet. Insulation exceeds 10.6 MΩ after the rated test. The [conditioning instructions](https://robu-prod-media.s3.ap-south-1.amazonaws.com/uploads/2024/09/C513766.pdf#page=7) include a 24 ±2 h rest after heat treatment. | No part-specific ageing rate or guaranteed low-slope transfer recovered. Use 24 h as a comparison anchor and test 0%, 3% and 5% per decade, with [separate reference times](sensor-oil-age-HOLD.csv). |

The [TPS26600](https://www.ti.com/lit/ds/symlink/tps2660.pdf#page=7) ramp uses OUT gain 23.75–25.5 relative to the dVdT pin. Under 5.15 V differential the nominal handoff voltage could reach 216.842 mV. Include 0–220 mV for the slope, then measure the pin until long after handoff and through shutdown. Do not extrapolate the gain relation to a guaranteed final stored voltage. A 220 mV excursion uses 2.2% of C501's rated DC voltage and 0.88% of C533's. That fact does not constrain the dielectric transfer at a different amplitude, field history or timescale.

The [leakage study](sensor-oil-isolation-HOLD.csv) gives 42.14 nA at 216.84 mV from the two room-temperature test resistances in parallel under an ohmic approximation. Add the independent board term. One-fifth insulation and +50 nA contamination already exceed the +250 nA allowance. For each approved part and lot measure the pin and fixtures together. Bound all effective charging current, including displacement and any fixture injection, from 3.75 to 5.55 µA. Separate capacitive charge from leakage by dwell or paired charge and discharge at matched conditions.

## Transfer calculation

Apply initial tolerance individually, age the two parts separately, then apply thermal excursion and evaluate the voltage and amplitude response. For the first sensitivity use the ratio 1 − r log₁₀(t / t₀) to the part's reference. The [ordered window calculation](sensor-oil-window-HOLD.csv) also normalizes to a one-hour curve and tests a compounded factor. These extrapolations are sensitivities. A reflow or severe heat excursion can restore some or all earlier capacitance through [thermal de-ageing](https://product.tdk.com/en/contact/faq/capacitors-0046.html). No fixed reset temperature is assumed for these installed two parts.

The following bounds include both signs of the full X7R temperature excursion and the nominal referee model with a 3% Samwha rate assumption. They precede the remaining conversion from an AC LCR reading to a slow ramp.

| Hours since joint thermal reset | Lower µF | Upper µF | Common transfer needed for fresh minimum | Common transfer allowed by upper bound |
|---:|---:|---:|---:|---:|
| 1 | 12.22666 | 18.87571 | 91.603% | 97.480% |
| 24 | 11.74342 | 18.12955 | 95.373% | 101.492% |
| 48 | 11.63803 | 17.96681 | 96.236% | 102.411% |
| 336 | 11.34215 | 17.50993 | 98.747% | 105.083% |
| 87,660 | 10.49611 | 16.20356 | 106.706% | 113.555% |

The 10-year row tests the **9.40 µF** endurance floor separately, requiring 89.557% transfer. Ten years is a diagnostic age. The 11.20 µF fresh limit applies at initial acceptance, with the actual time since assembly or rework recorded. Both conditions require ≤18.40 µF. The [partial de-ageing probe](sensor-oil-deage-HOLD.csv) includes independently restoring each part. At ten years with a one-hour thermal restart, restoring C501 alone gives 17.99409 µF upper, restoring both gives 18.87571 µF. A wait after assembly alone cannot substantiate operation after later heating.

The [nonlinear charge challenge](sensor-oil-profile-HOLD.csv) applies independent amplitude ratios and quadratic differential loss through 220 mV. It integrates each C(V) to obtain Q and checks instantaneous slope separately. A 2% loss in C501 and 1% in C533 at the upper endpoint retains +88.36 µA to 79 mA at the 48 h corner when no amplitude loss applies. Adding 20% amplitude loss to C533 alone misses by 112.84 µA. A common 20% amplitude loss with 2% endpoint loss in each misses by 689.01 µA fresh and 9.12 µA against the separate endurance load. The curve shapes are test functions. No supplier curve is assigned to the fitted parts by analogy.

## Alternatives and why they stop short

* The [existing fraction challenge](sensor-oil-inherited-HOLD.csv) has no common marked value for the new gates. At 35% retention the fresh value would need at least 32.0 µF. At 147% the upper bound permits 12.52 µF. The [ratio proof](sensor-oil-ratio-HOLD.csv) retains that empty intersection and the still wider 20–156% challenge.
* [KEMET C0805C475J3RACAUTO](https://search.kemet.com/download/specsheet/C0805C475J3RACAUTO) in place of C533 would tighten tolerance to ±5%, establish a 48 h reference and 3% rate, and raise the room test resistance to 21.3 MΩ. It has a [JLCPCB identity](https://jlcpcb.com/partdetail/KEMET-C0805C475J3RACAUTO/C3840753). No allocation or delivered price is established. With its documented reference the 48 h interval before field and amplitude becomes 11.87025–17.75025 µF. The [part's AC response plot](https://www.ic-components.nl/files/f0/C0805C475J3RACAUTO.pdf#page=3) motivates the 20% low-stimulus control. With that loss on this proposed substitute only, the 79 mA reserve is still negative by 57.88 µA. Its curves do not establish behavior under a single slow DC sweep.
* Repeating the [existing 220 nF C0G](https://www.digikey.com/en/products/detail/kemet/C1210C224J3GACAUTO/9925640) would require at least 55 sites even with ±5% initial and only 2% extra loss. A tantalum such as [T491A106K010AT](https://search.kemet.com/download/specsheet/T491A106K010AT) specifies 1 µA under its test conditions, which cannot establish the 250 nA budget. Polarity, dimensions and leakage would need new qualification. No alternative considered here is approved.

## In-circuit decision

Use the private RTN and a calibrated, high-impedance differential measurement. Acquire both endpoints, the slowest and fastest ramps, intermediate dwell, long powered operation, interruption and the earliest retry. Record actual time since each solder or heat exposure, maximum temperatures, lot and exact test stimulus. Verify the article on both sides of the credible thermal history. Integration of net displacement current gives charge. Require the local slope and accumulated charge within the installed envelope. A mean capacitance alone can hide excessive peak current or delayed FLT.

The [resolution sweep](sensor-oil-resolution-HOLD.csv) retains finite aperture, both signs of time and voltage error and uncertainty in net charging current. As an example only, 25 mV segments, 100 µV differential-step error, 10 µs elapsed-time error, 0.5% current error and 5 nA residual current uncertainty require indicated values of at least 11.31377 µF fresh or 9.49585 µF at endurance, and at most 18.20956 µF at the high end. These indications depend on those exact errors and the illustrated charging currents. A finite aperture does not guarantee pointwise bounds without additional curvature evidence. Capture direct port current, residual and actual startup against the original thresholds. Reject unsupported intervals. Keep both lots on HOLD.
