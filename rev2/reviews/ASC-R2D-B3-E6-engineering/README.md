# GR86 Rev 2 · B3-E6 · H2

**Do not order.** This is a candidate for independent review. The 5 V redesign cleared the previous 4,734 failures. [All 13,632 required switching cases pass](Power-review.pdf). The widest guarded phase envelope reaches 5.095393 V, leaving 4.607 mV to the upper limit. Peak current limiting occurred in 4,152 cases. Nine high-temperature sensitivities exceed the regulator junction ceiling at 105 °C ambient. [Read the operating limits](Power.md) before considering a prototype. No physical article, procurement or production approval is recorded.

The flex-fuel input now passes the 36 previously missed 3.3 V cases. The actual Hachi signal and the GJP data stream both require evidence from the intended installation. They are separate interfaces.

## What remains

The [59-row audit](Findings.md) has **8 fixed, 29 partial, 14 awaiting bench evidence and 8 awaiting suppliers**. Each of the [51 open actions](review/open-actions.csv) retains its acceptance test and owner. P05, R03 and R05 closed in the issued simulation and nominal artwork scopes. Physical performance is still subject to the first-article and supplier checks. The [original audit](history/audit.csv) also has eight earlier P0 items. Keep their evidence distinct.

| Earlier item | E6 status |
|---|---|
| A01 and A02 | [Drill gaps](evidence/webs.csv), [paste registration](evidence/paste-links.csv), both rendered assembly faces and label bounds pass digitally. |
| A03 and A04 | [138 exact material returns](forms/material.csv) and [321 placement approvals](forms/orientation.csv) outstanding. |
| D01 | [35 first-article results](forms/article.csv) and [six approvals](forms/approvals.csv) outstanding. |
| P01 | 537 fitted input and recovery simulations pass. Confirm physical reset and preserved logs. |
| P02 | Model and capture analyzer agree on all eight replacement replay cases. Two saved negative waveforms still fail. Physical waveform and thermal qualification remain open. |
| P03 | Distributed [station](H2-station-review.zip) passed 54 host tests and rejected nine mutations. Validate interrupted service on a real device. |

## Review files

* [CAD](cad/GR86_Rev1.kicad_pro), [PCB](cad/GR86_Rev1.kicad_pcb), [schematic PDF](cam/drawings/schematic.pdf), [layout changes](review/Changes.pdf) and [component changes](evidence/assembly-changes.csv)
* [Engineering notes](Engineering.md), [service drawings](qualification/Service.pdf), [assembly front](cam/drawings/assembly-top.pdf) and [assembly back](cam/drawings/assembly-bottom.pdf)
* [Manufacturing instructions](Manufacturing.md), [films and drills](cam/factory/), [BOM](evidence/BOM.csv), [pick and place](evidence/CPL.csv) and [first article](First-article.md)
* [Identity](service/control-identity.json), [firmware evidence](review/rebuild.json), [verification](evidence/verification.txt), [gate output](evidence/hold.json), [replay](Replay.md) and [checksums](SHA256SUMS)

The native project retains its internal Rev1 filenames. Use the rear GR86 R2D B3-E6 mark and PCB SHA-256 `a5a07af8eed671a70717b2f4721c3a69691d8131fd1b8423bd3559b525651daf`. E5 and earlier records are archival. Leave the forms untouched in the reference copy. Use a separate copy for signed returns. The packet checker verifies engineering evidence. It has no order authority.
