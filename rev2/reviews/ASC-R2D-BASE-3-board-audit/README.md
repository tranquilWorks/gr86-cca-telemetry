# GR86 H2 logger board audit

**Keep the 25-board order on hold.** Before paying for the instrumented article, resolve the seven open drill and paste intersections, replot both assembly drawings, approve the placement import and secure the exact parts. A controlled prototype can then answer the outstanding power questions. The existing documents and test station do not support a production decision.

[All 67 findings](Findings.md) · [Sortable review workbook](Review.xlsx) · [12-page illustrated board atlas](Board-atlas.pdf) · [Methods and standards](Methods.md) · [Raw tables, traces and scripts](Evidence.zip)

**Review only** · 13 December 2026 · ASC-R2D BASE-3 · H2 · profile 6 · electrical issue E1. No copper, design values, firmware, factory files or test verdicts were changed.

## What changes the decision

| Decision | Evidence | What I would do |
|---|---|---|
| Before building the article | **A01**. The 0.30 mm bores at U121.8, C125.2, R161.2, R163.2, C155.2, C157.1 and R153.2 overlap stencil and mask openings. The R153.2 bore lies entirely in the opening. | For an unchanged control, obtain explicit fabricator approval for filled, planarized and copper-capped vias, with cost and process documented. For the next artwork, move them outside the solderable lands and registered mask web. Recheck both faces. See atlas p. 2 and [via process options](https://jlcpcb.com/help/article/pcb-via-covering). |
| Before assembly | **A02–A04**. Both A4 plots cut off hardware. Eighteen fitted origins fall outside the page, including J1201 and U153. All 315 placement coordinates agree with CAD. | Fix the plot origin only. Verify the contract manufacturer’s nozzle and rotation mapping. Get exact sourcing and quotes for U101, R1404, R125, R122 and R123 and close remaining code exceptions. |
| Before trusting test results | **P02–P04**. One simulated load interval averages 544.894 kHz but contains a 915 ns cycle. The issued bench analyzer rejects it. Both the issued and proposed station versions accept a header recorded with zero SD socket voltage and accept 5.90 V while PG remains high in a recovery gap. | Use the same eligibility and acceptance logic in the model and the lab. Add the supplied fault cases and reject impossible timestamps. Distinguish an electrical pass from a durable logging pass. See atlas p. 12. |
| Before approving production | **P01, P05–P07**. Only 20 of 24 modeled returns are clean. At the 8.260 V **battery** shelf a +1% R135 case shows 61 converter enable edges. Actual CPU restart count is unknown. | Measure the complete hot and cold input path and logger demand. Test separate restart and dropout logic. A single permitted crank interruption must end in automatic, durable logging with the card still seated. |
| Before treating the design as qualified | **D01, D06–D08**. All 35 physical traveler rows are open. The favorable model cases do not establish installed operation. | Agree on the vehicle environment, assembly process, test levels and pass limits. Record the instrumented unit, modified pilot and production releases separately. |

## How I would lay out the next revision

1. **Lock mechanical interfaces and protection first.** Place the harness shells, RF and USB openings, card access and fastener volumes. Route J701 into D501 immediately. The existing path from the jack to the clamp is about 131 mm, versus 47 mm to R511. Move U501 and the sensor reservoir closer to the port bank. See S01–S05 and atlas p. 4.
2. **Rebuild the power floorplan.** Place U123 beside U121’s actual input to avoid sensing through roughly 97 mm of path. Compact the high-current inputs, switching loops and gate returns. Separate the two power-good sources for diagnosis. Keep U1401 output ceramics and feedback local. See P07–P15 and S06–S08.
3. **Restore the return paths.** Reserve In1 for ground and leave solid In2 reference corridors for fast rear routes. Move SPI clock away from its interrupt, currently 0.163 mm apart over 21.50 mm. Separate SD clock from ADC ready and the analog input. Keep USB together around the GNSS projection. See R01–R10 and atlas pp. 6–11.
4. **Clean up the actual connector turns.** A normal perpendicular entry into a land is sound. Seven nearby square turns merit inspection. Rework the four power and data elbows at F1.3 and J801.1/.3/.7 first. Preserve direct ground ties unless a smoother path also improves current return. See R04–R05 and atlas p. 3.
5. **Protect the good design decisions.** Keep the vehicle CAN TX break and open termination, independent USB CC pulls, R807 at the SD clock source, single-bit card interface, isolated U401 installation and E1 linked test directory. Match pin-to-pin routes before adding tuning. The USB paths are already close in scalar length.

## What checked out

| Scope | Result |
|---|---|
| Correct source | The [active design commit](https://github.com/tranquilWorks/gr86-cca-telemetry/commit/ce1834ecd88f3e2347ed5982f8ff7b13d6ebae1a) changes drawings. E1 PCB and the matched control have identical bytes. The older Rev1 file stem is historical. |
| Schematic and PCB | 21 sheets, 405 symbols, 4,033 fields, 1,127 pins, 276 nets. Native ERC, DRC and schematic parity passed. Five additional footprint and courtyard checks also passed. All 474 direct PDF link annotations target pages in the set. |
| Manufacturing connectivity | All four copper films and drills reconcile with the IPC-D-356 test file. No opens, shorts, unmatched records or unprobed conductive groups. The 49 release hashes and 599 internal archive entries match. |
| Board-wide review | 411 footprints, 1,144 numbered lands, 5,401 line segments totaling 8.526 m, 749 vias, 118 connector track exits, 923 stencil openings and all 40 probe coordinates. The atlas uses nominal, top-view XY on every layer. |
| Population | 175 BOM rows, 134 factory MPNs, 315 placements including eight through-hole-only operations. 130 front and 185 rear placements, one owner fit, 47 DNP, 42 fixture/open sites and six mechanical holes. The workbook covers every MPN. |
| Numerical reproduction | Eleven result files regenerated byte-for-byte, including 13,632 passing operating cases and 32 expected failures. Separate cycle, timestep and fault-injection checks identify gaps in what those passes prove. |

## How to use this review

The [inventory](Findings.md) distinguishes measured geometry, reproduced behavior, model limits, engineering screens and missing evidence. The [workbook](Review.xlsx) adds a filterable component and placement ledger, geometry tables, test results, an E1 sheet crosswalk and the unchanged physical traveler. The [evidence archive](Evidence.zip) includes the raw cycle captures, input mutations, replay hashes and review scripts. Source and standards links are in [Methods](Methods.md).

**P0** requires a decision at the named gate. A01–A04 concern procurement and assembly. P02–P03 concern test credibility. P01 and D01 block production. **P1** items need engineering disposition or qualification. **P2** items improve layout, maintainability or process control. These priorities are reviewer judgments. The 67 entries include 23 direct observations, five reproduced findings, four model limitations, 23 engineering screens and 12 open evidence requests.

The scope is a desktop audit. No assembled article, vendor-specific impedance solution, live supplier allocation, operator inspection or environmental test was available. Numerical distances and sensitivity results are useful for redesign and test planning. They cannot demonstrate physical reliability, EMC compliance or a specific manufacturing yield.
