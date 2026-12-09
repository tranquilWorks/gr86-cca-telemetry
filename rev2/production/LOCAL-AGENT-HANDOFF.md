# ASC-R2B production handoff

The active review candidate is the marked ASC-R2B in this directory. The asynchronous LM5013, D121 and L121 are implemented and routed. Use the native board, current 301-position assembly and linked results below. The earlier exact-BOM ASC-R2 and the original I32 remain historical comparison sources.

1. Reproduce the fabrication and firmware checks from the [project entry point](../README.md). Compare the factory preview with the [service artwork](../drawings/service-legend.pdf).
2. Obtain the exact 25-board supplier proof and private material allocation. [Cost and supply](cost-and-supply.md)
3. Resolve the 5 V sensor margin, display limiter hot SOA/fuse and shared ASC-source budget with the [first-article test sequence](../assembly/first-article-guide.md). Record actual observations in [FA01–FA32](../verification/first-article.csv).
4. Reconcile remaining formal findings, first-article test results and supplier process evidence before production sign-off. [Native and system regression](layout-review.md) · [Formal status](../verification/assurance/summary.json)
