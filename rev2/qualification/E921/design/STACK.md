# Can a public JLCPCB construction carry this design?

**Do not select “No requirement” for control 258.** The current inner USB pair exceeds 99 Ω on the default six-layer stack. This is an engineering comparison. Written confirmation of materials, registration, etch and impedance, the actual panel price and the coupon and loaded-board measurements are outstanding.

## Which stack

On December 27, 2026 UTC two read-only checks of the [stack selector](https://jlcpcb.com/impedance) used opposite selector orders for 6 layers, 1.6 mm, 2 oz outside and 1 oz inside. Both returned the same six entries including the default. The text snapshots have SHA-256 `d34dd1362a29421756183c273ce67ed20c4199f2749eaf60dac578ebc17841e5`. Dimensions below are µm. Each dielectric column gives the separation between facing copper surfaces. The center column sums intervening dielectrics.

| Construction | Outer and inner foil | L1–2 and L5–6 | L2–3 and L4–5 | L3–4 | Disposition |
|---|---|---:|---:|---:|---|
| [Control 258](../quote/stack-HOLD.csv) | 70 and 35 | 203 | 160 | 574 | Ask for the actual pressed build |
| Earlier 7628B | 70 and 30 | 203 | 150 | 624 | Separate historical sensitivity case |
| JLC061621-7628 | 70 and 30 | 203 | 250 | 406 | Also the default, evaluate first |
| JLC061621-3313 | 70 and 30 | 92 | 450 | 218 | Exterior and interior paths change |
| JLC061621-3313A | 70 and 30 | 92 | 100 | 916 | Exterior and interior paths change |
| JLC061621-7628A | 70 and 30 | 305 | 250 | 224 | Exterior and interior paths change |
| JLC061621-1080 | 70 and 30 | 153 | 100 | 794 | Exterior and interior paths change |

Neither of the first two rows appeared in this selection. [Supplier guidance on custom constructions](https://jlcpcb.com/resources/pcb-design) makes both worth asking about. Absence from the selector cannot establish unavailability. The [unsent request](../factory/RFQ.md) asks for actual code, tolerances, fees and minimums. Require the continuous L2/L5 references, Tg class, finished thickness, via process, loss data and the actual laminate. A public preview gives no promise of either a match or a repeat order. No material cost difference is known.

## USB width decision

[Compute](stack.py) the [summary](../checks/si/stack-HOLD.csv) and [extremes](../checks/si/stack-extrema-HOLD.csv) with `python3 -B design/stack.py`. The first pass uses 0.010 mm maximum cells. Repeat both extrema of the coupon and of the parallel segments per width and process with 0.00667 mm cells. Use the worse of both plus the largest observed movement as a further sensitivity check. The 1,260 sections include repeated geometries. Caching identical inputs within one invocation gives 840 different coarse and 36 fine problems.

[CUDA](stack.cu) uses red-black relaxation at double precision and compares both meshes for every selected endpoint against the [CPU field solver](../../modes.cpp). The largest disagreement on the A100 was 0.000029 Ω rounded up. An additional `--cpu` replay independently solved all 876 geometries. The 0.0003 Ω comparison tolerance covers differences in both computed extrema and the change between meshes. The 81–99 Ω limits and failure counts are checked separately. Agreement checks numerical implementation on shared assumptions. It cannot validate the dielectric model.

Use the current selector's nominal core Dk 4.6 and 7628 prepreg Dk 4.4. Preserve both native pitches, coupon, local or distant side ground and the remote-plane and open cases of [the earlier screen](../../E912/checks/lines/process.csv). Row numbers in the extrema table count from zero within its 7628B subset. Only the 4.6 term varies in this comparison. Apply ±5 µm width at fixed pitch, ±3% dielectric thickness at L4–L5, ±5% copper and ±0.10 core Dk for the request, plus the separate precision and adverse cases. Test the 406 µm nominal opposite plane and an open boundary. For adverse cases change width by 12 µm, thicknesses by 10% and core Dk by 0.20.

| Width mm | Request envelope Ω | Extra mesh reserve Ω | Adverse maximum Ω |
|---:|---:|---:|---:|
| 0.150 | 94.272–103.690 | −5.038 | 108.266 |
| 0.175 | 87.137–95.869 | +2.830 | 100.068 |
| 0.180 | 85.795–94.396 | +4.308 | 98.519 |

Only 0.180 mm survives all three process variations in this first screen. The adverse extra mesh reserve falls to +0.164 Ω. Actual prepreg limits, coupled switching, reference-plane apertures, vias, connectors and stubs can change this result. Treat every width here as conditional. Never infer production yield or a USB compliance result from the number of simulated cases.

## Could the default stack replace the drawing?

**Keep control 258 as the only quotation candidate.** The public 7628 construction needs a reroute and a certified process window, has no verified cost advantage and still fails the socket test. The [native experiment](stock/native.py) operates only on a private copy. It changes the four inner copper thicknesses, dielectric spacings, eight inner USB segments, thirteen clock segments, six interrupt segments and five enable segments with two enable vias. The resulting board digest starts `98dae20006828b12`. It is excluded from fabrication data. Never substitute it on a ticket for `f79bf9eea6fd3c58`.

| Independent check | Result and decision |
|---|---|
| Connectivity | KiCad 9 and 10 gave zero DRC, parity or open items. [Both plots](../checks/si/stock-films-HOLD.json) reproduce 324 nets, 955 barrels, 356 grounded stitches and identical ground copper. The primary USB returns show zero nonlaunch gaps. The longest projected clock gap is 0.4505 mm. |
| CAN2 | Use 0.180 mm internal clock width. Increase the minimum interrupt pitch to 0.6808 mm over 20.319 mm total overlap. The [clock test](../checks/si/stock-clock-HOLD.json) gives 116.052 mV peak plus 0.0241 mV step change versus 140 mV over 1,440 trials and 15 refinements. [SPI](../checks/si/stock-spi-HOLD.json) repeats 1,920 cases each with 50 Ω and 70 Ω upper profiles, then 69 and 68 fine trials. These are line models, with no IBIS or fixture guarantee. |
| USB | Set only the inner width to 0.180 mm at the original pitch. [1,056 steps and 18 refinements](../checks/si/stock-usb-HOLD.json) leave +23.319 and +21.570 mV at the two receive orientations. The retained 15 Ω source challenge misses by up to 159.698 mV. Confirm the actual launch, load and clamps. |
| U151 | With fresh [port matrices](../checks/si/stock-mesh-HOLD.csv), [4,264 loop and 8,688 step cases](../checks/si/stock-control-HOLD.json) plus 24 and 162 refinements retain 51.773° and 7.465 dB. Guarded transient reserves fall from +2.180/+2.088 to +2.113/+2.078 mV. Original capacitance, duty, ESR, input and load assumptions still apply. |
| U801 | R177.2 to C801.1 changes from 23.083 to 22.680 mΩ and from 6.870 to 9.293 nH in the sheet model. [Paired releases](../checks/si/stock-socket-HOLD.csv) still miss 244 mA on 24/24 and 50 mV on six. Peak feed rises from 279.235 to 279.618 mA, peak differential from 54.263 to 54.295 mV. |
| Heat and oil | All 237 projections clear. In [27 thermal comparisons](../checks/si/stock-wall-HOLD.csv), the duct at 0.50/35/65 K/W keeps 14/14 with 0.749 K left versus 0.831 K. At 75 K/W it keeps only 10/14 versus 11/14. [Four return meshes](../checks/si/stock-oil-HOLD.json) leave +51.92 ppm at 65 K rise, −301.16 ppm at 85 K for the same opposing 3σ case. The modeled crossover is 67.94 K. |

The earlier core-only sweep leaves the nominal width decision sensitive to another material property. Change the upper prepreg Dk by the same tolerance as the core, independently in both directions. [Two meshes and opposing endpoints](../checks/si/stock-dielectric-HOLD.csv) now put the 0.180 mm trial at 85.170–94.951 Ω for the request and **80.715–99.706 Ω** for adverse variation. Wider widths of 0.182, 0.183 and 0.185 mm reduce the high endpoint but all further reduce the low endpoint. The interrupt stress reaches 123.210 and 136.812 mV respectively. This is an endpoint falsification test. It does not bound all combinations. Obtain actual pressed thickness, copper profile, both dielectric tolerances, price and launch coupon results before selecting a stack. More width trials cannot supply those data.

From E921 in the [pinned environment](../VERIFY.md), run `GR86_THREADS=12 python3 -B design/stock/review.py --full` to reconstruct, plot and solve this alternative. Without the option it regenerates the native geometry and independently checks the saved control and failure values. Both commands leave the selected CAD and order files untouched.
