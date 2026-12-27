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
