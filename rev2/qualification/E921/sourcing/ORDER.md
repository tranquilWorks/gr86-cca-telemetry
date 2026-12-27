# Purchasing review · December 26, 2026 UTC · HOLD

**Historical comparison.** Use the [later pilot and lot analysis](../order/README.md) for current decisions. It includes the December 27 04:10 UTC sweep, tier and storage choices, and revised owner-part pricing. The earlier figures below remain as reproducible controls.

**No quantity is ready to order.** Use the [public estimate](../factory/CATALOGUE.md) for comparison and [the factory return](../factory/response-20261226-HOLD.csv) for actual terms. First-article minimums, usable inventory and delivery dates are unknown. No approval, reservation or shipping assumption has been entered.

**Later read** — [Use the December 27 04:10 UTC update](../order/README.md) for the current pilot alternatives and shortage list. These earlier observations remain for traceability.

## Two setups six months apart

The second [217-line read](recheck-HOLD.csv) at about 21:09 UTC changed 36 public counters. The first [fixed capture](../factory/public-20261226-HOLD.csv) remains the basis of the inspection packet. Identity, assembly flags, price tiers, minimums, zero balances (61), shortages for A (75), A+B pooled (79) and two separate purchases (81) did not change. All 217 lines still need authenticated terms. Source page digests changed, so preserve the two observations separately. The [line-level priorities](priorities-HOLD.csv) include a disabled L121 buy flag despite 162 indicated, the manual F1101 flag, C1404/C1405 missing manufacturer identity, C407 secondary work and nine library identities requiring acceptance. F1101 still needs factory machine placement.

[Mixed purchasing](mix-HOLD.csv) compares two price-optimized independent 25-board starts to one annual purchase with a full year of rounded single-reel storage loss and both setup losses. The cheaper **trial** uses separate purchases for 24 lines and pools 193. No mixing of regular and Global balances within a line. A later setup gets no credit for leftovers from the other purchase. The cost difference column gives the maximum additional pooled fees the line can tolerate, before time value or obsolescence. A negative difference favors separate purchases. All trial columns use indicative USD and can include disabled or unavailable parts. The adjacent counter-only columns consume the later counter once and require the public buy flag. Eighty lines lack even that support. Actual route and accepted cost are blank.

| Factory parts only | Annual USD | USD per board |
|---|---:|---:|
| Two minimum buys | 12,639.24 | 252.78 |
| Annual minimum before storage | 10,870.28 | 217.41 |
| Annual with storage stress | 11,021.74 | 220.43 |
| Mixed with storage stress and all price breaks | 10,433.09 | 208.66 |
| Annual with all price breaks before storage | 10,333.47 | 206.67 |

The mixed case saves only $29.98 annually versus applying the same price-break search to every line with storage. One extra fee can erase it. Seek a single pooled purchase first where month-six recovery and pricing are guaranteed. If that fails, price the affected parts separately. Recheck quantities and real pack increments. A staged 2027 order cannot depend on today's public stock. There is no supported path to $150 complete based on these observations. Keep [the four electrical decisions](DECISIONS.md) even if the resulting price needs owner review.

## F1101 machine placement

Use F101 as a process comparison when requesting an exception. The [Littelfuse 885 drawing and packaging table](https://www.littelfuse.com/assetdocs/littelfuse-fuse-885-datasheet?assetguid=F4426CF6-2A53-41B3-B8DA-211F7A44FAD1) give one body and recommended land pattern, a lead-free reflow profile and a D reel of 1,500 pieces to EIA-481-D. The [public records](recheck-HOLD.csv) agree on the body and reel. JLCPCB lists [F101 0885001.DR](https://jlcpcb.com/partdetail/C2879865) for SMT and [F1101 08851.25DR](https://jlcpcb.com/partdetail/C3163938) for manual work. Both [placements](../factory/positions-HOLD.csv) use the same 885 footprint on top. Their [provisional angles](../quote/CPL-HOLD.csv) differ by 180°.

Ask for the exact 1.25 A reel, feeder, pickup face, rotation overlay, profile and marking inspection against the 1 A station. Return two separate machine approvals and a wrong-rating check at first article. A common package does not establish machine eligibility. A 1 A substitution would change display protection. Keep the exception open until the factory accepts the correct rating and automated placement.

## Assembly and GNSS sensitivity

[Per-start calculations](sensitivity-HOLD.csv) supplement the original $254.02 pooled scenario. They use the same [Standard PCBA schedule](https://jlcpcb.com/help/article/pcb-assembly-price), rechecked December 26, and change three assumptions.

1. Model [Newark 96AJ1365](https://www.newark.com/adafruit/5186/ultimate-gps-module-pa1616d-99/dp/96AJ1365) at $19.55 for the owner's U401. It listed Adafruit 5186 to order with three weeks standard lead, without a 50-unit commitment. [Adafruit 5186](https://www.adafruit.com/product/5186) lists $17.96 at 10–99 and showed 14. If the 14 and 36 additional at $19.55 were all obtainable, annual outlay would be $955.24 before shipping. Check [DigiKey 1528-5186-ND](https://www.digikey.com/en/products/detail/adafruit-industries-llc/5186/15204092) separately. Its indexed US page indicated $19.95, with no verified current supply. [Mouser 485-5186](https://www.mouser.com/ProductDetail/Adafruit/5186?qs=TCDPyi3sCW2V5Ck7HokPFA%3D%3D) returned different regional balances. The US page showed zero. Match bare CDTop PA1616D, marking, firmware, antenna and pinout before relying on any lead. No other owner-installed part or distributor feed to the factory.
2. Sensitize 211 unique feeder loads versus 243 by face. Apply X-ray tiers separately at each start. The public flag identifies only U1301. The package screen includes D402, D801, U1101, U121, U1301, U1401, U151, U152, U202, U501 and U806 based on leadless or exposed-pad package names. One further trial includes the module U201. Obtain the real X-ray and voiding plan for every inaccessible joint, including power pads, independent of billing flags. Do not assume any inspection is optional.
3. Include $0.45 per setup as a placement-review sensitivity and packing at $0.50 per setup plus $0.00003 per cm² using the 120.8 × 99.0 mm bounding rectangle for each board. The actual panel and shipping method are unknown. Do not automatically add the conditional handling fee or count the $0.48 SMT minimum as a second per-board fee.

With the eleven-site screen the indicative subtotal becomes $3,085.28 for a five-board trial, $7,415.47 for a separate 25, or $13,061.98 ($261.24 each) for pooled minimum buys over both setups. The mixed sensitivity gives $252.50 each. These omit the bare PCB, special tooling and process costs, storage fees, programming, inspection, test, owner labor, rejects, freight, tax, duty not already paid and all [remaining exclusions](scenarios-HOLD.csv). The adapter, harness, media, sensors, enclosure, installed BOX and vehicle work are separate. The five-board example establishes neither the supplier minimum nor a safe prototype quantity.

Run `python3 -B sourcing/economics.py`, `python3 -B sourcing/options.py` and the market gate in [VERIFY.md](../VERIFY.md). Use the [kit](../../../reviews/B3-E9/1eaaa67/PROCUREMENT.md) for dated offer normalization and the [factory receipt reader](../factory/catalogue.py) for the independent evidence check. Leave substitutions and unpriced items unresolved until the underlying transaction evidence is available.
