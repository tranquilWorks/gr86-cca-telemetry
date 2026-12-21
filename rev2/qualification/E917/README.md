# GR86 Rev 2 • E9.17 editable power redesign

**Both lots of 25 are on HOLD.** The replacement converter sustains a forced 14 V service write in simulation. The reservoir fails the inherited readiness test and the board has 96 open connections. No write, hardware operation, sourcing action or fabrication is authorized.

| Review | Evidence |
|---|---|
| Circuit and placement | [Open KiCad 9.0.9](cad/GR86_Rev1.kicad_pro) · [Schematic PDF](checks/E917-HOLD.pdf) · [Placement views](checks/placement-HOLD.svg) · [Board assessment](design/README.md) |
| Electrical changes | [Parts](parts.json) · [Netlist](checks/native.xml) · [Component and land delta](checks/component-delta.csv) · [Changed pins](checks/pin-delta.csv) · [Unrouted nets](checks/unrouted-HOLD.csv) |
| 5 V conversion | [Decision](buck/README.md) · [Tests and assumptions](buck/METHODS.md) · [Future protected coupon](buck/COUPON.md) |
| Switched reservoir and GNSS | [Circuit and limits](auxiliary/README.md) · [Failed bank tracking](auxiliary/mismatch-HOLD.csv) · [Retention](auxiliary/backup-HOLD.csv) |
| Fabrication and supply | [Two-build review](factory/README.md) · [Planning ledger](factory/lots-HOLD.csv) · [Connector interference](checks/header-growth-HOLD.csv) |
| Recovery and blank programming | [Inspection results](inspection/README.md) · [Synthetic archive replay](inspection/replay-HOLD.txt) · [Operator sequence](operator/SEQUENCE.md) · [Physical dispositions](bench/first-article/record.csv) |
| Verification | [Reproduction](VERIFICATION.md) · [Checksums](SHA256SUMS) · [Findings and remaining gates](../../reviews/B3-E9/e6a6e9c/RESULTS.md) |

**First decision.** Resolve the conflict between the less-than-2 mV C206 tracking requirement and a current-limited storage branch before routing. Then close fail-safe RUN loss and re-evaluate the full U151 step and the U121 input-collapse boundary. Preserve the prior speed, current, voltage and readiness gates. Keep the E9.13 control drawings, E9.14 archive and both E9.16 evidence sets separate. The E9.17 inspector deliberately exercises the known E9.13 fixture identity, while the new native population is independently checked by the ledger. An actual station rebind remains pending.
