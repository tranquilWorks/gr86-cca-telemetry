# Two factory builds of 25 • HOLD

[Both dates by exact MPN](lots-HOLD.csv) · [Every change from E9.17](parts-delta-HOLD.csv) · [Priority reconciliation](priority-HOLD.csv) · [Public identity checks](public-leads-HOLD.csv) · [Native population](../inspection/population-HOLD.csv) · [Secondary joints](../checks/manual-joints-HOLD.csv)

| Operation | Per board | Each lot | Year |
|---|---:|---:|---:|
| Factory SMT, 144 top and 211 rear | 355 | 8,875 | 17,750 |
| Factory through-hole placements | 10 | 250 | 500 |
| Factory components | 365 | 9,125 | 18,250 |
| Factory through-hole joints including J1201 shell | 52 | 1,300 | 2,600 |
| Owner PA1616D | 1 | 25 | 50 |
| Owner joints | 20 | 500 | 1,000 |

Use JLCPCB inventory, preorder or accepted JLCPCB Global Sourcing for every factory part. No consignment, outside factory purchases, recurring repair or owner substitution. J1201 has 16 SMT contacts plus four stakes. The remaining through-hole joints are 42 header pins, four J202/J203 pins and two C407 leads. Require a blank assembly with selective solder and support for C407 after both SMT passes. Keep U401 paste-free and leave the five DNP sites empty. The owner fits only PA1616D after the required inspections. Follow the [programming sequence](../operator/SEQUENCE.md) before calibration and acceptance.

## Supply review

The [ledger](ledger.py) groups exact identities and checks suffix, code, manufacturer, assembly class and every reference against native XML. The 163 factory lines include ten new identities and 21 changed quantities. Nine left. The [priority file](priority-HOLD.csv) reconciles **all 34** missing E9.17 balances, **all 12** old single-lot deficits, the additional pooled deficit and every old or new MPN with a changed reference set. Its 76 distinct entries comprise nine retirements and 67 active lines. The public file identifies the latter by component and candidate code where available. Distributor pages identify parts for JLC intake only. No live balances, supplier responses or orders were obtained.

1. Submit [L121 7443551181](https://www.digikey.com/en/products/detail/w%C3%BCrth-elektronik/7443551181/3315119) and [D122 BZT52H-C24-QX](https://www.digikey.com/en/products/detail/nexperia-usa-inc/BZT52H-C24-QX/17296076) for exact JLC Global review after authorization. These are the only two without mapped codes. Require hot incremental inductance, saturation and fault limits on L121, and a verified clamp knee, leakage, polarity and QX suffix on D122.
2. R155 deliberately changes from Y to [W grade C6195386](https://item.szlcsc.com/7140455.html), paired with R174 across R156. The old Global offer does not transfer. R123 changes to [C2482678](https://jlcpcb.com/partdetail/SEI_Stackpole_Elec-RNCF0603TKW10K0/C2482678). Verify the [Stackpole grades](https://seielect.com/Catalog/SEI-RNCF.pdf), R122, R138, drift after solder and life, and both feedback networks at the actual tolerance corners.
3. Verify [U801 C2681320](https://jlcpcb.com/partdetail/TexasInstruments-TPS22917DBVR/C2681320), [C802 C1864295](https://www.lcsc.com/de/product-detail/C1864295.html) and [C805 C1845657](https://www.lcsc.com/product-detail/C1845657.html). Keep the 1% C0G pair. The 5% timing control violates the winding limit. Do not pool the new C802 with the 1 nF filters. Approve C407 insertion, vent, solder profile and shipping in writing. Confirm U121 EP process, D101 top-side SMT, J1201 factory shell joints and the power capacitor curves.
4. On the new floor quantities, the **11 one-lot historical deficits** are J1201, R1205, C127/C128, F1101, R1404, R115/R116, U101/U1103, R511/R521, R1121, U1102 and R131/R136. F101 and R165 also miss the pooled floor. Only R165 remains on CRM2512-FX-4R70ELF. Its old balance of 28 would cover 25 before extra losses, short of 50. R1205 needs the historical 16-piece loss for each setup. C127 and C128 retain [TDK CGA6M1X7S1A336M200AC](https://product.tdk.com/en/search/capacitor/ceramic/mlcc/info?part_no=CGA6M1X7S1A336M200AC) with C3833292, historical MOQ 17 against 50 each build. Preserve the preorder route.

The [historical ledger](../../E914/sourcing/preferred-lots-HOLD.csv) and [December offers](../../../reviews/B3-E9/3e4f6ba/jlc/offers/README.md) supply dated inputs only. There are 39 current MPNs without a matched historical stock observation. Each run uses the greater of net plus observed loss and the observed assembly floor. Apply MOQ per independent purchase or once to two complete setups. The resulting lower bounds are 9,286 each date or 18,401 pooled before rounding to packs. A missing input adds nothing to those arithmetic lower bounds. A blank current approval, balance, grade verification, lifecycle, setup, attrition, MOQ, pack, intake, allocation, shelf-life or cost field means **unknown and blocking**. No pooled allocation may also be counted in a separate purchase.

Refresh both dated orders six months apart with verified supply, shelf life, PCNs, dates, allocation, setup and landed costs. Quote board stack, controlled impedance, filled vias, assembly, inspection, coupons, fixture, shipping, duty, rejects, PA1616D, programming, calibration, enclosure, harness and media separately. No supported margin against a $100–150 selling target is available yet. Do not upload the historical production archive or any file in this study to a factory.
