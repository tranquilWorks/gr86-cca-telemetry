# GR86 E9.16 • regulator decision • HOLD

**Replace U121 for the next engineering build. Do not order.** E9.16 is an assessment and an offline inspection revision. E9.13 remains the issued physical design and E9.14 remains its held package. No trial entered either. Both 25-board lots, supplier upload, purchasing, fabrication, assembly, release and vehicle use stay blocked.

| Question | Finding | Evidence |
|---|---|---|
| Keep the 6 µH circuit? | No. Corrected 14 V service write has 192 early pulse ends and −169.267 mA to the peak floor. | [Controls and physical state model](power/README.md) |
| Fit 18 µH and change reservoirs? | No. A 7.400 mV startup reversal and 14 short intervals after voltage recovery persist. | [Signed results](power/decision-HOLD.csv) |
| What comes next? | Evaluate LM76002QRNPRQ1 and isolate U153 before discharge. Input surge, feedback and actual restart need proof. | [Replacement experiment](power/REPLACEMENT.md) |
| Does recovery work? | Simulated rail restart and compiled retry paths demonstrated. The slow successful case leaves ~256 ms before extra delay. Physical sync, BLE and UTC evidence open. | [A01](power/README.md#automatic-recovery) |
| Can the operator proceed? | No. Forms stop at I01. Prewrite interlock, shutdown order and gap checks exercised with synthetic data. | [Traveler](operator/TRAVELER.md) · [Procedure](operator/SEQUENCE.md) |
| Is the supply path closed? | No. Process, retention and allocations remain open. JLCPCB fits everything except U401. | [Factory dossier](manufacturing/README.md) · [I01](manufacturing/SIGNOFF.md) |

[Review and closure tests](../../reviews/B3-E9/f4c8288/RESULTS.md) · [Verification](VERIFICATION.md) · [File inventory](SHA256SUMS) · [E9.15 evidence](../E915/README.md)
