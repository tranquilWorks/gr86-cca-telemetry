# GR86 Rev 2 • E9.18 power and assembly candidate

**Experimental, 84 open connections. Keep both 25-board lots on HOLD.** [Decision record](../../reviews/B3-E9/54cac7d/RESULTS.md) · [Independent review](../../reviews/B3-E9/54cac7d/INDEPENDENT.md) · [Evidence replay](VERIFICATION.md)

Open the [native KiCad project](cad/GR86_Rev1.kicad_pro), [schematic](cad/GR86_Rev1.kicad_sch), [PCB](cad/GR86_Rev1.kicad_pcb), [schematic PDF](checks/E918-HOLD.pdf) or [five placement views, both faces](checks/placement-HOLD.svg). The inherited GR86_Rev1 filename preserves the project identity. The hardware is revision B3-E9.18. Nothing here is order artwork or a permission to build.

| Review | Decision | Remaining limit |
|---|---|---|
| [5 V, startup and crank](buck/README.md) | Keep LM76002-Q1. Tighten the divider, add C140, change C139, protect EN with a VIN-fed follower and stage U405. The modeled 14 V recording window qualifies. | Measure loop, EN, SW, drift, faults, pulse duty and temperature. Keep the [solver discrepancy](buck/REPLAY.md) visible. |
| [Logic and backup](auxiliary/README.md) | Remove C206 and 15 associated parts. Retain C162, controlled discharge and the independent C407 store. Revise both capacitor banks, trim and phase lead. | The 25/25 µF case still fails. Verify installed effective capacitance, reverse current and hot backup leakage. |
| [SD startup](buck/recorder-HOLD.csv) | Reverse-blocking U801, independent 1 kΩ discharge and 2.50 nF CT. The 24 fitted trials pass. | Require measured card rise, early current, pin injection, reset and retries. Observe first durable sync and BLE from F1 within five seconds each. |
| [Geometry](design/README.md) | Correct C407 lead fit. Preserve the six-layer platform, probes and existing signal copper. | [34 nets need routing](checks/unrouted-HOLD.csv). Resolve supplier stack, hole and registration limits first. |
| [Factory](factory/README.md) | 365 factory placements per start. Owner solders PA1616D only. | Qualification and dated JLCPCB sourcing remain open. |
| [Inspection](inspection/README.md) | Reject reuse of any prior signed I04 at claim and packaging. Bind every form to this population. | Only disposable captures were used. All 16 [traveler rows](bench/first-article/record.csv) remain blocked. |

Start with the effective-capacitance and loop requirements and the [physical capture plan](buck/COUPON.md). Obtain supplier process limits in parallel when separately authorized. Keep the previous qualification records and physical control identities separate. Any future routing, component or image change requires a new binding and fresh affected verification.
