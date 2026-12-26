# Two 1 kΩ substitutions for engineering review

**HOLD for both 25-board lots.** Keep the issued RNCF0603TKW1K00 at both sites. A future cost trial could use R163's PTFR0603Q1K00N9 at R203 and R154's CRCW06031K00FKEA at R1407. These two functions tolerate more initial error and temperature drift than the fitted precision parts consume. Neither swap has a qualified drawing, assembly, lifetime or physical approval here. R1403 remains the third issued 1 kΩ W position. The four oil divider bottoms now use a separate 499 Ω W part, excluded from this price trial. No part, artwork, approval, test limit or purchase instruction is modified.

## Purchasing sensitivity

The table covers only the four affected order codes together. It prices each part at its new total demand from the [dated public tiers](../../factory/public-20261226-HOLD.csv) and checks the unchanged quantities against the [factory intake](../../factory/intake-20261226-HOLD.csv). The [16 combinations](lots-HOLD.csv) retain ineligible cases as controls. Every choice reuses an existing code. Ignore price changes on unrelated lines, setup costs, minimum purchase units absent from the snapshot, taxes and freight until a real quotation exists.

| R203 | R1407 | Net USD per 25 | Reduction per 25 | Reduction if 50 pooled |
|---|---|---:|---:|---:|
| RNCF | RNCF | 227.4350 | 0 | 0 |
| RNCF | CRCW | 158.2125 | 69.2225 | 123.9050 |
| PTFR | PTFR | 116.7800 | 110.6550 | 198.9250 |
| **PTFR** | **CRCW** | **105.8050** | **121.6300** | **217.6900** |
| TNPW | CRCW | 97.4150 | 130.0200 | 230.7150 |

The primary pair leaves 25 RNCF, 50 PTFR, 100 TNPW and 450 CRCW placements per lot. Two separate lots would save USD 243.26 on net usage. The separate trial including displayed minimum and loss hints saves USD 121.7250 per lot or USD 217.8800 if pooled. It includes 3,112 CRCW and 165 TNPW for one setup. The RNCF public presale field remains zero with 25 parts still needed. Public fields establish neither factory inventory nor a feasible allocation. Confirm setup loss, MOQ, pack, reel, identity, trace, availability and JLCPCB intake for both builds. No owner assembly beyond PA1616D.

## R203 connects U202.6 to ESP_EN and its programming contacts

The [installed ±0.5% bound](../../tools/forms.py) is unchanged. A 125 K excursion compounded with initial accuracy leaves the following room within 5,000 ppm for all other effects, including bias, aging, humidity, contact and uncertainty.

| Part already used | Initial | ppm/K | Remaining ppm | R203 assessment |
|---|---:|---:|---:|---|
| RNCF0603TKW1K00, C2601959 | 0.01% | 2 | 4,649.975 | Issued reference |
| PTFR0603Q1K00N9, C23067434 | 0.02% | 10 | 3,549.750 | First choice for a trial, contingent on exact terminals |
| TNPW06031K00BEEA, C844891 | 0.1% | 25 | 871.875 | Require a much tighter demonstrated installed distribution than the normal ±1.25% screen |
| CRCW06031K00FKEA, C844920 | 1% | 100 | −17,625 | The initial tolerance alone is too wide |

The [electrical replay](reset-HOLD.csv) crosses both R203 signs independently with both signs of R201 at 12 kΩ ±1.25%. Each width covers 1,536 qualified assertion cases including 576 powered release cases in the [issued two-node model](../../buck/input_relay.py). It retains ±30 mV offsets, current splits through 18.75 µA, 40 pF RAW and 50 pF ESP_EN limits. At ±0.5% the worst low margins are +6.769 mV against 0.25 × local VDD and +51.673 mV against 0.60 V, both required from 1.70 V. RAW falls through 0.4 V by 0.671 µs. EN reaches both limits by 0.716 µs. From 3.00 through 3.46 V, the high margin is +457.54 mV and release to 0.75 × VDD takes at most 1.96685 µs from the modeled start. That leaves only **33.15 ns** against a 2 µs limit. Both resistances are high at that corner (12,150 Ω and 1,005 Ω) with 18.75 µA at ESP_EN and 3.00 V logic. Increasing both loads by just 1 pF to 51 and 41 pF pushes the same calculation to 2.01063 µs. Keep both load ceilings inclusive of fixture and probes. Scope both ends with the actual adapter and combined uncertainty. Capture U406 and U802 separately.

Maximum plateau sink is 272.124 µA. The [separate RAW current bound](../../interlock/reset_gate.py) reaches 289.251 µA with at least 195.14 µA spare against the supply-dependent sink rating. The hypothetical 3.63 V opposing fixture screen gives 3.649 mA and 13.244 mW. Keep GPIO0 and EN open-drain, isolate the target on power loss, keep UART TX high impedance until the supply and reset are valid and leave C203 unpopulated. Mandatory controls include 10 kΩ and broad drift, excess fixture capacitance, 1.5 V low-level loss, 1 V sink failure and the failed 0.425 V fixed ceiling across all voltages. Wider R203 results remain outside I02 even where the electrical model clears.

## R1407 drives the Q1401 gate from U1403.4

The issued [handoff model](../../buck/input_shunt.py) already budgets ±3.3% here. At the CRCW 1% and 100 ppm/K assumptions, 10,375 ppm remain for all other installed effects at 125 K. Verify the exact grade against its drawing and production environment. The [new replay](drive-HOLD.csv) separates the resistor sign from the C1411 sign, tests 65,536 cases per sign at each of three widths, then refines all selected and archived extremal witnesses at 2 ns and 1 ns. Across 393,216 primary cases the ±3.3% rows give the following results.

