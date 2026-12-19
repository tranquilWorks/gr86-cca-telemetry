# I01 • E9.15 • Approval checklist • HOLD

All rows are open. Use a separate signed, dated original per lot. Bind the source tree, package and manifest hashes, planned quantity and dates, reviewer identities, document references, approval scope and any restrictions. Never edit the sealed copy to record approval.

| Gate | Owner | Required evidence |
|---|---|---|
| [ ] Electrical | Power and independent reviewer | Review [all six configurations](../power/README.md) and the phase witnesses, including the startup and restart objections. Reject as issued until U121 current margin is resolved or a separately controlled test article is approved for that investigation. Require positive current margin through service, correct recovery and existing timing, FB, thermal and rail limits. Resolve input and charge restrictions. No assumed load reduction. |
| [ ] Design | Independent hardware reviewer | Review every schematic sheet, pin map, polarity, protection, antenna, harness and enclosure, D501 and C532, all six copper layers, drills, return paths and electrical limits. Resolve integrated verification scope and outstanding independent checks. |
| [ ] Supplier DFM | Fabrication and assembly | Signed [RFQ answers](RFQ.md) on exact stack, TDR and coupons, tee, clearance, foil, finish, fill/cap, fuse, mask, slots, pin gauges, strain, reflow and rear access. Confirm both placement overlays and 52 factory joints. |
| [ ] Components | Purchasing and engineering | Confirm every suffix, lifecycle, warehouse ID, timing, loss, pack, receipts and allocations for 25+25. R155 and C407 require approved intake. Confirm C407 pulse and shipping approval. No owner work beyond U401 in this package. |
| [ ] Commercial | Owner | Approve landed price per start and per expected good including two setups, GPS, all labor, support and rejects. Confirm available funds, quantity, scope and expiration separately from price target. |
| [ ] Process | Quality and bench lead | Approve fixture, gauges, enclosure, programming, safety, calibration, first-article and serial plans. Confirm access without removing headers. Define witnesses, retained samples, lot segregation and failure handling. |
| [ ] Authority | Owner | After closure issue a separate decision specifying the exact order and its purpose. No order by inference. A prototype authorization cannot release production or vehicle use. |

A change to board, part, firmware, supplier process, split or scope invalidates affected approvals. The E914 ZIP contains historical operator references. Attach the current E915 seal and procedure to any future approved revision. Keep failed records and reissue the modified package before requesting signatures. Use the [E9.15 inspection set](../operator/TRAVELER.md) on E9.13 hardware only. Each lot still needs its own first article, independent A09 and serial acceptance after build.
