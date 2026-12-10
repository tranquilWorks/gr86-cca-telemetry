# E4.13 main 5 V rail

**Hold both 25-board orders.** E4.13 corrected the three E4.12 hot brownout recovery failures. R138 changed from 36 kΩ to 30.1 kΩ. That raises the startup monitor threshold and lets the output recover under load. All 132 local averaged tests passed and the finest repeat of the worst case stayed above 4.9514 V at the 38 ms deadline. The previous circuit reached 4.8502 V in the original screen. [Before and after waveforms](evidence/hot-recovery.pdf) · [Plotted samples](evidence/hot-recovery.csv.gz) · [All local tests](evidence/local-restart.csv) · [Finer repeats](evidence/local-fine.csv) · [Resistor trials](evidence/resistor-trials.csv)

All 4,512 issued operating cases and 256 timing cases passed the averaged voltage, current and enable checks. All 16 deliberately hard-connected bank controls failed as expected. The finer-step minimum was 4.900759 V on timing row 14, about 0.76 mV above the limit. The largest full-record voltage in the issued positive screen was 5.098149 V. All 32 upstream supply cases started and recovered. All 16 hiccup-model cases recovered without a trip. [Every issued result](evidence/issued.csv.gz) · [Fine-step repeats](evidence/issued-fine.csv) · [Minimum-voltage samples](evidence/timing-14.csv.gz) · [Peak-voltage samples](evidence/main-3711.csv.gz) · [Upstream supply](evidence/main-feed.csv) · [Hiccup model](evidence/hiccup.csv)

The small-signal analysis passed all 68,157,440 combinations, with minimum phase margin 48.43° and minimum gain margin 10.89 dB. There are 18 completed powered start / clock-loss switching cases in this snapshot. Their per-cycle minimum FB ripple was 19.420 mV and the longest measured high pulse was 899.08 ns. Their final 24 µs windows spanned 4.9464–4.9795 V. The cold, fully discharged fixture has a separate 7–8 ms observation window. Local VIN and bootstrap can fall below the 7 V condition for TI's minimum timing specifications. [Loop results](evidence/loop-summary.json) · [Powered windows](evidence/powered-windows.csv) · [Individual gate cycles](evidence/powered-cycles.csv) · [Switching decks and trace samples](evidence/powered-traces.zip) · [TI timing conditions](https://www.ti.com/lit/ds/symlink/lm5146-q1.pdf#page=9)

KiCad verified the 99 power-sheet references, preserved all 368 references on other sheets and reported zero ERC findings. R138 is Vishay TNPW060330K1BEEA, 0603, 0.1%, 25 ppm/°C. Use the schematic overlay over the issued baseline and the editable engineering board for this revision. [Schematic overlay](schematic-delta.zip) · [Power schematic PDF](evidence/power-schematic.pdf) · [Native netlist](evidence/native.xml.gz) · [Parts list](evidence/power-parts.csv) · [ERC](evidence/erc.rpt) · [Fitted design delta](evidence/fitted-delta.json) · [Exact resistor](https://www.mouser.com/en/ProductDetail/Vishay/TNPW060330K1BEEA?qs=rhzOH%252BTaZWtYazFljIbnWg%3D%3D)

The native board currently has 49 open connections and 0 schematic-parity findings. The board has four copper layers. Silkscreen markings retain their original text size, and the high-side gate route is 2.62 mm without vias. Discharged switching qualification, remaining routing, routed thermal and current-return checks, factory component allocation and serial-linked first-article measurements still block release. [Editable PCB and rules](engineering-layout.zip) · [Native DRC](evidence/board-drc.json.gz) · [Review checklist](../HUMAN-REVIEW-BEFORE-ORDERING.md)

## Independent replay

The common scripts are under [replay](../replay). Export this candidate's native XML and run the fitted-component contract before simulation. Use the hash-checked main and timing CSVs from the issued power ECO. The transient replay uses ngspice and its XSPICE modules. The schematic and PCB checks use KiCad 9.0.9. The TI switching deck and macromodel assumptions are preserved in the engineering evidence.

```sh
python3 replay/matrix.py candidate.xml power-contract.json local
python3 replay/issued.py candidate.xml power-contract.json issued_inputs issued
python3 replay/issued_refine.py issued refined
python3 replay/sync_loop.py candidate.xml power-contract.json loop
python3 replay/main.py candidate.xml power-contract.json keycycle.cir main
python3 replay/hiccup.py candidate.xml power-contract.json hiccup
```
