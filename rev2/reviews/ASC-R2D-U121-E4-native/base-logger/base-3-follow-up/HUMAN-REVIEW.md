# Release decision for GR86 H2

**Hold both lots of 25. Before placing an article order, obtain written availability for the exact H-grade U101 and R1404, confirm allocation of the R125 candidate C136889, and obtain firm pricing and minimum buys for R122 and R123.** The matched files support an instrumented first article. The control board still has a reproducible simulated brownout. No serialized board measurement or written supplier allocation is present.

| Decision | Evidence needed to sign |
| --- | --- |
| Select the input-power change | Measure H2 loom/return, F101, D101 and Q101 voltage drops cold and hot at startup, during recording, and at 0.85/0.99 A. Compare the two approach directions around the measured trip points. Use the production 0.25 Ω limit. Check the candidate's full-H2 restart voltage and any extra key-off draw. |
| Accept automatic recording after crank | Run FA16/23/24 together with the real card seated. Allow one clean reboot and a recording gap. Check raw U202 and ESP_EN, hash and decode the prior and interrupted families, and time the first and sustained records. Capture battery and ignition in FA30 and replay on the bench. Close FA26 on the selected, hash-identified circuit. Verify 8.00 V protected cold start, 6.50 V shutdown, 5 V limits including uncertainty, switching/ripple, clean recovery and readable previous SD records. |
| Accept production programming | On the J201 fixture, demonstrate recovery of an interrupted first flash and both field slots. Confirm calibration-only re-entry, enrolled baud, throughput and the EXC injection interlock and residuals. Then run the normal per-serial station on a small pilot. |
| Accept fabrication and fit | Obtain written copper, width, plating, thickness and coupon commitments. Inspect U123 toe/stencil and confirm C131 retention and enclosure clearance on the populated assembly. |
| Release material and price | Obtain net placements plus feeder allocation for each lot. Confirm exact parts, both precision resistor prices and U121 carrier/consignment. Reconcile a landed cost against the retail objective. |

Record results in the 35-row traveler. Retain original captures, instrument and article identities, measured uncertainties and failed attempts alongside any subsequent correction. [Crank review and fixes](crank-review.md) · [Joined procedure](station/protocol/crank.md) · [Traveler](first-article.csv) · [Bench procedure](first-article.md) · [Power trials](power-decision.md) · [RFQ](quote-material.csv)

