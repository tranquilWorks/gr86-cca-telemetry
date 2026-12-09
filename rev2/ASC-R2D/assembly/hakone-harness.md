# Hakone ASC-only H2 adapter · loose-loom inspection

2025 U.S. LHD GR86, passenger dash. Match to a logger marked GR86 REV2 ASC-R2D, ASC-R2C, ASC-R2B, ASC-R2, ASC-H2 or ASC-H3, harness contract 2. SD-B.3 and earlier boards leave MAIN 4 open and can stay powered while parked.
Development schedule, pending verification of source capacity, crimping and return paths. See the [housings, contacts, tooling and fit checks](review/connectors-and-harness.md) for procurement. Identify the mating face using the manufacturer's housing drawing and molded numbers.

| ASC | MAIN | Circuit |
| --- | --- | --- |
| 1 | 1 | Bonded return via ASC 1 |
| 9 | 2 | Bonded return via ASC 9 |
| 3 | 3 | Unswitched battery positive · Proposed 3 A fuse near ASC tap |
| 11 | 4 | High impedance ignition sense |
| 12 | 5 | CAN low twisted with CAN high |
| 4 | 6 | CAN high twisted with CAN low |

MAIN housing Molex 0430251200 mates with 0430451202. Use TE 1376106-1 and 1376109-1 tabs at ASC.
Fit only the six listed ASC terminals. Leave MAIN 7–12 empty. Keep ASC 3 and 11 isolated in the loom.
Remove the ASC module and connect to its vehicle harness. Keep the loom unplugged at both ends for the continuity schedule. Use a low-voltage meter and record lead resistance and readings. The two returns join on the board and must read open to one another on the loose loom.
Confirm conductor and contact ratings, fuse coordination, loaded drop, both return currents and key-off draw on the finished assembly. Label the loom H2 before installation.

The 2025 U.S. Hakone procedure for both transmissions specifies 10–15 V at F13-3 continuously and at F13-11 with ignition on. Pin 3 is protected by the 7.5 A ECU-B fuse and shares J/C16 with the main body ECU. Pin 11 is fed by the separate 10 A AUDIO IG fuse shared with the radio. Grounds 1 and 9 join at J/C14. CAN H/L are 4/12. The wiring resolves the fuse, co-load and ground junction. The factory wire sizes, maximum OEM load and spare hot current still require evidence before drawing the 2 A allocation. Timurrrr reports unavailable wheel-speed frames at this tap. [2025 F13 terminal procedure](https://lemon-manuals.la/Toyota/2025/GR86%20Hakone%20Edition%2C%20Standard%20Trans/Repair%20and%20Diagnosis%20%28Single%20Page%29/Accessories%20%26%20Equipment/Communication%20Devices/Can%20Communication%20System%20-%20Circuit%20Tests%20%281%20Of%203%29%20%26%20Diagnostic%20Codes/Can%20Communication%20System/Active%20Noise%20Control%20ECU%20Communication%20Stop%20Mode%20%5B11%2F2021%20-%20%5D/Procedure/) · [Battery branch](https://lemon-manuals.la/images25/VA902534/) · [Ignition branch](https://lemon-manuals.la/images25/VA902536/) · [Return network](https://lemon-manuals.la/images25/VA902761/) · [Gen2 connector photos](https://github.com/timurrrr/ft86/blob/e6fbabaf4777bea5bf11d6f0ecd6ddafb6937f1f/can_bus/gen2.md#asc-port)

At 10.0 V loaded at the source, 2 A and 9.5 V minimum at MAIN allow 0.250 Ω for the whole loop. Check both returns separately on an isolated fixture and parked draw with the screen connected before using the car. The 3 A harness fuse is an engineering selection. Record wire size, crimp, fuse, current and temperature for each released harness. [First-article sequence](first-article-guide.md)
