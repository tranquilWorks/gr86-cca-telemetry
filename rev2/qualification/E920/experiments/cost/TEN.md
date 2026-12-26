# Ten-kilohm cost screen on issue 255

**Keep all eight RNCF0603TKW10K0 positions.** Seek pricing through Global Sourcing for the exact Stackpole parts first. No substitution, allocation or order is authorized. All studies below are unfitted. Both lots remain on HOLD.

Run `python3 -B experiments/cost/ten.py` from E920. It checks the board and netlist, reproduces all six result tables in memory and compares their bytes. The [1 kΩ study](README.md) and its two commands are unchanged.

## What a different purchasing route might save

| Issued MPN | Net parts per 25 | JLC public USD | DigiKey index USD | Gross room for additional costs |
|---|---:|---:|---:|---:|
| [RNCF0603TKW10K0](https://jlcpcb.com/partdetail/C2482678) | 200 | 614.3400 | 381.2600 | $233.08 |
| [RNCF0603TKW1K00](https://jlcpcb.com/partdetail/C2601959) | 175 | 434.3325 | 333.6025 | $100.73 |

**$333.81 per start of 25 or $667.62 for both** is a price comparison before overage, feeder loss, handling, allocation, freight and tax. The 1 kΩ saving overlaps the separate R203/R1407 study. Use one route per device. [One and two starts](ten-prices-HOLD.csv) also show rejected whole-line replacements so a volume discount cannot be credited to one eligible position.

The [JLC snapshot](../../factory/public-20261226-HOLD.csv) and [two further listings](ten-sources-HOLD.csv) show zero public presale quantity on all four codes on 26 December 2026 UTC. Exact US DigiKey cut-tape entries [RNCF0603TKW10K0CT-ND](https://www.digikey.com/en/products/detail/stackpole-electronics-inc/RNCF0603TKW10K0/10290270) and [738-RNCF0603TKW1K00CT-ND](https://www.digikey.com/en/products/detail/stackpole-electronics-inc/RNCF0603TKW1K00/12806800) were indexed about three and two months earlier, respectively. Both showed $1.90630 each at 100 pieces, next break at 500, with historical counts of 4,178 and 5,590. Direct anonymous reads returned HTTP 403. Treat these as historical leads only. JLC Global must confirm the exact suffix, documentary traceability, actual stock, quantity breaks, procurement and line fees, turn time and delivered price for each lot.

## Engineering decision by reference

Use independent error signs and a 125 K span. [Bourns CRT0603-PV-1002ELF](https://jlcpcb.com/partdetail/C4069890) supplies the 0.01%, 5 ppm/K sensitivity called PV. The [manufacturer table and drawing](https://www.bourns.com/docs/Product-Datasheets/crt.pdf#page=2) include 10 kΩ in the PV and 2 ppm/K PT ranges. No exact lower-priced PT offer was verified. The [TE RN73A1J10KLTG listing](https://jlcpcb.com/partdetail/C4201504) suggests the same 5 ppm/K screen. Its exact factory grade, life data and land drawing still need confirmation. The other controls use fitted TNPW060310K0BEEA at R502 and CRCW060310K0FKEA at R202, challenged at 10,139 and 33,005 ppm respectively with joint allowances. Preserve supplier temperature ratings separately from the arithmetic span.

* **R132 and R185** have only 45 ppm and 5 ppm left under [installed limits](../../buck/input_life.py). Add 100 ppm initial, 250 ppm temperature, 2,000 ppm life and 50 mΩ contact at 10 kΩ. PV reaches 2,730 ppm, exceeding those budgets by 330 and 370 ppm. In the [signed cut and pickup sweep](ten-gate-HOLD.csv) R132 alone retains 91.33 mV warning headroom with PV, 76.92 mV with TNPW and 32.43 mV with CRCW against 91.97 mV issued. The earlier of the Q121 and sense cutoffs sets that result after 48 mV pickup. The 3 V logic control fails throughout. Positive DC headroom cannot establish the installed grade or transient behavior. Retain the [specified W pair](../../buck/INPUT.md), leakage, gate loading and timing constraints.
* **R123** sets the 5 V ratio. The [static sweep](ten-supply-HOLD.csv) uses 0.987…1.017 V, ±60 nA and opposing 2.49 kΩ plus 15.8 Ω trim. Holding 1,000 ppm additional drift, PV exceeds the [switched model](../../buck/switched.cpp) allowance of 1,350 ppm by 375 ppm despite positive DC margins. Both existing lower grades also miss the static window. Changing the ratio would require a fresh complete switching and startup study.
* **R813, R815, R819 and R820** affect early warning. PV alone preserves the primary 2,000 ppm screen but loses 2.568, 2.224, 0.081 and 0.391 mV respectively against the limiting extended static bound. R819 alone shifts the late marker by 10.61 ns at 0.020 V/µs. Keep the [actual origin](../../operator/interlock.py) and 1.30/2.20 µs limits. The [subset sweep](ten-warning-HOLD.csv) checks every nonempty subset of five 10 kΩ SD resistors for each grade, reporting all singles, groups with surviving static margins and all five together. It reproduces six issued metrics for each of 1,944 [installed histories](../../interlock/installed-history-HOLD.csv) and selects 24 reference cases, including additive and multiplicative drift, 0 through 1 ppm/V R812, 3,500 ppm paired drift and 2,000/4,500 ppm unequal drift. Both at 4,500 ppm still fail.
* **R817** sets the lower arm of CARD_MON. The new 40.7 kΩ upper arm at R816 uses [RN73H1JTTD4072A05](https://jlcpcb.com/partdetail/C4088877). Require actual cold and installed drift evidence for the KOA parts. A 10 ppm/K stress at both R814 and R816 is an additional model, without substitution authority.

## Why the single-ramp result is insufficient

The [direct ramp](ten-card-HOLD.csv) holds logic at 3.46 V, starts the socket at 3.410 V and solves the 25 pF CARD_MON pole to the −5 mV differential crossing. At 31 mV/µs and 800 ns isolation, the original 40.2 kΩ control leaves +2.573, −0.437 and −2.440 mV across 2,000, 3,500 and 4,500 ppm history on R814. The 48 retained rows must match the previous report byte for byte after removing the identifying column. With the 40.7 kΩ upper arm under the same histories as R814, R817 W leaves +52.541, +45.570 and +40.931 mV. PV leaves +51.567, +44.597 and +39.960 mV. TNPW appears viable at +32.460, +25.537 and +20.931 mV. Charging the independent maximum lag at 25.12 pF still gives +32.353 mV on TNPW at 2,000 ppm, or +26.392 mV for a ±1.25% envelope.

[Joint loss results](ten-joint-HOLD.csv) include the sudden opening of U801 concurrent with host unloading, high and low steady host demand, and four local card burdens. The script checks all 120 [summary rows](../../interlock/socket-boundary-HOLD.csv) from 259,200 model cases. It reconstructs the signed CARD_MON and SD_REF dividers, pole and fall rates before taking separate extrema for voltage and time. It deducts 1 mV per channel and the maximum observed step refinement from each family's voltage spare. The 298 mV crossing time uses the same two channel allowances. It can precede the detector. The 254 control reaches that gap 52.6 ns before the −5 mV crossing at 2,000 ppm.

| 4,500 ppm R814 and R816 history, 125 K | Raw spare at 800 ns | Less 2 mV and step change | Earliest 298 mV |
|---|---:|---:|---:|
| Issued R817 W, 5 ppm/K KOA | +6.025 mV | +4.020 mV | 903.78 ns |
| W, 10 ppm/K KOA pressure | +3.233 mV | +1.227 mV | 831.79 ns |
| PV, 5 ppm/K KOA | +5.088 mV | +3.081 mV | 879.62 ns |
| TNPW, 5 ppm/K KOA | −13.300 mV | −15.515 mV | 405.69 ns |

TNPW would nominally save $76.5850 per start or $151.1750 pooled at the combined public tiers. Reject it for this duty. All positive numbers remain conditional. Actual scope evidence must meet **both** the [800 ns deadline and 300 mV ceiling](../../operator/veto.py) with uncertainty. Keep the [post-opening fixture](../../inspection/CARD_SAG.md) separate from active U801 current. Preserve slow and fast ramps, rested and opposed references, dynamic distortion, retry and shutdown checks.

PV at R817 would save $30.5925 per lot against JLC, only $1.4575 against the indexed exact Global route at the applicable one-position Bourns tier. The Bourns drawing gives a 0.80 mm gap, 1.00 mm lands along the part and 0.90 ±0.20 mm transverse width. [Issued copper](../../checks/contact-HOLD.csv) measures 0.85, 0.80 and 0.95 mm respectively. Requalify artwork, print, mask, model, solder and terminal coverage before any future substitution. Require application acceptance for in-vehicle use, qualification and installed life evidence, separate wet and thermal drift, actual ratios, synchronized waveforms and refreshed inspection identity. Retain the current W grade and every HOLD disposition.