* Q1401 reaches 2 V by 1.257 µs in the 1 ns replay. When the enable can first cross 0.77 V, the guarded gate level remains at least 2.94598 V for the modeled interval. The `q1_deficit_V` field is 2 V minus the minimum observed gate level. The `gg` bound is the 12 µs integration horizon. Actual acceptance uses the measured nonoverlap.
* Q1402 clears 0.15 V at least 0.52 µs before sensor enable. On withdrawal the enable falls below 0.67 V at least 0.78 µs before Q1402 reaches 0.22 V. These margins debit two timesteps. The 1 ns capture gives 7.906 µs to sensor enable and 2.169 µs to disable. Check rebound, reset propagation and the full timing chain independently.
* Peak modeled U1403 source and sink are 2.673 and 2.772 mA against 4 mA, using 220 Ω effective drive. The sink exceeds 2.7 mA. Confirm output levels and dynamic current, package limits, Q1401 transconductance, Miller charge and gate-to-source voltages at both temperature extremes. Weak-drive and unbuffered failures remain required controls.
* The separate [warm discharge check](bias-HOLD.csv) holds Q1401 leakage to 30 µA and other gate leakage to 10 µA. With 4.65 V available and R1408 at +3.5%, Q1402 reaches 2.7042 V and crosses 2.50 V by 282.261 µs. A full 12 ms delay leaves 11.7177 ms after this RC term alone. Four 40 µA controls miss. Verify actual hot leakage at the low gate level, ≥11 ms continuously above 2.50 V, ≤0.35 V residual immediately before release, cold behavior, feedback excursion and the R1409 discharge pulse. The [station requirements](../../operator/sensor.py) stay binding.

## Mechanical and release work

The [land check](land-HOLD.csv) uses each issued [copper, mask and print intersection](../../checks/contact-HOLD.csv) and the supplier or provisional terminal envelopes in [contact.py](../../design/contact.py). It requires 75 µm axial by 100 µm transverse overlap at ±2° yaw and 100 µm aggregate displacement per axis, with an additional 1 µm debit for export rounding. PTFR projects to 190.707 µm allowable displacement on the present 0.85 mm gap with a 0.10 mm wrap assumption. The dedicated R163 land has a different gap and fails the 125 and 175 µm challenges. Require the actual terminal drawing, wrap, height and recommended lands before selecting it. The standard sites carry a 1.80 × 1.00 × 0.65 mm review envelope. Confirm clearance, stencil transfer, AOI, machine placement and tape handling. Retain any tighter factory restrictions.

An approved trial would require separate native schematic, component, model and placement identities, fresh ERC, DRC, film, access, contact and insertion checks, exact BOM, RFQ and custody regeneration, a new station binding, and physical hot, cold, programming, power-loss, restart and warm discharge qualification. The candidate remains unchanged and both lots stay on HOLD.

## Replay

From E920, use Python 3.11 with the same NumPy 2.2.4 environment as the buck studies.

```sh
python3 -B experiments/cost/study.py --quick
python3 -B experiments/cost/study.py
```

Both commands are read-only. Both call the issued operator product check with the original 498 records and six individual MPN and code substitutions in memory. All six must be rejected. The short form checks the issued inputs, five tables, reset and material calculations, warm gate challenge, all issued off-design handoff controls and the recorded 1 ns winners. The full form reruns the corner search and refinement. No live catalogue access is required.

## Calibration after reboot

A part saving cannot replace [per-unit I05 calibration](../../operator/SEQUENCE.md#installed-calibration). Use ≤50 µV total absolute uncertainty per channel as an advisory planning target for the complete setup. Record the actual bounds for every unit and enter the larger bound across both channels and both boots. The 400 µV controls below retain the original measurement errors to test reversals after restart. Run the separate offline test from E920 with `python3 -B experiments/cost/reboot.py`. It compares the [eight synthetic profiles](reboot-HOLD.csv) with a fresh run of the [staged station](../../tools/bench.py) and traveler in temporary storage. Use `--csv` to inspect fresh results on standard output. The test creates no physical receipt.

Both meter channels share a +400 or −400 µV offset before reboot. After reboot the offset either persists or reverses. The switched trial applies it only with a shunt selected. The other trial includes open-contact measurements. All eight profiles clear the initial 0.00130 guard, issue both CAL VERIFY writes, reboot, retain an identical CAL SHOW response including CRC and report `ready=yes`.

* Four stable controls pass the electrical replay and reach a synthetic I05 partial archive. A01 and physical release remain blocked.
* Two reversals on switched readings fail the rebooted sweep. Two reversals that include open contacts fail during the open-signal check. The latter stop before the retest finishes, leaving the retest columns blank. Every case must leave the simulated power and stimulus off with both contacts open.
* For each of those four failures, retry the original abort, a false success verdict and a false success verdict with the original bounds copied over the retest and a matching map hash. All 12 station audits and all 12 attempts to take I05 credit must fail. An unaltered abort can fail the station-completion check despite confirmed safe shutdown. A missing observation is independently fatal during replay.

Keep a failed unit and its stored map quarantined. Retain the failed record and require authorized disposition and a complete new acquisition. The deterministic control uses software-generated samples and checks the issued design only. It provides no fixture uncertainty certificate or approval for the alternatives above.
