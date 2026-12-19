# E9.12 • Independent purchasing and film readback

**Keep both production lots on hold.** These checks use the two saved KiCad boards, the 17 December offer, the actual assembly files and the plotted manufacturing records. The calculations below define questions for the manufacturer and the test lab. They cannot establish process capability or operating life.

[Machine results](readback.json) · [Source](readback.py) · [Design limits](../../../../qualification/E912/REVISION.md) · [Supplier review](../../../../qualification/E912/sourcing/README.md) · [Physical evidence required](../../../../qualification/E912/bench/first-article/ITP.md)

Run the following inside this directory from a clean LF checkout with Python 3.11. The script uses the standard library. It reconstructs the E912 tree from the actual bytes, assuming regular 100644 files. Use Git to check modes and the product revision as well. No product-side parser or simulator is imported.

~~~bash
set -euo pipefail
out=$(mktemp)
python3 -B readback.py > "$out"
cmp readback.json "$out"
~~~

## Population and cost

The comparison reads native positions from both boards before opening either new BOM. It recomputes the substitutions against the [preferred offer](../jlc/offers/one-owner-BOM-HOLD.csv), verifies the ten required originals and two TDK parts, and joins each side, angle and XY position to both placement schedules. The portal Y axis is the negative of PCB Y. Match the contact landmarks to the actual JLCPCB library previews before approving machine angles. Never infer orientation solely from the displayed rectangle.

| Factory and owner split | Top factory | Bottom factory | SMT | Factory through-hole | Owner |
|---|---:|---:|---:|---:|---|
| Preferred | 154 | 212 | 356 | 10 | U401 |
| Documented C407 exception | 154 | 211 | 356 | 9 | U401 and C407 |

The 22 proposed replacement numbers at 29 placements resolve to 14 placements as offered and 15 revised. [Position decisions](../../../../qualification/E912/checks/positions.csv) include the earlier alternatives. Seven exact factory numbers still have no JLC code. Confirm L121, C407, R128, R151, R153, R155 and the common R511/R521 number through JLCPCB. Confirm the nine top headers and J1201 shell labor at the factory.

The preferred schedule preserves 15 matching displays from 17 December worth $1,646.36. The 87 other available price tiers are historical 9 December sensitivities. Recalculation gives $3,223.9086 for those lines. At $150 retail and 48 sales, keeping 30% gross margin and $5 per sale in reserve leaves $4,800 for 50 starts. The mixed-date subtotal is already $70.2686 above that. Sixty factory MPNs, the module and 13 service lines have no matched cost. Moving C407 reduces the displayed factory portion by $230.37 and moves the purchase and installation obligation to the owner. Require fresh costs for every line and both batches before considering a commitment.

## C127 and C128

