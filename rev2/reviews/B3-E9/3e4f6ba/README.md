# GR86 telemetry · factory sourcing trial

**Current review · [17 December JLCPCB offers and revised comparison BOMs](jlc/offers/README.md).** See that directory for the current part selections and both assembly options.

**B3-E9.11 · 16 December 2026 · Engineering hold**

Outside sellers in this historical screen are leads for JLCPCB only.

[Candidate BOM](BOM-CANDIDATE-HOLD.csv) · [All decisions and alternate leads](selection.json) · [Reference-by-reference changes with original pin nets](overlay.json) · [Validation assignment](PERSISTENT.md)

Use this BOM to evaluate replacements with the existing board. The original [design](../../../qualification/E9/) and [release status](../../CURRENT.md) remain unchanged. The trial includes 31 substitute MPNs across 39 placements. Manufacturing still owns 356 SMT and ten manual placements. U401 PA1616D remains the only owner-installed part. No CAD, paste, Gerber or supplier import changes accompany this trial.

## What is covered

| Reason for review | Unique original MPNs | Action |
|---|---:|---|
| Insufficient public JLC stock for 25 or exact listing absent | 22 | Screen exact external supply and same-footprint alternatives |
| Distributor lifecycle warning | 2 | Replace both Murata groups with Samsung production families |
| Net quantity for 25 available but 50 short | 7 | Address the second lot before release |
| Missing BOM code with adequate supply | 3 | Map R102, R124 and R137 without changing MPN |
| Small reserve beyond 50 starts | 10 | Evaluate higher-stock leads even though enough was shown for two lots |

**Of the original 31 flagged groups, 24 use substitute MPNs and seven keep the original via an outside source.** The expanded review covers 44 groups and 57 sites. Its complete BOM has 141 JLC catalog matches and 14 lines for factory sourcing or consignment. Blank codes in that BOM are intentional. The decision file keeps any known catalog identity even if its balance is zero. No quantity is reserved.

