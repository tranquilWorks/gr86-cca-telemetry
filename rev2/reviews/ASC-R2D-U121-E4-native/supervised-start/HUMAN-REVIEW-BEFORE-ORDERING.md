# Rev 2 checks before ordering

**Hold both 25-board orders.** E4.9 corrects the slow brownout in simulation. The PCB, Gerbers and factory placement data on this branch still describe the previous power stage. [Current schematic and results](README.md)

| What needs closing | Proposed fix and evidence to keep |
| --- | --- |
| Cold start and switching at the lowest local input | Run the unforced TI model from discharged capacitors. Check regulation, PG, bootstrap drive, winding current and gate pulses across the issued [7, 8) ms intervals and during sudden input loss. Obtain guaranteed low-drive timing from TI or measure it. A precharged or forced-COMP run answers a narrower question. [Replay](REPLAY.md) · [Issued limits](../../ASC-R2D-U121-timing.md) |
| Applicability of the 12 mV FB ripple minimum | The issued minimum belongs to the LM5013 constant-on-time controller. For the LM5146 voltage-mode replacement, obtain owner sign-off on replacement criteria and verify them on the board. Keep both the measured FB ripple and loop margins. |
| PCB, heat and factory supply | Route the hot loop, independent capacitor dampers, Kelvin shunt, supervisor and thermal pads. Verify schematic/board parity, DRC, copper temperatures and first-article BOM/CPL alignment. Obtain dated factory allocations for the complete population. R142 previously showed only seven orderable units for two 25-board lots; approve and requalify a substitute if needed. [Shunt listing](https://jlcpcb.com/partdetail/VishayIntertech-WSK25125L000FEA/C1517444) |
| First article and production release | Capture local VIN, TP122, gate/bootstrap, FB, PG/reset and winding current across loaded startup, brownouts, steps and temperature. Keep raw traces, probe setup, uncertainty and board serial. Generate the final manufacturing files and hashes from the accepted board. [First-article plan](../../ASC-R2D-power-eco/first-article.csv) |