The [TDK part data](https://product.tdk.com/en/search/capacitor/ceramic/mlcc/info?part_no=CGA6M1X7S1A336M200AC) and [CGA6 reflow drawing, page 17](https://product.tdk.com/system/files/dam/doc/product/capacitor/ceramic/mlcc/specification/mlccspec_automotive_general_en.pdf#page=17) define PA as inner separation, PB as each land's length along the body and PC as transverse width. The production proposal retains C3833292 at both sites. The 17 December preorder minimum was 17. Net demand is 50 per lot and 100 per year before loss and contingency.

The [front films](../../../../qualification/E912/checks/plots-HOLD.zip) carry four 1.08 × 2.30 mm copper flashes with radius 0.108 mm and matching paste. Flash pitch is 3.16 mm. Both gaps are 2.08 mm. Four distinct 20-edge mask polygons give 2.473053 mm² each. Readback also verifies both ground via sites, both C407 slots and their polarity. Six deliberately shifted, missing or reversed features must fail, including a single paste flash shifted by 50 µm in the file. This compares intended artwork. Manufacturing registration has its own allowance.

### Continuous terminal bound

The [3,072 polygon trials](../../../../qualification/E912/checks/power/TDK-registration.csv.gz) give a minimum modeled intersection of 0.424097 mm². A separate check bounds the entire range between those placement samples.

* Assume a continuous wettable rectangle 0.20 mm in from each end and 2.00 mm across the chip, centered transversely. This fits the modeled 2.20 mm minimum body width. Confirm the actual finish, corner radii and available wettable width with the vendor. A body outline alone cannot guarantee metallization.
* The strip on any admitted body lies within an axial interval 1.20–1.80 mm from the center and a transverse interval of ±1.00 mm. For yaw up to 1° in either direction, let `u` be one degree in radians. Bound the sine by ±`u` and the cosine by `1 − u²/2` through 1. Each edge projection is affine in each variable separately. Checking all box vertices bounds every intermediate rotation, length and point of the strip.
* Add ±50 µm of component displacement and independent ±50 µm shifts of the stencil and mask in each axis. The combined 100 µm displacement also bounds component shift plus 25 µm normal copper loss. Check every half-plane of each convex opening. Subtract 2 nm for contour coordinate rounding. The smallest remaining perpendicular distance is **3.92 µm**, with at least **0.400 mm²** of projected common strip per terminal under these assumptions. At 150 µm relative offset the containment proof fails. Confirm centering, transfer, wetting and voids by actual inspection.

### Copper acceptance

A 40 µm error on each edge can consume the entire lower allowance in PA or PB. The [nominal copper separation](../../../../qualification/E912/checks/power/TDK-options.csv) between C128.1 and the C127 return is 245 µm. Two independent 25 µm inward errors in that gap can reduce it to **195 µm**. The 200 µm layout target has only 45 µm of total error budget on this pair, or 22.5 µm per opposing edge with equal errors. Obtain the compensated dimensions and include measurement uncertainty. If the process must hold 200 µm finished, require the combined error to fit inside 45 µm or reopen the layout. Also check C127.2 to the neighboring 5 V track at 240 µm nominal and [C532.2 at 209.8 µm](../../../../qualification/E912/REVISION.md#fabrication).

[JLCPCB's published table](https://jlcpcb.com/capabilities/Capab) distinguishes multilayer 2 oz trace rules, exposed pad spacing, mask bridges and track-width tolerance. The 200 µm mask bridge rule applies between mask openings. This covered return is a separate copper check. A generic tolerance on traces does not guarantee a pad edge, a filled and plated cap, or a registration distribution. Require stack-specific DFM, cleaning approval, coupon evidence and the strain survey.

### Effective capacitance

The code independently bounds the piecewise linear [typical chart](../../../../qualification/E912/checks/power/TDK-chart.csv) between all sampled bias voltages. With initial ±20%, 0–20% aging loss, the ±22% temperature sensitivity and the existing interaction allowances, extrema occur at endpoint values of the individual factors. The half-rated trace already includes temperature and DC bias together. Its separate 5-point allowance avoids counting bias twice.

| Pair-only hypothesis | Lower µF | Upper µF |
|---|---:|---:|
| Charging and sensitivity through 6.3 V | 19.008 | 102.168 |
| Regulated 4.90–5.10 V | 22.127262 | 89.1792 |
| Half-rated combined trace, including the extra allowance | 24.4992 | 62.172 |

The largest sensitivity occurs near **1.2 V while charging**. The original 97.02 µF stress alone misses that modeled upper value. The 102.96 µF test leaves 0.792 µF, exactly one additional percentage point of combined gain at the high initial value. A further 1.01 points would exceed that test. The terminal calculations include 1,561 cases at 13.2 µF, 693 at 16.5 µF, 1,447 at 39.6 µF, 306 at 97.02 µF and 1,107 at 102.96 µF, plus intermediate values. These counts are a subset of the 9,213 admitted coupled trials. Preserve the [nonlinear charge tests](../../../../qualification/E912/checks/power/TDK-dynamic.json) and verify actual lots at voltage, temperature, frequency, ripple, reflow recovery and age.

## C407 and GPS backup

The [exact KEMET sheet](https://search.kemet.com/download/specsheet/FMR0H104ZF) gives separate continuous and 30-minute current entries. Both are 150 µA. The [FM series test, page 14](https://yageogroup.com/content/datasheet/asset/file/KEM_S6012_FM#page=14) uses specified charging conditions. Neither entry approves an arbitrary pulse, average current or repetitive waveform. Require the actual PA1616D source characteristic, positive measured current margins, supplier review of peak and RMS duty, and successful cold recovery when backup fails.

The independent check starts at the 2 V retention boundary and asks whether the next complete recharge and outage would recover or lose voltage. It checks all 15,360 service cycles and the 18 transient comparisons. For a fixed positive charging asymptote, the first outage voltage is concave in `1/C`. Its minimum occurs at 56 or 180 mF. The periodic deficit increases with `1/C`, so 56 mF limits indefinite operation. Use 2.65 V after the assumed diode, 620 Ω source, 103.3 Ω link and 200 Ω capacitor ESR for the limiting screen.

| Powered / outage | Receiver | First outage leakage boundary | Repeating leakage boundary |
|---|---:|---:|---:|
| 2 s / 10 s | 18 µA | Impossible from empty | 97.46 µA |
| 2 s / 10 s | 45 µA | Impossible from empty | 70.46 µA |
| 300 s / 300 s | 18 µA | 69.48 µA | 85.23 µA |
| 300 s / 300 s | 45 µA | 41.93 µA | 58.23 µA |
| 300 s / 1,800 s | 18 µA | 1.42 µA | 1.60 µA |
| 300 s / 1,800 s | 45 µA | Impossible | Impossible |

These are **voltage boundaries before measurement margin**. Use the unrounded calculation with uncertainty and all separate current and drain constraints. A precharged crank can work while an empty first start fails. The tested finite five-outage sequence also differs from an indefinite 2 s / 10 s duty cycle. At 300 s powered and 10 s off, all 2,560 voltage cases retain, yet 512 exceed the conservative mean charge screen. Do not promise 30-minute retention. The fallback installer changes neither this circuit nor its qualification.