The screen targets one source showing at least three times net annual demand for each reviewed MPN. I chose that reserve to compare alternatives for two batches of 25. A selected JLC page can cover 50 without reaching this reserve if a separate distributor lists the **same MPN** above it. No balances are combined. U121, U152/U153, F1, Q152/Q153 and U1201/U1202 use this exception. Stock counts are observations on 16 December, with some distributor results indexed weeks or months earlier. Check date, country, reel, assembly allocation, losses, minimums and replenishment before relying on them. JLCPCB and LCSC are separate sources. See [JLCPCB sourcing terms](https://jlcpcb.com/help/article/how-to-use-jlcpcb-global-sourcing-parts-service).

## Recommended review sequence

1. Resolve the R122/R123 5 V pair, R1121 display protection and R1404 excitation gain first. Check all new error terms together.
2. Verify the taller L151, USB stakes and capacitor lands before assuming copper can be reused. Inspect both footprints for each repeated MPN.
3. Get a written supply path for all 14 outside lines. For R110, R131/R136, R503 and R1205 the incumbent also has a substantial distributor lead. Prefer it if the factory can quote it on equal or better terms. Changing these values' manufacturers alone does not solve factory availability.
4. Reconcile the entire population and price against the actual assembler match. Keep the earlier stack and fabrication findings open.

## Original shortages and missing listings

| Sites | Baseline MPN | Trial MPN | Code | Source and units | Need for 50 |
|---|---|---|---:|---|---:|
| R122 | RNCF0805TTW1K33 | RT0805BRD071K33L | C865258 | [JLCPCB · 4,961](https://jlcpcb.com/partdetail/C865258) | 50 |
| R123 | RNCF0603TKY15K8 | RT0603BRD0715K8L | C861143 | [JLCPCB · 3,623](https://jlcpcb.com/partdetail/C861143) | 50 |
| R1121 | RT1206BRC07590KL | CPF1206B590KE1 | External | [Mouser · 745](https://no.mouser.com/en/ProductDetail/TE-Connectivity-AMP/CPF1206B590KE1?qs=qj6TO2nKJqgMr6cVG3BVEA%3D%3D) | 50 |
| R1404 | RT0603BRB0714R3L | CPF0603B14R3E1 | External | [Newark · 500](https://canada.newark.com/neohm-te-connectivity/cpf0603b14r3e1/res-14r3-0-1-0-063w-0603-thin/dp/95W6529) | 50 |
| C102 | CGA3E2X7R2A472K080AA | 0603B472K101CT | C152940 | [JLCPCB · 3,923](https://jlcpcb.com/partdetail/C152940) | 50 |
| C124 | CGA3E2X7R1H222K080AA | CL10B222KB8NNNC | C16033 | [JLCPCB · 167,180](https://jlcpcb.com/partdetail/C16033) | 50 |
| C125 | C0603C222F5GACTU | FN18N222F500PBG | C2929149 | [JLCPCB · 19,786](https://jlcpcb.com/partdetail/C2929149) | 50 |
| C126 | C0603C561F5GACTU | 0603N561F500CT | C3904892 | [JLCPCB · 851](https://jlcpcb.com/partdetail/C3904892) | 50 |
| C127, C128 | CGA6M1X7S1A336M200AC | Keep exact | External | [DigiKey · 5,499](https://www.digikey.com/en/products/filter/ceramic-capacitors/33-%C2%B5f/60?s=N4IgjCBcoEwAwBYCcVQGMoDMCGAbAzgKYA0IAbgHZQAuATgK4kgD2UA2iAMycAEArQDEQAXVIAHalBABVCgEtqAeUwBZQtnz1ahEAF99QA) | 100 |
| C407 | FMR0H104ZF | Keep exact | External | [DigiKey · 2,898](https://www.digikey.com/en/products/detail/kemet/FMR0H104ZF/5804078?s=N4Ig7CBcoIYE5QIwA5EGYA0IYBcmZAAcBLKAJjMQAYy0AWAXwaA) | 50 |
| C907 | GCJ21BR71C475KA01L | CS2012X7R475K250NRE | C513766 | [JLCPCB · 59,069](https://jlcpcb.com/partdetail/C513766) | 50 |
| F1101 | 08851.25DR | Keep exact | External | [Mouser · 681](https://www.mouser.com/en/ProductDetail/Littelfuse/08851.25DR?qs=r5DSvlrkXmJq%252BYiC3wwb6w%3D%3D) | 50 |
| J1201 | USB4105-GF-A | USB4105-GF-A-120 | C5184243 | [JLCPCB · 4,719](https://jlcpcb.com/partdetail/C5184243) | 50 |
| R115, R116 | HVCB0603FDD20M0 | Keep exact | External | [Mouser · 1,169](https://www.mouser.com/en/ProductDetail/SEI-Stackpole/HVCB0603FDD20M0?qs=IPgv5n7u5QYFeGHIm8yl9w%3D%3D) | 100 |
| R121 | RT0603BRD0734K8L | TD03G3482BT | C667093 | [JLCPCB · 3,673](https://jlcpcb.com/partdetail/C667093) | 50 |
| R131, R136 | WSLP0603R0330FEA | WSTM0603QLR033FNR | External | [DigiKey · 3,842](https://www.digikey.com/en/products/detail/littelfuse-inc/WSTM0603QLR033FNR/18795381) | 100 |
| R133 | RT0603BRD07180KL | RT0603BRB07180KL | C860161 | [JLCPCB · 8,100](https://jlcpcb.com/partdetail/C860161) | 50 |
| R1101 | RT0805BRD07137KL | PTFR0805B137KP9 | C47115889 | [JLCPCB · 3,960](https://jlcpcb.com/partdetail/C47115889) | 50 |
| R1205 | RT0603BRD07267KL | TNPW0603267KBEEA | External | [DigiKey · 732](https://www.digikey.com/en/products/detail/vishay-dale/TNPW0603267KBEEA/1607041) | 50 |
| U101, U1103 | LTC4367HMS8#TRPBF | Keep exact | External | [Mouser · 4,481](https://www.mouser.com/en/ProductDetail/Analog-Devices/LTC4367HMS8TRPBF?qs=oahfZPh6IALgS7oeDnKPEw%3D%3D) | 100 |
| U122 | LM4030AMF-4.096/NOPB | Keep exact | External | [DigiKey · 875](https://www.digikey.com/en/products/detail/texas-instruments/LM4030AMF-4-096-NOPB/1871436) | 50 |
| U1102 | THVD2410DR | THVD2450DR | C2672621 | [JLCPCB · 19,536](https://jlcpcb.com/partdetail/C2672621) | 50 |

## Lifecycle and second-lot coverage

| Sites | Baseline MPN | Trial MPN | Code | Source and units | Need for 50 |
|---|---|---|---:|---|---:|
| C504, C505, C506 | GRM32ER71E226KE15L | CL32B226KAJNNNE | C309062 | [JLCPCB · 135,657](https://jlcpcb.com/partdetail/C309062) | 150 |
| C1401, C1402 | GRM32ER71H106KA12L | CL32B106KBJNNNE | C138687 | [JLCPCB · 72,444](https://jlcpcb.com/partdetail/C138687) | 100 |
| F101 | 0885001.DR | Keep exact | External | [Mouser · 5,393](https://www.mouser.com/en/ProductDetail/Littelfuse/0885001.DR?qs=r5DSvlrkXmKVcuud9wy%2Flg%3D%3D) | 50 |
| L151 | XGL6030-682MEC | XAL6060-682MEC | C5355913 | [JLCPCB · 4,034](https://jlcpcb.com/partdetail/C5355913) | 50 |
| R155 | PTFR0603B11K8N9 | TNPW060311K8BEEA | C3945557 | [JLCPCB · 188](https://jlcpcb.com/partdetail/C3945557) | 50 |
| R165 | CRM2512-FX-4R70ELF | WF25P4R70FTL | C305271 | [JLCPCB · 3,293](https://jlcpcb.com/partdetail/C305271) | 50 |
| R513, R523 | RQ73C2A200KBTD | PTFR0805B200KN9 | C328438 | [JLCPCB · 10,557](https://jlcpcb.com/partdetail/C328438) | 100 |
| U121 | LM5164QDDARQ1 | LM5164DDAR | C477928 | [JLCPCB · 82](https://jlcpcb.com/partdetail/C477928) | 50 |
| U152, U153 | TPS22953QDQCRQ1 | TPS22953DQCR | C471046 | [JLCPCB · 167](https://jlcpcb.com/partdetail/C471046) | 100 |

## Code completion and additional reserve

| Sites | Baseline MPN | Trial MPN | Code | Source and units | Need for 50 |
|---|---|---|---:|---|---:|
| R102 | MCA1206MD3304BP500 | Code only | C4168316 | [JLCPCB · 4,711](https://jlcpcb.com/partdetail/C4168316) | 50 |
| R124 | RT0603BRD0743K2L | Code only | C861404 | [JLCPCB · 1,058](https://jlcpcb.com/partdetail/C861404) | 50 |
| R137 | CRCW0603120RFKEA | Code only | C844736 | [JLCPCB · 146,251](https://jlcpcb.com/partdetail/C844736) | 50 |
| D103 | SMCJ24AQ-13-F | SMCJ24A | C224045 | [JLCPCB · 1,718](https://jlcpcb.com/partdetail/C224045) | 50 |
| D1101 | SMCJ24CAQ-13-F | SMCJ24CA | C151279 | [JLCPCB · 4,553](https://jlcpcb.com/partdetail/C151279) | 50 |
| F1 | 0430451202 | Keep exact | C476815 | [JLCPCB · 66](https://jlcpcb.com/partdetail/C476815) | 50 |
| Q152, Q153 | DMG2302UKQ-7 | Keep exact | C5224573 | [JLCPCB · 223](https://jlcpcb.com/partdetail/C5224573) | 100 |
| R110 | WSL2512R0330FEA18 | WPB2512QLR033FYR | External | [DigiKey · 3,994](https://www.digikey.com/en/products/detail/littelfuse-inc/WPB2512QLR033FYR/18795109) | 50 |
| R160 | RN73C2A6K34BTDF | ERA-6AEB6341V | External | [DigiKey · 10,190](https://www.digikey.com/en/products/detail/panasonic-industry/ERA-6AEB6341V/2025736) | 50 |
| R503 | RT0603BRD0736K5L | RNCF0603BTE36K5 | External | [DigiKey · 9,970](https://www.digikey.com/en/products/detail/stackpole-electronics-inc/RNCF0603BTE36K5/16890260) | 50 |
| R1131, R169 | PTFR0603B3K01N9 | RT0603BRD073K01L | C705772 | [JLCPCB · 11,891](https://jlcpcb.com/partdetail/C705772) | 100 |
| R1213, R501 | TNPW060327K4BEEA | RT0603BRD0727K4L | C861274 | [JLCPCB · 7,901](https://jlcpcb.com/partdetail/C861274) | 100 |
| U1201, U1202 | TLV3012BIDBVR | Keep exact | C20345924 | [JLCPCB · 260](https://jlcpcb.com/partdetail/C20345924) | 100 |

## How to use the files

Execute the following inside this directory in a full checkout. Python 3 and its standard library are sufficient for the review checks.

~~~sh
python3 build.py
python3 test_review.py
python3 margins.py
~~~

The builder verifies pinned inputs and compares the committed candidate BOM and overlay to the regenerated bytes. The optional `--write` switch rewrites only those two review files. The tests challenge population, timing variant, identity, polarity, coverage and stock logic. They do not test electrical compatibility. No script writes into the issued E9 directory.

## Fit and validation details

### R122 · RT0805BRD071K33L

Yageo 1.33 kΩ, 0805, 0.1%, 25 ppm/K. Original 0.01%. Treat the pair as one change. Recompute opposite-sign ratio error including life drift and loaded shunt. Replay 5 V startup, line, ripple, minimum off-time and recovery with the entire final set. The previous wide-pair test is sensitivity evidence only.

### R123 · RT0603BRD0715K8L

Yageo 15.8 kΩ, 0603, 0.1%, 25 ppm/K. Original 0.01%. Treat the pair as one change. Recompute opposite-sign ratio error including life drift and loaded shunt. Replay 5 V startup, line, ripple, minimum off-time and recovery with the entire final set. The previous wide-pair test is sensitivity evidence only.

### R1121 · CPF1206B590KE1

TE Connectivity 590 kΩ, 1206, 0.1%, 125 mW, 150 V. 25 ppm/K versus 15 ppm/K. Confirm working voltage and power derating. Recalculate both LTC4367 display UV and OV windows at all corners including R1122, R1123, R1131, drift and input leakage. Check display overshoot, trip order and recovery at J705.

### R1404 · CPF0603B14R3E1

TE Connectivity 14.3 Ω, 0603, 0.1%, 62.5 mW. 25 ppm/K versus 10 ppm/K. Newark UK stock, cut tape min 1. Recheck U1401 feedback accuracy with R1401–R1403, thermal drift, actual resistor power and sensor calibration. Preserve the 14.3 Ω value.

### C102 · 0603B472K101CT

Walsin 0603 4.7 nF 100 V X7R ±10%. Treat as commercial grade. Check effective capacitance on INPUT_GATE_SLEW over voltage, aging and temperature. Re-run hot plug inrush, FET SOA and restart timing.

Other leads include [0603B472K101CT · LCSC · 3,700](https://www.lcsc.com/product-detail/C152940.html). See the decision file for conditions.

### C124 · CL10B222KB8NNNC

Samsung 0603 2.2 nF 50 V X7R ±10%. Treat as commercial grade. Samsung lists mass production. Check U121 bootstrap charge and droop at maximum duty, minimum input and hot startup. Confirm BST-to-SW excess transient and pad geometry. Resolve vendor land difference before accepting unchanged copper.

Other leads include [CL10B222KB8NNNC · LCSC · 292,150](https://www.lcsc.com/product-detail/Multilayer-Ceramic-Capacitors-MLCC-SMD-SMT_Samsung-Electro-Mechanics-CL10B222KB8NNNC_C16033.html). See the decision file for conditions.

### C125 · FN18N222F500PBG

PSA 0603 2.2 nF 50 V C0G ±1%. Preserves ripple network grade. Confirm manufacturer suffix, lifecycle and tolerance. Sweep U121 ripple injection from 5V_RIPPLE to 5V_SOURCE with C126, feedback changes and actual output bank.

Other leads include [FN18N222F500PBG · LCSC · 4,520](https://www.lcsc.com/product-detail/C2929149.html?is_substitute=1&original_product_code=C5565579&original_unit_price=0.6698). See the decision file for conditions.

### C126 · 0603N561F500CT

Walsin 0603 560 pF 50 V C0G ±1%. Preserves ripple network grade. Recheck 5V_RIPPLE to 5V_FB coupling over component corners, noise margin, startup, minimum line and load steps with C125 and C127–128.

Other leads include [0603N561F500CT · LCSC · 2,100](https://www.lcsc.com/product-detail/C3904892.html?is_substitute=1&original_product_code=C1514528&original_unit_price=0.5109), [06035A561FAT2A · Newark · 4,649](https://www.newark.com/kyocera-avx/06035a561fat2a/cap-mlcc-smd-560pf-50v-c0g-np0/dp/96Y8345). See the decision file for conditions.

### C127, C128 · CGA6M1X7S1A336M200AC

Exact TDK 1210 33 µF 10 V X7S ±20% on both sites. Source via the assembler. Check the land table even if retained. Confirm lot, tape, supplier acceptance and effective capacitance at 5 V. No abundant same-value JLC substitute established. See separate 47+22 µF trial.

Other leads include [CGA6M1X7S1A336M200AC · DigiKey CA · 4,686](https://www.digikey.ca/en/products/detail/tdk/CGA6M1X7S1A336M200AC/15760578). See the decision file for conditions.

### C407 · FMR0H104ZF

Exact original −40 to +85 °C. Two-month-old indexed lead from sourcing screen. Mouser had zero. Check 5 mm lead pitch, positive lead, 11 × 7 × 12 mm underside volume, hot soak, leakage, charge current and retention. Factory hand process after reflow. Reject a 70 °C downgrade.

### C907 · CS2012X7R475K250NRE

SAMWHA 0805 4.7 µF 25 V X7R ±10%. Higher voltage than the 16 V GCJ. Treat as standard termination. Require board-flex and vibration evidence for loss of soft termination. Check lifecycle, 5 V bias, transients and ADC noise and settling.

Other leads include [CS2012X7R475K250NRE · LCSC · 59,180](https://www.lcsc.com/search?q=C513766&type=1). See the decision file for conditions.

### F1101 · 08851.25DR

Retain exact Littelfuse 885 display feed 1.25 A, 500 VDC. Nominal cold 63 mΩ and melting I²t 1.25 A²s. Distinct from F101. Request exact factory sourcing. Validate 885 stencil, hot derating, display inrush, source fault current, upstream protection, D1111 clamp, Q1103 SOA and TPS26600 current-limit coordination.

### J1201 · USB4105-GF-A-120

GCT USB4105 gold flash, same 16-contact top-mount pattern. Shell stakes extend 1.20 mm vs 0.95 mm. Overlay GCT revision and pegs. Verify solder fill on all four plated slots in 1.60 mm board, shell pull and mating fit. Check VBUS sensing, CC and USB data both ways.

Other leads include [USB4105-GF-A-120 · LCSC · 487](https://www.lcsc.com/product-image/C5184243.html), [USB4105-GF-A · DigiKey US · 84,496](https://www.digikey.com/en/products/detail/gct-emea-ltd/USB4105-GF-A/11198441). See the decision file for conditions.

### R115, R116 · HVCB0603FDD20M0

Keep exact Stackpole 20 MΩ, 0603, 1%, 100 ppm/K, 400 V, 60 mW. Factory sourcing preferred over relaxed limits. Obtain traceable parts for R115 and R116. Confirm factory feeder and loss, leakage and high-impedance cleanliness.

### R121 · TD03G3482BT

FH (Fenghua) 34.8 kΩ, 0603, 0.1%, 25 ppm/K, 100 mW, 50 V. Confirm RON pin voltage margin including transient conditions. Verify 5V_RON on-time, frequency, minimum off-time, startup and dropout timing across resistor and converter limits.

Other leads include [ERA-3AEB3482V · DigiKey · 16,689](https://www.digikey.com/en/products/detail/panasonic-industry/ERA-3AEB3482V/2026886). See the decision file for conditions.

### R131, R136 · WSTM0603QLR033FNR

Littelfuse 0603, 33 mΩ 1%, 0.5 W, 50 ppm/K. Special current sense footprint. Check R131/R136 WSLP pads (1.02 mm squares on 1.52 mm centers) against WSTM land pattern. Verify both 220 µF return branches for impedance, dissipation, hot ripple, inrush and repetitive pulses.

Other leads include [WSLP0603R0330FEA · Mouser US · 4,972](https://www.mouser.com/en/ProductDetail/Vishay-Dale/WSLP0603R0330FEA?qs=d9nEWKVlhwsNWFw72SHP%2FQ%3D%3D). See the decision file for conditions.

### R133 · RT0603BRB07180KL

YAGEO 180 kΩ, 0603, 0.1%, 100 mW, 75 V. Tighter 10 ppm/K than baseline 25 ppm/K. Recheck U123 rising and falling 5 V UV thresholds, divider leakage and hysteresis with R134 and R135 over temperature.

Other leads include [RNCF0603BTE180K · DigiKey · 3,789](https://www.digikey.com/en/products/detail/stackpole-electronics-inc/RNCF0603BTE180K/6262344). See the decision file for conditions.

### R1101 · PTFR0805B137KP9

RESI 137 kΩ, 0805, 0.1%, 25 ppm/K, 130 mW, 150 V. Same nominal threshold. Recalculate display eFuse UVLO, startup and dropout under cable losses. Verify voltage, surge derating and upstream protection coordination.

Other leads include [TNPW0805137KBEEA · DigiKey · 8,364](https://www.digikey.com/en/products/detail/vishay-dale/TNPW0805137KBEEA/1607524). See the decision file for conditions.

### R1205 · TNPW0603267KBEEA

Vishay 267 kΩ, 0603, 0.1%, 25 ppm/K, 210 mW. Indexed quantity, one month old. Check R1206 ratio, TLV3012B threshold extremes, input leakage and hysteresis. Test VBUS loss, reconnect, false valid and backfeed.

Other leads include [RT0603BRD07267KL · DigiKey · 741](https://www.digikey.com/en/products/detail/yageo/RT0603BRD07267KL/1072399). See the decision file for conditions.

### U101, U1103 · LTC4367HMS8#TRPBF

Exact H-grade MSOP-8 reel. Same part for U1103. Distributor stock observed in a month-old index. Keep both controllers on the 32 ms version. Verify H-grade labels and 22–45 ms gate qualification on both branches. Do not fit the 500 µs -1 part.

Other leads include [LTC4367HMS8#PBF · DigiKey · 1,695](https://www.digikey.com/en/products/detail/analog-devices-inc/LTC4367HMS8-PBF/5699839). See the decision file for conditions.

### U122 · LM4030AMF-4.096/NOPB

Exact A-grade shunt. SOT-23-5 DBV, 4 VREF, 5 anode. A grade gives 0.05% initial accuracy and 10 ppm/K only from 0 to 85 °C. Index age three months. Source by MPN. Use 20 ppm/K for the full −40 to 125 °C range. Confirm the ±16 mV model, operating current, ripple, cold start and aging with the final feedback pair.

Other leads include [LM4030BMF-4.096/NOPB · DigiKey · 4,293](https://www.digikey.com/en/products/detail/texas-instruments/LM4030BMF-4-096-NOPB/1871440). See the decision file for conditions.

### U1102 · THVD2450DR

Same SOIC-8 and pins, 3.3 V compatible, half duplex, ±70 V bus fault protection. 50 Mbps type with faster edges. Same-day index. Keep 250 kbaud. Check 2 m pair, both 120 Ω terminations, ringing, EMI, DE and receiver turnover at 3.3 V. TI shows 5 ns vs 280 ns typical differential edges in its 5 V tests.

Other leads include [THVD2450DR · LCSC · 19,535](https://www.lcsc.com/category/951.html?lcsc_vid=TgJeXgZSRFkNUFNfFgMIU1YHRAJXUgYAQ1lbV1MFQQIxVlNeT1lcUlNRTlldVztW), [THVD2410DR · LCSC · 3,954](https://www.lcsc.com/category/951.html?lcsc_vid=QgdWAl1eQ1AMUQBUElMMAQEFTwULVFIDRgAKBV1TRlAxVlNeQVNYVlBWR1dcUjtW). See the decision file for conditions.

### C504, C505, C506 · CL32B226KAJNNNE

Samsung 1210 22 µF 25 V X7R ±10%. Three OIL_EFUSE_OUT capacitors. Samsung lists mass production. Allow 2.70 mm height. Compare Samsung termination geometry and height against custom Murata lands. Check biased and aged bank capacitance, U501 startup current, fault recovery and cable transients. Resolve vendor land difference before accepting unchanged copper.

Other leads include [CL32B226KAJNNNE · LCSC · 215,592](https://www.lcsc.com/product-image/C309062.html). See the decision file for conditions.

### C1401, C1402 · CL32B106KBJNNNE

Samsung 1210 10 µF 50 V X7R ±10%. Two +5V capacitors at the U1401 sensor regulator input. Samsung lists mass production. Allow 2.70 mm height. Verify Samsung height and land geometry against custom Murata pads. Check biased 5 V input capacitance, high-frequency ripple, startup and sensor rail transients. Resolve vendor land difference before accepting unchanged copper.

Other leads include [CL32B106KBJNNNE · LCSC · 51,635](https://www.lcsc.com/product-image/C138687.html?whichImg=pcb). See the decision file for conditions.

### F101 · 0885001.DR

Retain exact Littelfuse 885 logger input 1 A, 500 VDC. Nominal cold 78 mΩ and melting I²t 0.80 A²s. No supported substitute for this land and fuse curve. Request exact factory sourcing. Validate 885 stencil, hot derating, inrush pulses, source fault current, time to clear and harness/TVS/upstream coordination. Never up-rate.

### L151 · XAL6060-682MEC

Coilcraft shielded 6.8 µH ±20%. Same recommended land pattern. Maximum height rises from 3.1 to 6.1 mm. Require 3.0 mm extra Z clearance plus tolerance for enclosure and assembly. Verify winding polarity mark, heat, load-line L, DCR, peak current, saturation, core loss, ripple and EMC at 400 kHz. Keep XGL if height fails.

### R155 · TNPW060311K8BEEA

Vishay 0603, 11.8 kΩ 0.1%, 25 ppm/K versus 10. Verify the exact Vishay endurance test conditions. Recalculate the U151 loop using actual aging of both resistors. The single-component drift sensitivity gives 3.4574 V including ripple. Revert to the 10 ppm/K original if there is no credible full margin.

Other leads include [TNPW060311K8BEEA · DigiKey CA · 11,722](https://www.digikey.ca/en/products/detail/vishay-dale/TNPW060311K8BEEA/1606888), [PTFR0603B11K8N9 · LCSC · 3,715](https://www.lcsc.com/product-detail/C19679768.html?is_substitute=1&original_product_code=C861089&original_unit_price=0.0360). See the decision file for conditions.

### R165 · WF25P4R70FTL

Walsin 2512, 4.7 Ω 1%, 2 W, 100 ppm/K. Treat as a pulse qualification change. Overlay CRM pads. 3.46 V across 4.653 Ω implies 2.57 W initially ignoring FET resistance. Require derated pulse curves, repetition, cooling and stuck-on fault evidence. If overload evidence is insufficient, retain the original CRM part via external sourcing.

Other leads include [MFCR2512F4R70Q9R · LCSC · 3,375](https://www.lcsc.com/product-image/C42460607.html), [CRM2512-FX-4R70ELF · DigiKey US · 11,971](https://www.digikey.com/en/products/detail/bourns-inc/CRM2512-FX-4R70ELF/19202165). See the decision file for conditions.

### R513, R523 · PTFR0805B200KN9

RESI 200 kΩ, 0805, 0.1%, 10 ppm/K, 130 mW, 150 V. LCSC lists a +125 °C upper limit. Confirm local board temperature and derating. Replace R513 and R523 together. Validate gain with 1 kΩ R514/R524, differential drift, oil pressure ratio and saturation. Verify lower power rating.

Other leads include [RG2012N-204-W-T1 · Mouser · 852](https://www.mouser.com/en/c/passive-components/resistors/film-resistors/thin-film-resistors-smd/?power+rating=125+mW+%281%2F8+W%29&resistance=200+kOhms). See the decision file for conditions.

### U121 · LM5164DDAR

TI DDA0008B, 6–100 V 1 A. Drops Q1. Check 5 V timing and thermal envelope. JLC stock covers two net lots with little reserve. Replay the whole 5 V corner set with the final RON, shunt, ripple network and capacitance. Verify off-time, ripple, 4.9–5.1 V, startup, PGOOD and the 930 mA project ceiling under load.

Other leads include [LM5164DDAR · LCSC · 4,541](https://www.lcsc.com/product-image/C477928.html?lcsc_vid=RFZaV1NWQlkIUVEAR1hdAlZVFldcVQAFFAALAlNQQVUxVlNRT1hZUVRWR1ddVjtW&whichImg=0), [LM5164DDAT · DigiKey · 7,066](https://www.digikey.com/en/products/detail/texas-instruments/LM5164DDAT/9954208). See the decision file for conditions.

### U152, U153 · TPS22953DQCR

TI DQC0010A WSON-10. Preserves reverse blocking when disabled. Ambient maximum drops from 125 to 105 °C. Confirm CT, EN, SNS and PG limits for both switches. U152 drives enable and U153 PG is grounded. Retest reverse leakage, bulk inrush, 180 ms settling and thermal margin. Reject DSQ and TPS22954.

Other leads include [TPS22953DQCR · DigiKey · 2,398](https://www.digikey.com/en/products/detail/texas-instruments/TPS22953DQCR/5285378), [TPS22953QDQCRQ1 · Mouser · 45,672](https://www.mouser.com/en/ProductDetail/Texas-Instruments/TPS22953QDQCRQ1?qs=By6Nw2ByBD3P9K0xAPil5g%3D%3D). See the decision file for conditions.

### R102 · MCA1206MD3304BP500

Original manufacturer number. Fill previously blank catalog code only. Check voltage sharing, insulation and leakage in the input UV ladder.

Other leads include [MCA1206MD3304BP500 · DigiKey US · 6,911](https://www.digikey.com/en/products/detail/vishay/MCA1206MD3304BP500/12768326). See the decision file for conditions.

### R124 · RT0603BRD0743K2L

Original manufacturer number. Fill previously blank catalog code only. Check pulse voltage, dissipation and ripple injection with U121.

Other leads include [RT0603BRD0743K2L · DigiKey US · 956](https://www.digikey.com/en/products/detail/yageo/RT0603BRD0743K2L/1072527). See the decision file for conditions.

### R137 · CRCW0603120RFKEA

Original manufacturer number. Fill previously blank catalog code only. Check shunt current and 5 V operating limits at cold and hot corners.

Other leads include [CRCW0603120RFKEA · Mouser US · 485,432](https://www.mouser.com/en/ProductDetail/Vishay/CRCW0603120RFKEA?qs=HP0efwKA%252BANb9q4xlKAN1w%3D%3D). See the decision file for conditions.

### D103 · SMCJ24A

Littelfuse DO-214AB, 24 V, unidirectional, 1.5 kW at 10/1000 µs. No Q grade assumed. Check the existing SMC lands, orientation, standoff, hot leakage and clamp with wiring impedance. Replay load dump, reverse battery and energy sharing with protection FETs and both fuses. Preserve directional behavior.

### D1101 · SMCJ24CA

Littelfuse DO-214AB, 24 V, bidirectional, 1.5 kW at 10/1000 µs. No Q grade assumed. Check the existing SMC lands, orientation, standoff, hot leakage and clamp with wiring impedance. Replay load dump, reverse battery and energy sharing with protection FETs and both fuses. Preserve directional behavior.

### F1 · 0430451202

Molex 43045-1202, exact 12-way right-angle header. Preserve the leading zero in CAD. F1 is the main harness connector. Verify latch side, plating, locating pegs, all cavity assignments, factory manual insertion and mating harness.

Other leads include [0430451202 · Mouser · 4,870](https://www.mouser.com/en/ProductDetail/Molex/43045-1202?qs=N%252Bmdi5el9QItQLG8GalgpA%3D%3D). See the decision file for conditions.

### Q152, Q153 · DMG2302UKQ-7

Preserve both DMG2302UKQ-7 MOSFETs. Check threshold, hot RDS(on), R165 pulses, drain SOA and sequencing. Confirm the two distinct gate nets.

Other leads include [DMG2302UKQ-7 · Mouser · 62,445](https://www.mouser.com/en/ProductDetail/Diodes-Incorporated/DMG2302UKQ-7?qs=qSfuJ%252Bfl%2Fd4nL5iHhLXGjg%3D%3D). See the decision file for conditions.

### R110 · WPB2512QLR033FYR

Littelfuse 2512, 33 mΩ 1%, 2 W, 50 ppm/K. Special shunt footprint. Overlay 1.6 × 3.5 mm lands on 5.4 mm centers. Verify input drop, fault pulses, fuse clearing and hot derating. Correct stale HoRS description in parts.json.

Other leads include [WSL2512R0330FEA18 · Mouser · 11,597](https://www.mouser.com/en/ProductDetail/Vishay-Dale/WSL2512R0330FEA18?qs=d9nEWKVlhwsCfWsGBF0bjA%3D%3D). See the decision file for conditions.

### R160 · ERA-6AEB6341V

Panasonic 0805, 6.34 kΩ 0.1%, 0.125 W, 25 ppm/K versus 10. Check custom pads. Recalculate U152 SNS thresholds with R161 and leakage, 5 V dips, hot drift, discharge and restart timing. Check the 41-week listed replenishment lead.

### R503 · RNCF0603BTE36K5

Stackpole 0603, 36.5 kΩ 0.1%, 25 ppm/K. Recalculate OIL_OVP threshold at sensor rail, with companion tolerances, leakage and transient response. Confirm wattage and life drift.

Other leads include [RT0603BRD0736K5L · DigiKey · 47,162](https://www.digikey.com/en/products/detail/yageo/RT0603BRD0736K5L/5139092). See the decision file for conditions.

### R1131, R169 · RT0603BRD073K01L

Yageo 0603, 3.01 kΩ 0.1%, 0.1 W, 25 ppm/K versus 10. Check both custom pads. Repeat display UV/OV trip and restart analysis for R1131 including R1121 changes. Check R169 with R170 for bulk enable and reset timing. Label R1131 as the display divider return and R169 as bulk enable. Update both datasheets.

Other leads include [RT0603BRD073K01L · LCSC · 12,640](https://www.lcsc.com/product-image/C705772.html), [TNPW06033K01BYEN · DigiKey · 941](https://www.digikey.com/en/products/detail/vishay-dale/TNPW06033K01BYEN/13919117). See the decision file for conditions.

### R1213, R501 · RT0603BRD0727K4L

Yageo 0603, 27.4 kΩ 0.1%, 0.1 W, 25 ppm/K. Check both uses independently. Verify R501 OIL_UVLO limits against R503 OVP and R1213 flex-fuel ETH_IN_PLUS threshold, pin fault and aging margins.

Other leads include [RT0603BRD0727K4L · LCSC · 14,080](https://www.lcsc.com/product-image/C861274.html). See the decision file for conditions.

### U1201, U1202 · TLV3012BIDBVR

Preserve both B-grade comparators in DBV. Check both references, divider loading, trip hysteresis, power-off backfeed, propagation and reset behavior.

Other leads include [TLV3012BIDBVR · DigiKey · 1,718](https://www.digikey.com/en/products/detail/texas-instruments/TLV3012BIDBVR/19236305). See the decision file for conditions.
