# GR86 Rev 2 • E9.19 power and recorder integration

**HOLD both lots of 25.** This engineering candidate has [87 open connections on 34 nets](checks/unrouted-HOLD.csv), unresolved electrical limits and no manufacturing approval. Start with the [closure report](../../reviews/B3-E9/4633528/RESULTS.md), [independent findings](../../reviews/B3-E9/4633528/INDEPENDENT.md) and [reproduction instructions](VERIFICATION.md).

Open the [KiCad project](cad/GR86_Rev1.kicad_pro), [schematic](cad/GR86_Rev1.kicad_sch), [PCB](cad/GR86_Rev1.kicad_pcb), [21-sheet PDF](checks/E919-HOLD.pdf) or [placement views](checks/placement-HOLD.svg). GR86_Rev1 preserves the project hierarchy. The candidate revision is B3-E9.19.

| Evidence | What to review |
|---|---|
| [Recorder events](recorder/README.md) and [held images](images/README.md) | A falling GPIO48 or opening detect invalidates media access. Interrupted work loses eligibility. Full logger source and the unchanged display have separate identities. |
| [5 V, enable and SD](buck/README.md) | R140, C141 and C132 change EN tracking. C802 and C805 pair a 9.4 nF ramp with a 90 ms access delay. Review positive EN excess, the R128 measurement and installed capacitance first. |
| [3.3 V and backup](auxiliary/README.md) | R153, R156 and C170 improve simultaneous load-step margins. The lower capacitance, drift, backfeed and charger-tail stresses remain open. |
| [Geometry](design/README.md) and [part changes](checks/component-delta.csv) | Two new passives and six replacements. No track or via relocation. Final routing awaits electrical and process evidence. |
| [Factory ledger](factory/README.md) and [unsent request](factory/RFQ.md) | JLCPCB fits 357 SMT and ten through-hole parts. The owner fits only U401 PA1616D. Both dates lack allocations. |
| [Inspection](inspection/README.md) | Offline receipts bind board, population, source and both blank readbacks. All 16 [physical dispositions](bench/first-article/record.csv) remain blocked. |

No order archive is issued. Prior manifests, artwork, traveler identities and blank logger images cannot authorize this revision.
