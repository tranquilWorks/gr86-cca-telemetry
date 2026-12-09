# GR86 ASC-R2C engineering issue

**Production hold.** This revision integrates a separately regulated Honeywell supply, an independent display cutoff and five additional indicators. Build target ESP32-S3-WROOM-1-N8R2, PCB profile 5, H2 harness. The logger retains the LM63625-Q1 3.3 V stage, four analog ports, separate expansion CAN, GNSS and antenna, IMU, onboard SD, USB, RS485 and RaceChrono BLE. JLC fits the module. U401 PA1616D is the sole owner-installed part.

| Review | Files |
| --- | --- |
| Editable design | [KiCad project](cad/GR86_Rev1.kicad_pro) · [Schematic](cad/GR86_Rev1.kicad_sch) · [Board](cad/GR86_Rev1.kicad_pcb) |
| Engineering drawings | [Schematic PDF](drawings/schematic.pdf) · [Assembly and polarity](drawings/assembly-orientation.pdf) · [Copper](drawings/copper.pdf) · [Mask and paste](drawings/mask-and-paste.pdf) · [1:1 fit](drawings/enclosure-fit.pdf) · [Mated harness fit](drawings/mated-fit.pdf) · [STEP](drawings/board-and-power-envelopes.step) |
| Fabrication review | [Factory films and drills](manufacturing/ENGINEERING-REVIEW-Factory-films.zip) · [BOM](manufacturing/BOM.csv) · [CPL](manufacturing/CPL.csv) · [IPC-D-356](manufacturing/electrical-test.d356) · [Component datums](assembly/placement-datums.csv) |
| Firmware | [Rebuildable sources, vendored NimBLE and tests](firmware/firmware-source.tar.gz) · [Compressed merged image](firmware/ASC-R2C-merged.bin.zst) · [Build identity](firmware/build-identity.json) |
| Interfaces and test | [H2 ASC adapter](assembly/hakone-harness.md) · [Continuity table](assembly/hakone-continuity.csv) · [Flex and client compatibility](assembly/flex-and-clients.md) · [First-article guide](assembly/first-article-guide.md) · [Serial worksheet](verification/first-article.csv) |
| Electrical and supply evidence | [Power model results](verification/power.json) · [Two KiCad versions](verification/version-comparison.json) · [Public allocation screen](production/stock-25x2-quote.csv) · [25-unit cost breakdown](production/cost-25x2.csv) · [Factory instructions](production/assembly-order.md) |

The R2B source at eb95e5a and its H3/profile 4 image remain separately identifiable. The R2C file headers record profile 5. Use the matching board and firmware. Normalize physical pressure calibration per serial. Preserve local recordings when supplying firmware updates.

The original first-article gate remains active. The upstream 5 V core misses its modeled active-step window in six of eight corners. The regulator serving the sensor has its own 5.03 V target. DC screening covers its divider, comparator tolerance and modeled cable loss. Dynamic converter behavior, sub-100 mA eFuse resistance, actual supply at the transducer and pressure accuracy require measurement. Screen cutoff models require measured switch stress, pulse energy, fuse coordination and recovery. The car source and actual Hachi kit interface still need confirmation.

For the firmware, extract the source archive into an empty directory, run `bash firmware/rev1/check.sh` and `bash firmware/rev1/build.sh` with the pinned Arduino CLI and ESP32 core. The source README documents board options. The linked sketch and merged/ELF digests are in the build identity. For the power screen, run `python3 tools/power_screen.py /new/scratch/path /path/to/result.json` with KiCad 9.0.9 and ngspice available through KICAD_CLI and NGSPICE.
