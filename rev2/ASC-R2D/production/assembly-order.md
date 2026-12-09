# ASC-R2D fabrication and assembly RFQ

**Engineering review. Production order on hold.** Please quote the smallest supported instrumented build and separately quote 25 boards now plus another 25 approximately six months later. Give the minimum batch as well as a five-board comparison. Use the exact revision and hashes from the [submission manifest](../SHA256SUMS).

Use the [factory ZIP](../manufacturing/ENGINEERING-REVIEW-Factory-films.zip), [BOM](../manufacturing/BOM.csv) and [CPL](../manufacturing/CPL.csv). The [native ZIP](../manufacturing/ENGINEERING-REVIEW-Gerbers-and-drills.zip) is the stencil comparator. Factory fits all 340 placements on both sides, including the N8R2 module, both fuses, nine through-hole headers and J1201 shell. U401 PA1616D alone is owner-installed. Its 20 front paste deposits are removed. Keep all copper and mask at U401. R301 and R306 are DNP.

## Fabrication response

- Quote the four-layer stack on the [dimensioned drill drawing](../drawings/fabrication-and-drill.pdf). Requested finished copper is 70/35/35/70 µm nominal, 60/30/30/60 µm minimum, minimum 20 µm barrel plating and at least 90% of drawn trace width. Quote finished thickness 1.47–1.67 mm at the headers. Return the stack and tolerance per layer, laminate, dielectric dimensions, finish, impedance assumptions and a coupon or cross-section record.
- Confirm all 42 finished Ø1.02 ±0.05 mm plated terminals and nine Ø3.00 ±0.05 mm NPTH Micro-Fit locators. For USB4105-GF-A confirm the two Ø0.65 mm locators and four plated 0.60 mm shield slots, two 1.40 mm long and two 1.70 mm long. Return the actual tolerance for each feature. State any required custom process and fees.
- Mark up U1301's common mask opening, the solderable land, stencil apertures, web/registration and bridge inspection. At U1401 mark the distinct-net 0.15 mm gaps between pins 9/10/11 and the two intentional same-net shared openings. Supply top and bottom stencil settings, actual dam/registration capability, solder paste and reflow profile. Attach the two-sided placement preview and disposition each landmark in the [placement register](../assembly/factory-preview.csv).
- Confirm solder-side retention through the second reflow and the selective/wave/hand solder plan at the factory for the headers and USB stakes. Separate nine-header labor, shell soldering, inspection and yield allowance. Quote bare-board electrical testing against the [IPC-D-356](../manufacturing/electrical-test.d356), AOI and applicable X-ray. Return the actual test reports with first articles.

## Material and commercial response

Complete the [exact-MPN register](quote-material.csv) for each lot. It includes net quantity, historical allowance where available and separate supplier fields. Blank allowance or inventory means the supplier must provide the quantity. Prices, stock and historical public screening do not reserve material. Quote the actual attrition, setup loading and MOQ by part and side, covering at least 8,500 factory placements for each 25-board lot before loss.

Give explicit sourcing and loading dispositions for the exact non-library MPNs. R123 is a factory-order SKU. Confirm allocation before proposing the build. Price factory global sourcing, pre-order/private stock, customer consignment and confirmed standard-library material separately as applicable. Obtain reference-specific approval for every substitution. The owner installs U401 alone.

Separate PCB panels and finish, assembly setup for both sides, through-hole labor, stencil, materials, private sourcing, electrical test and inspection, freight and taxes. State quote lifetime, lead time and who owns and stores any six-month balance. For lot two, refresh stock, packaging, lifecycle and PCN/PDN against the accepted lot-one baseline. Include the supplier's quote ID, date, reviewed film/BOM/CPL hashes and approval for each exception.
