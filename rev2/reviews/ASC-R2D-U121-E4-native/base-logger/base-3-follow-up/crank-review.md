# H2 crank review disposition

**A recording gap and one clean automatic reboot during crank are acceptable. Keep the BASE-3 control for the first measurement.** Production remains on hold. Determine whether the real logger and loom produce the modeled oscillation and whether recording restarts with the card seated. Resolve the article material exceptions before buying parts. [Instrumented procedure](station/protocol/crank.md) · [Independent review at a85c576](https://github.com/tranquilWorks/gr86-cca-telemetry/tree/a85c5769c449f42e0f0c2dfecbc8e32caca3cf9a/rev2/reviews/ASC-R2D-BASE-3-crank-review)

| Replayed in ngspice | Result |
| --- | --- |
| 48 original dynamic events | All fields matched. The control's three 13.5 → 6.5 → 13.5 V crank cases each stopped and restarted once. |
| 72 returns to a 12 V battery | All reached final modeled regulation. The control passed 20/24 clean-transition tests, restart memory 24/24 and the combined proposal 24/24. |
| Direct and slow returns | The control passed all 8 direct/slow cases. With ignition shed until 12 V it passed 4/4. It also passed 4/4 at the 11 V shelf. |
| 8.260 V shelf, ignition held | The control passed 4/8. At 0.99 A and 0.25 Ω, the stress and R135 +1% corners produced 115 and 61 U121 enable transitions on return with a 1.25 µs maximum step. |
| 16 demand sensitivity runs at that shelf | All 14 at 0.15–0.95 A passed. Both at 0.99 A cycled. The currents are modeled 5 V output demand. Logger input current during reset still needs measurement. |
| 12 late-stop runs at 8.317 V | Six shorter memory-proposal dwell runs contained one late shutdown. The six longer runs settled off without cycling. Preserve both sets. |
| Combined proposal thresholds | The 72 rising brackets span 10.832–11.217 V battery. The 72 falling brackets span 9.994–10.508 V. Raising ordinary restart voltage needs a separate operating-range decision. |

The 12 V endpoint is a bench stimulus. These runs establish converter behavior for the listed conditions. They do not measure processor resets, SD behavior, vehicle frequency of occurrence or a maximum acceptable restart time. The current PCB still has 295 failed criteria in 3,234 targeted control boundary cases. If the control cycles physically, compare a realizable restart-memory circuit with the combined proposal on the measured loom. Verify cold start, latch behavior during supply collapse, key reset, hot losses, quiescent current and the upper rearm corner before selecting parts. [Replay inputs and results](crank-replays.zip) · [Boundary data](power-trials.zip)

## Station changes and physical disposition

The issued analyzer accepted 13 successive 1.90 V readings on the recovered 3.3 V rail. Its replacement rejects that fault, an injected 4.65 V TP122 drop, a bad on-state 3V3 plateau and out-of-budget measured source or fixture load. The crank command also checks the independent ignition trace, raw reset, card supply, card contact, loop resistance, prior closed family, interrupted prefix, post-crank header and continuing records on the scope clock. It handles uninterrupted recording and a clean reboot. The archive contains the original failed reproduction, corrected replay and synthetic card/trace inputs for the issued command. [Station](H2-service-station.zip) · [Replay](REPLAY.md)

Keep FA16/23/24 linked on the article. Observe actual startup, reset and logging currents at cold and hot conditions. Use FA30 to record real vehicle battery and ignition and replay both on the isolated bench. Sign FA26 separately against the switching measurements. A persistent media failure can leave the current firmware waiting for removal. A run that needs reinsertion, another key cycle or a phone fails automatic recovery. All 35 physical rows await an article. [Traveler](first-article.csv) · [Human review](HUMAN-REVIEW.md)

The PCB, BOM, placements, fabrication data and firmware image identities match the reviewed control. Before buying even the article, obtain the exact H-grade U101, exact R1404, allocation for R125 and written R122/R123 prices. For 25 boards the last supplier snapshot has five short lines and twenty unknown, with no confirmed allocations. Obtain DFM and stack commitments and reconcile landed cost before releasing production. [Supplier instructions](supplier-instructions.md) · [Cost scenarios](cost-scenarios.csv)
