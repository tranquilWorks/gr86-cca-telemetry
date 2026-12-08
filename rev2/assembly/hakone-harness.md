# Hakone ASC-only H2 adapter · loose-loom inspection

2025 U.S. LHD GR86, passenger dash. Match to a logger marked GR86 REV2 ASC-R2B, ASC-R2, ASC-H2 or ASC-H3, harness contract 2. SD-B.3 and earlier boards leave MAIN 4 open and can stay powered while parked.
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
