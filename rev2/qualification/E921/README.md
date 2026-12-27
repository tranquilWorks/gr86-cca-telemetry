# GR86 Rev 2 · E9.21 · internal review only

**Do not order the first article or either production lot.** The [editable PCB](cad/GR86_Rev1.kicad_pro), [logger and BOX](images/README.md) and [review package](quote/README.md) form one candidate. Electrical models still admit failures. No supplier has accepted the board, allocations or placement data. No powered test is implied. The E920 evidence remains intact. The historical filename does not identify the issue.

[Reproduce the audit](VERIFY.md) · [Printed sheets](checks/E921-HOLD.pdf) · [Placement](checks/placement-HOLD.pdf) · [H2 wiring](interfaces/H2-HOLD.pdf) · [Power decisions](power/README.md) · [Pilot and lot pricing](order/README.md) · [First article](bench/first-article/README.md)

## Order decision, December 27

**Do not spend against the current BOM.** On the December 27 04:10 UTC public check, 69 of 217 factory parts lacked the indicated assembly quantity even for two units. Neither the two-board comparison of $1,453.78 nor the two-start estimate of $240.33 per board includes PCB, shipping, tax or every factory charge. Even the nine best indexed Global price leads together would leave about $222 per board under the assumptions in [the cost review](order/README.md). The [bare-board comparisons](order/README.md#how-much-cash-would-the-first-start-tie-up) add $203.76 or $253.54 to the pilot and $10.91 or $13.46 per production board. The public stack fails verification. Confirm a delivered price on the actual drawing before considering a pilot.

1. **Before a pilot decision**, obtain [component and vehicle bounds](power/MEASURE.md), especially installed capacitance, launch current, reverse conduction and inlet behavior. The SD switch reaches 279.24 mA against 244 mA during modeled host unloading. [Moving the socket feed](power/BRANCH.md) introduces other violations. The [public stack reroute](design/STACK.md) leaves the overload and fails a wider USB tolerance challenge.
2. **In parallel**, resolve [supplier questions](factory/RFQ.md) on the exact artwork and [matched parts](order/inquiry-HOLD.csv). Confirm all 450 placements including C407, U401 left open, actual allocation, panel, enclosure and delivery. A pilot quote establishes neither availability six months later nor approval for series production.
3. **Only after a separate prototype decision**, use one instrumented sample within the confirmed minimum order and keep a second for comparison if the supplier allows two. Apply the [inspection and acceptance sequence](bench/first-article/ITP.md) to actual serials. Capture the coupled power and clock transitions, all three display routes, oil and USB thresholds, heat and road behavior. Keep both lots pending those results, full qualification, price and fresh allocations.

## What changed

- [Four factory MPNs](sourcing/DECISIONS.md) change. C177 and D101 move to machine-placement leads. R203 and R1407 share grades already used on the board, subject to acceptance. The two dedicated patterns, R203 move and local reset reroute retain all 1,390 pin assignments. C1105 now shows the fitted 50 V rating. The combined public price change is −$3.35 per board pooled. One manual SMT flag remains at F1101.
- [Recorder](recorder/README.md) treats read-side media EIO as terminal while seated, even across PG. [USB](interfaces/USB.md) drops stale service replies on reconnect. [GNSS recovery](system/TRIP.md) checks complete groups and suppresses withdrawn fixes. [Startup](interfaces/README.md) preloads the safe outputs and isolates CAN1 TX under standby. The three [BOX routes](dash-link/README.md) use the current source and expire recorder health after a lost transition.
- [Station checks](inspection/README.md) reject A03 startup current contradictions, A08 stale ramps, timing uncertainty and overcurrent, and I05 observations that do not belong to the retained history. [A08](inspection/CARD_SAG.md) applies 50 mV before the cut and 300 mV through the event. The [optical reader](display/EXPIRY.md) requires jointly interpretable evidence. The traveler remains empty.
- The [factory intake check](factory/CATALOGUE.md) requires the actual six-month interval for both pooled and separate purchases. Adjacent assembly dates cannot establish usable stock through the second lot.
- [CAM readback](quote/readback-HOLD.json) recovered 324 nets with no opens or shorts. Request the [full via process](quote/fill-HOLD.csv) first. The [450 placements](quote/CPL-HOLD.csv) have provisional origins only. Factory fits C407, header joints and J1201 stakes. Only U401 PA1616D goes to the owner after inspection. No consignment or standing hand correction.

The [updated purchase scenarios](order/README.md) and [unsent quantity worksheet](order/inquiry-HOLD.csv) supersede December 26 cost comparisons. The [new Monitor build](display/EXPIRY.md) addresses cached renewals and the 24 ms cadence failure. It still lacks an acquisition timestamp over the phone route. The [power alternatives](power/README.md) remain off the board.

## Review by printed sheet

The [reference index](audit/sheets-HOLD.csv) ties printed numbers to the actual PDF and XML. Two child sheets appear early in PDF order. A drawing review checks function, label, placement and interfaces. Native parity, readback, the mechanical and electrical witnesses and physical acceptance are separate decisions. The [contract](../../reviews/B3-E9/1eaaa67/PRODUCT.md) and tighter applicable inspection limits remain in force.

| Printed | PDF | Offline finding and remaining decision |
|---|---:|---|
| 01 Architecture | 1 | [Profile 7 and H2](operator/SEQUENCE.md) bind board and images. Require owner review of the whole package and approval by issue. |
| 02 Vehicle | 2 | [42 Micro-Fit contacts](interfaces/contacts-HOLD.csv) plus ancillary pins. Verify keyed mate, upstream fuse, two returns, open cavities, ASC variant and strain relief. |
| 03 Protection | 3 | [Energized input recovery](power/inlet-HOLD.csv) fails peak limits inside the voltage range. Measure the real source, hot RMS, fault containment and both loads. |
| 04 Main 5 V | 4 | [R128 and winding](power/rails-HOLD.csv) have conditional +11.415 and +99.798 mA. P/A/S/T have +4.674 mV. Verify current shape, headroom, EN, repeated recovery and thermal contact. |
| 05 Main 3.3 V | 5 | [U151](power/README.md) has conditional gain and step margins. Biased bank screens and [U152 reverse histories](power/reverse-history-HOLD.csv) fail. Need actual storage, SOA, shutdown and startup. |
| 06 Processor | 6 | [Image and linked paths](images/build-check-HOLD.txt) agree. Verify boot, RF, reset, RAM, watchdog and simultaneous workloads on the actual assembly. |
| 07 Service straps | 7 | [I04 before I05](operator/SEQUENCE.md). Verify blank identity and complete flash readback under reset control. Check VTREF loss, temporary boot straps and UART0 recovery. |
| 08 CAN1 | 8 | [TX isolation](interfaces/silence.py) with 500 kbit/s listen-only and R301 fitted. Instrument ACK, TX and error behavior from power-up through faults. Require zero drive. |
| 09 Navigation | 9 | [C407 retention](auxiliary/retention-HOLD.csv) has +52.534 mV in budget. Verify PA1616D, antenna, aged retention, PPS/UTC, 10 Hz operation and cold/hot fixes. |
| 10 Oil | 10 | [Opposed return cases](interfaces/dual-HOLD.csv) leave +133 ppm at 60 K in the 3σ peak case. Verify sealed gauge, 15 ft cable, drop, thermal drift and calibration over both boots. |
| 11 Indication | 11 | [Population](inspection/population-HOLD.csv) retains D601 and D605. Check actual power and processor indication during startup, faults and loss of power. |
| 12 Test | 12 | [Test and tool access](access/README.md) are geometric screens. Verify probe diameter, loading, shunts and isolated returns on the real fixture. |
| 13 Storage | 13 | [Recovery](recorder/recovery-HOLD.csv) distinguishes PG, removal, mount and sync. [U801](power/socket-HOLD.csv) fails 24 of 24 fitted current cases. Measure card power, unloads and durability. |
| 14 Acquisition | 15 | [Oil controls](recorder/oil-HOLD.csv) retain valid zero and stale faults. Verify full multiplexed schedule, conversion integrity, burden, uncalibrated counts and loaded cadence. |
| 15 CAN2 | 16 | [Service and status](interfaces/README.md) retain independent opt-in, standby and display control. Prove actual SPI timing, FD/GJP loss reporting, GPIO1 and no vehicle bridge. |
| 16 Dash | 17 | [Wired/Hybrid schedules](display/route-rate-HOLD.csv) meet simulated cadence. [Monitor](dash-link/sim/monitor-cadence-HOLD.csv) can display 279 ms old oil. Verify app delay, RS-485 guards, polarity, far-end signal and all three routes optically. |
| 17 Host and flex | 18 | [USB bounds](interfaces/README.md) miss the initial high trip by 5.35 mV unsorted. Prove reference screen, unplug, both orientations, impedance, no backfeed and real flex edge accounting. |
| 18 Motion | 19 | [Recorded groups](system/TRIP.md) need independent physical FIFO timing, six orientations, axes, lever arm and gap checks. No inferred vehicle alignment. |
| 19 Sensor 5 V | 20 | [U1401 starts](power/launch-HOLD.csv) include failed and incomplete solutions. Establish cycle and sliding limits plus every outlet with U501 enabled and all users drawing. |
| 20 Status | 22 | [Operator checks](bench/first-article/ATP.md) require visible GPS, fix, CAN, BLE and oil states. Check actual J705 under feedback loss and stalled SPI. |
| 21 Display cutoff | 23 | [Both branches](power/inlet-limits-HOLD.csv) need separate fuse, cutoff, recharge and thermal proof. Check BOX input, aggregate draw, cable and repeated faults. |
| 22 SD veto | 14 | [U806](power/handover-HOLD.csv) has a late voltage crossing after 24 earlier ones. Check the actual receiver through clamp, busy and rejoin. Never infer committed writes. |
| 23 Recovery | 21 | [Retrigger](checks/si/reset-retrigger-HOLD.json) retains second crossings. Verify U1402 12–28 ms, U202 180–420 ms, isolated card trip, discharge and at most one reset per dip. |

## Decision and operation

[Design review](design/README.md) records geometry, route, EMI-sensitive nodes, process and antenna limits. [Cooling](case/WALL.md) requires a proven path in the actual installation. A favorable wall, contact or dielectric is a condition to verify. The 12–16 V, 0–60 °C prototype envelope is not a parked-car rating. The ASC variant, frame maps, phone version, timing and harness need explicit confirmation.

1. Resolve [component and source measurements](power/MEASURE.md) before approving any new prototype scope. Use the smallest isolated fixtures that can discriminate the power failures. Any redesign requires renewed circuit, layout, sourcing and inspection review. A five-board pricing example is not a recommendation to build five.
2. Reconcile the [supplier inquiry](factory/RFQ.md) with actual account exports, exact machine data, board and fixture costs, two starts and C407 shipping. The [internal manifest](quote/internal-HOLD.sha256) binds the review copy only. The estimated pooled parts alone exceed the complete-unit target. Decide the premium after obtaining real terms.
3. Keep the board unpowered until independent approval and the [inspection plan](bench/first-article/ITP.md) permit the specific operation. Later use the [traveler](operator/TRAVELER.md), [programming sequence](operator/SEQUENCE.md), [acceptance tests](bench/first-article/ATP.md) and [raw evidence rules](bench/first-article/CAPTURES.md). Verify ≤2 s CAN1, ≤3 s calibrated oil and separate ≤5 s BLE and durable telemetry from each applicable F1 event. An empty header earns no time credit.
4. Retain [raw family and trip evidence](system/TRIP.md) during service. Crank may drop the recording. Require automatic recovery, a marked gap, no fabricated duration and no PG-only reset with valid RUN and logic. Test actual media, bus silence, calibration, fresh values and lap timing under simultaneous faults.
5. No engineering replay grants a purchase, upload, manufacturing, programming, energized, vehicle or production authorization. Keep each 25-board lot independent and require new stock and acceptance evidence at month six.
