# Reevaluate Rev2 for recurring 25-board builds

Historical ASC-R2 research. The [ASC-R2B layout and current stock evaluation](layout-review.md) identifies the issued configuration.

Start from the parent repository's `design/rev2-production-25` branch and use the actual KiCad sources and manufacturing exports under `rev2/`. The December 8, 2026 sourcing snapshot and quote variant were issued at `d4aad44a76677fd13e44556b5e579b962b25f634`. Treat the previous conclusions as candidates to challenge with fresh evidence.

## Target

Plan for 25 assembled boards per order, twice yearly. The bare U401 PA1616D is the sole owner-soldered part. JLC or another contracted assembler fits every other production part, including externally sourced material, both fuses, the nine through-hole headers and the rear Q1102. The owner then flashes through J201 and runs the ITP. Keep the board and harness interfaces compatible unless you identify and document a necessary design change.

## Rerun the analysis

1. Read [the sourcing review](README.md), [alternate candidates](alternates.csv), [lifecycle evidence](lifecycle.csv) and [the 5 V stage study](research/power.md). Trace any proposed changes against the current schematic, routed pads, upstream protection, enclosure and actual fitted BOM.
2. Refresh exact JLC MPN matches and authorized distributor alternatives. For each constrained code show quantity for one 25-board order and two separate orders, assembly attrition, usable supply channel, lifecycle evidence and remaining allocation or carrier constraints. Treat distributor stock, JLC public stock, presale and received private inventory as distinct. [Stock and quote commands](README.md#regenerate-the-quote-and-stock-report)
3. Recheck U121 first. Compare a firm allocation or lead time for either LM5164-Q1 carrier against the proposed LM5013-Q1 stage and any newly verified option. Evaluate loaded low-input startup, SW on-time and feedback ripple, 5 V/PG timing, inductor and catch-diode ratings, upstream fuse/current limits, heat, fault recovery and parked current. Keep the alternate regulator off the existing artwork. Assess U202's reset behavior and separate packing-only changes from substitutions needing mechanical or electrical qualification.
4. Return a commit or PR URL, a concise delta from the December snapshot, updated exact-MPN evidence and a quote or release disposition. For each change identify the limiting condition, measured or calculated margin, and first-article check still needed. If the PCB changes, regenerate the native checks, BOM, CPL, Gerbers and electrical-test data using the project workflow. Keep simulated or expected results labeled as such.

Current deliverable is an engineering quote variant on the issued Rev2 copper. Its U101 carrier and U202 candidate are defined in [quote-variant.csv](quote-variant.csv). The new power stage is a design proposal and retains open bench gates. Use [the first-article sheet](../verification/first-article.csv) to record actual measurements.
