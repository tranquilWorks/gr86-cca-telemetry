# GR86 E9.16 • regulator decision • HOLD

**Replace U121 for the next engineering build. Do not order.** E9.16 is an assessment and an offline inspection revision. E9.13 remains the issued physical design and E9.14 remains its held package. No trial entered either. Both 25-board lots, supplier upload, purchasing, fabrication, assembly, release and vehicle use stay blocked.

| Question | Finding | Evidence |
|---|---|---|
| Keep the 6 µH circuit? | No. Updated 14 V screen has 189 early ends in the window, 187 within 566 complete periods. Peak reserve is −169.266 mA. | [Leakage and isolation](power/charge/README.md) · [Controls](power/README.md) |
| Fit 18 µH and change reservoirs? | No. A 7.400 mV startup reversal and 14 short intervals after voltage recovery persist. | [Signed results](power/charge/comparison-HOLD.csv) |
| What comes next? | Evaluate LM76002QRNPRQ1 and isolate U153 before discharge. A plain divider misses the centered ripple budget. Input surge, loop stability and restart need proof. | [Replacement experiment](power/REPLACEMENT.md) |
| Does recovery work? | Simulated rail restart and compiled retry paths demonstrated. The slow successful case leaves ~256 ms before extra delay. Physical sync, BLE and UTC evidence open. | [A01](power/README.md#automatic-recovery) |
| Can the operator proceed? | No. Forms stop at I01. Nonblank lockout and raw A01 gap replay passed synthetic challenges. | [Traveler](operator/TRAVELER.md) · [Procedure](operator/SEQUENCE.md) |
| Is the supply path closed? | No. Process, retention and allocations remain open. JLCPCB fits everything except U401. | [Factory dossier](manufacturing/README.md) · [I01](manufacturing/SIGNOFF.md) |

[Review and closure tests](../../reviews/B3-E9/f4c8288/RESULTS.md) · [Verification](VERIFICATION.md) · [File inventory](SHA256SUMS) · [E9.15 evidence](../E915/README.md)
