# GR86 Rev 2 · B3-E5 · H2

**Do not order. P02 has reopened.** A switching model error invalidated the earlier 5 V pass. The corrected run failed 4,734 of 13,632 required cases. The alternate feedback network failed 2,242. Neither qualifies. The [one-page result](Power-review.pdf) and [analysis](Power.md) explain which voltages, timings and currents still need work. These are simulated outcomes. They give no field failure probability.

## Review status

Of the 32 previously partial findings, D09 now passes the specified clean regression, P05 fails and 30 remain partial. Of the other 23, the R07 layout change is implemented and still needs physical verification. Fourteen require bench evidence and eight need supplier or manufacturing decisions. That leaves **54 of 59 open** across P1 and P2. P02 is a separate earlier release blocker tied to P05.

* Read [all findings](Findings.md) and [open actions](review/open-actions.csv) for each owner, original acceptance criterion and linked first-article test. The article numbers group related work. Apply the full original criterion in addition to the traveler.
* Review the [board changes](review/Changes.pdf), [ground projections](review/Returns.pdf), [corner details](review/Corners.pdf), [locator](review/Locator.pdf) and [engineering notes](Engineering.md). The seven USB parts moved. The fitted BOM and firmware did not change from E4.
* Inspect [verification](evidence/verification.txt), [power verdict](evidence/power.json), [fault injections](evidence/faults.csv), [gate](evidence/hold.json), [replay instructions](Replay.md) and [file hashes](SHA256SUMS). A successful packet test confirms that the hold is enforced.

## Controlled files for review

| Area | Current files |
|---|---|
| Design | [Project](cad/GR86_Rev1.kicad_pro) · [PCB](cad/GR86_Rev1.kicad_pcb) · [Schematic PDF](cam/drawings/schematic.pdf) · [Revision identity](service/control-identity.json) |
| Assembly | [BOM](evidence/BOM.csv) · [Pick and place](evidence/CPL.csv) · [SMT](forms/SMT-with-J1201.csv) · [Manual](forms/manual.csv) · [Front](cam/drawings/assembly-top.pdf) · [Rear](cam/drawings/assembly-bottom.pdf) |
| Fabrication | [Films and drills](cam/factory/) · [Electrical test](cam/electrical-test.d356) · [Manufacturing review](Manufacturing.md) · [Budget scenarios](review/budget.csv) |
| Firmware | [Source](firmware-source/) · [Build identity](review/rebuild.json) · [Station ZIP](H2-station-review.zip) · [Host checks](evidence/host.log) |
| Qualification | [Protocol](First-article.md) · [35 untested article checks](forms/article.csv) · [137 material lines](forms/material.csv) · [320 orientation returns](forms/orientation.csv) · [Approvals](forms/approvals.csv) |

The native Rev1 filename is inherited. Verify the rear GR86 R2D B3-E5 mark and PCB SHA-256 7a09fb8577e33a5e738c0f17c799dac3977ceaf713abf6213174594795d0f76e. The folders prior, control, start, history and reference contain earlier comparison inputs. Only cad, cam, evidence, forms and service describe this candidate’s physical build and inspection files. No fabrication authorization, parts allocation or qualification is recorded.
