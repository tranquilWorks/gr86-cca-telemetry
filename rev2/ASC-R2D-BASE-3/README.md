# GR86 H2 telemetry • ASC-R2D BASE-3 • Electrical drawings E1

[Open the schematic set](drawings/GR86_BASE3_Schematics.pdf) · [Editable project](cad/GR86_Rev1.kicad_pro) · [Portable 3D preview](preview/README.md) · [Original control and decision record](../reviews/ASC-R2D-U121-E4-native/base-logger/base-3-follow-up/README.md)

This issue documents the **instrumented H2 control with PCB profile 6**. The 25-board order remains on hold. A sustained low input voltage can cause repeated resets. The original test case, open sourcing items and sign-off criteria remain in the [control record](../reviews/ASC-R2D-U121-E4-native/base-logger/base-3-follow-up/HUMAN-REVIEW.md). No circuit values, population decisions, copper, firmware or manufacturing files changed in E1.

## How to review the circuit

Open the PDF in a viewer that supports internal links. The drawing size is A2 landscape. The first sheet is the electrical hierarchy. Select a block to open its schematic. Select a blue bracketed number beside a signal to jump to that signal on the destination sheet. Use the footer to return to the system or test directory. A test point reference opens its directory row and each row links back to its circuit. The outline contains the individual references under each sheet.

| Trace | Where to start | What to inspect |
| --- | --- | --- |
| Input and startup | 02 → 03 → 04 → 05 → 06 | F1 pin 3 through F101, D101, Q101 and R109, converter enable, 3.3 V sequencing, reservoir and reset release. Compare TP101, TP102, TP121, TP203 and TP201. |
| Vehicle CAN | 02 → 08 → 06 | F1 pins 6 and 5 through protection to U301. R301 leaves TX open. R306 is omitted and SJ301 stays open. Check reception at TP304. |
| Analog channels | 19 → 10 → 02 → 14 → 06 | U1401 feeds U501. Trace the shared port supply and J701 pin 3 through U502 to the ADC. Compare TP503 with TP506. Keep TP509 separate from probe ground. |
| Programming | 07 ↔ 06 | J201 contact assignments, target reference, UART direction, EN release and boot strap timing. |
| GNSS and storage | 09 ↔ 06 ↔ 13 | Antenna bias, UART buffering, PPS, card power, detection and the single-bit SD bus. |
| Additional interfaces | 02, 06, 15, 17, 18 | Expansion CAN, USB, flex frequency input, motion interrupt and the shared I²C bus. |
| Indication and options | 11, 20, 16, 21 | LED ownership, expander inputs and omitted display circuitry. F1101 pad 1 remains on the raw input. |
| Probe locations | 12 | All 40 contacts by net, face, KiCad coordinates, same-net device pin and function. |

A junction dot joins branches. A crossing without a dot keeps nets separate. Shared supply and ground symbols recur at the circuits they feed. Off-sheet signals use wired hierarchy pins or named ports with destinations. The optional display interfaces use named links to keep the primary paths legible. Connector pin numbers identify electrical contacts. Consult the mating drawings for physical orientation.

A red cross marks an unpopulated component. BASE-3 has 315 factory placements and one hand-installed PA1616D at U401. There are 47 DNP references. Test pads, fixture contacts, the open jumper and mounting holes account for other exposed sites. The [viewer copy](preview/README.md) includes illustrative STEP bodies for all 316 fitted components. Use supplier dimensions and measured parts for machining decisions.

## Edit and reproduce

Open the project in KiCad 10 and enter [the root schematic](cad/GR86_Rev1.kicad_sch). The historical GR86_Rev1 stem preserves project linkage. Edit the native sheets directly. Project-local H2 symbols carry the functional graphics and original pin definitions. A private Drawing field shortens long captions without altering the original Value or procurement fields. When changing a component, review its caption and assembly notes too. Sheet numbers, blue reference text and test directory entries are authored annotations. Recheck them after connectivity edits.

The baseline is the [matched control ZIP](../reviews/ASC-R2D-U121-E4-native/base-logger/base-3-follow-up/control-KiCad.zip) at commit `c6b4b311a9fa23bad397c8df1672f0c05b4e2207`. The PCB SHA-256 is `0d8e5f676846cfb9301099ec459a6f382ae98212f143487818d11fd61c585e8d`. Use this control for comparisons. Older loose CAD directories correspond to other revisions.

Run from the repository root with KiCad CLI on PATH and Python 3. The PDF export additionally uses PyMuPDF. Versions tested were KiCad 10.0.8 and PyMuPDF 1.26.6.

```sh
python3 -B rev2/ASC-R2D-BASE-3/checks/verify.py
python3 rev2/ASC-R2D-BASE-3/checks/export.py
```

For a sparse checkout, supply `--control /path/to/control-KiCad.zip` to the verification command. The check compares the original and redrawn designs with the same KiCad version. The wire check follows the endpoints of split wire segments on these unrotated, single-unit symbols. An intentional circuit change or a new symbol transform requires separate review. The export command rebuilds the linked PDF from the native schematics and verifies reference placement and the signal links.

## E1 verification

| Check | Result |
| --- | --- |
| Native source comparison | 21 sheets, 405 components, 4,033 fields, 276 nets and 1,127 component pins matched. Footprints, values, UUIDs, pin functions, electrical types and population flags matched. |
| Visible wiring | 51 overview nets join sheet pins. All 200 non-supply groups with multiple pins on the same sheet connect by wire, covering 626 pins. This check ignores label equivalence. |
| KiCad ERC, DRC and board parity | Zero findings and zero unconnected PCB items under the inherited project settings. The verifier lists checks inactive in the project or KiCad defaults. |
| PDF | 21 schematic pages with 164 direct signal links and 40 bidirectional test point links, in addition to the native sheet navigation and footer links. |

These checks establish drawing consistency with the control. Independent engineering review, hardware measurements and manufacturing authorization remain separate.
