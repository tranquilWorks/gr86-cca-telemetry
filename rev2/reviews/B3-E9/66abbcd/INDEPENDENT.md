# GR86 Rev 2 · E9.13 independent review

**19 December 2026 · [66abbcd](https://github.com/tranquilWorks/gr86-cca-telemetry/commit/66abbcd00f33f77388e4cd3d2705429298e5a52f) · Human review can begin. Hold fabrication and purchasing.**

Review the candidate on `design/asc-r2d-e913-finalize`. At review time `main` still pointed to `918be7e`. The engineering question I would settle before ordering is whether U121 can support the approved load with adequate peak-current margin. A nominal write did not collapse the modeled rail. The result depends on the current budget and the regulator’s on-time.

[Candidate decisions](https://github.com/tranquilWorks/gr86-cca-telemetry/blob/66abbcd00f33f77388e4cd3d2705429298e5a52f/rev2/reviews/B3-E9/918be7e/RESULTS.md) · [Power report](https://github.com/tranquilWorks/gr86-cca-telemetry/blob/66abbcd00f33f77388e4cd3d2705429298e5a52f/rev2/qualification/E913/checks/power/README.md) · [Numerical resolution](https://github.com/tranquilWorks/gr86-cca-telemetry/blob/66abbcd00f33f77388e4cd3d2705429298e5a52f/rev2/qualification/E913/checks/power/edge-resolution.csv) · [Supply plans](https://github.com/tranquilWorks/gr86-cca-telemetry/blob/66abbcd00f33f77388e4cd3d2705429298e5a52f/rev2/qualification/E913/sourcing/readback-HOLD.csv)

## What I would keep

| Area | Independent review | Remaining evidence |
|---|---|---|
| Electrical connectivity | KiCad 10.0.8 returned zero active DRC violations, opens or parity errors. ERC retained the documented U153 pin 7 exclusion. All 1,147 pin assignments and 414 value and footprint pairs match E9.12. | The scoped review verified 553 product files. Full integrated qualification and the container execution remain separate. |
| D501 and J701 | The moved TVS clears the through-hole pads by 0.155 mm at its courtyard. Its new return via connects both ground planes. | Check rear solder access, joint quality and downstream clamp voltage on first articles. The two clamp branches now run about 4 mm. |
| C532 | The OIL_5V clearance increased from 0.2098 to 0.2998 mm. | No additional reroute indicated by this review. |
| BOM and placement | Five catalog corrections cover R128, R151, R153, L121 and R511/R521. The fitted MPNs stayed unchanged. Both assembly variants and all six plans reconcile. | Live JLCPCB acceptance, allocations, placement losses, stock and delivered prices remain open. |

## What the regulator replay actually showed

The [issued service budget](https://github.com/tranquilWorks/gr86-cca-telemetry/blob/66abbcd00f33f77388e4cd3d2705429298e5a52f/rev2/qualification/E912/tools/distribution.py) calculates the two downstream converter currents at their separate minimum input voltages of 4.55 and 4.65 V. That makes 821.142 mA a useful fixed external demand for a conservative test. The 14 V replay actually returned 4.8132 V for the minimum 25 µs digital-input mean and 4.9317 V for the excitation-input minimum. Recalculating at the simulated voltages with a 30 mV return allowance gives a lower current.

I reran the candidate solver in scratch. The original 14 V, 1.25 ns case reproduced 138 early high-side turnoffs in a window with 566 complete periods. A fixed-point estimate of the two converter inputs gave about 784 mA. I held that estimate constant across the comparison below. This is a sensitivity test. It does not simulate the downstream control loops or measure actual card power.

| Nominal L121 | Internal input | Timing multiplier | External demand | Cutoffs | Complete periods | Four rail points, V | FB ripple, mV |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 6 µH | 14 V | 1.00 | 783.857 mA | 0 | 564 | 4.9418–4.9776 | 48.71 |
| 6 µH | 14 V | 1.05 | 783.857 mA | 342 | 533 | 4.9414–4.9789 | 51.87 |
| 6 µH | 14 V | 1.15 | 783.857 mA | 534 | 533 | 4.9416–4.9812 | 51.88 |
| 6 µH | 15 V | 1.00 | 783.857 mA | 0 | 563 | 4.9420–4.9787 | 50.88 |
| 6 µH | 15 V | 1.05 | 783.857 mA | 539 | 538 | 4.9419–4.9801 | 53.43 |
| 15 µH | 14 V | 1.15 | 783.857 mA | 0 | 486 | 4.9458–4.9874 | 54.20 |
| 15 µH | 14 V | 1.15 | 821.142 mA | 0 | 487 | 4.9450–4.9883 | 54.01 |
| 15 µH | 15 V | 1.15 | 783.857 mA | 0 | 486 | 4.9466–4.9887 | 56.57 |
| 15 µH | 15 V | 1.15 | 821.142 mA | 0 | 487 | 4.9458–4.9897 | 56.39 |

All comparison rows use 0.625 ns steps and the minimum current thresholds. The timing multiplier applies to the modeled command. Above 1.00 the inherited setup also applies the +0.92% resistor corner. The 1.05 and 1.15 cases are sensitivity assumptions. The input is the modeled source at the regulator stage, downstream of vehicle protection. No claim is made that 15 V is the maximum reachable there.

The counter covers 7–8 ms. A partial cycle can contribute a cutoff without adding a complete period. The count is step-sensitive. For example, the 6 µH, 14 V, 1.05 case gave 248 cutoffs at 1.25 ns and 342 at 0.625 ns. **Do not turn these counts into an SD failure rate.** Zero early turnoffs also cannot establish that peak current stayed below the comparator threshold.

## Reproduce the comparison

1. Pin `66abbcd00f33f77388e4cd3d2705429298e5a52f`. Work outside the candidate tree and use the corrected local-current accounting in [edge_resolution.py](https://github.com/tranquilWorks/gr86-cca-telemetry/blob/66abbcd00f33f77388e4cd3d2705429298e5a52f/rev2/qualification/E913/tools/edge_resolution.py). Select the last `write-room-min` stimulus from [diagnosis.json](https://github.com/tranquilWorks/gr86-cca-telemetry/blob/66abbcd00f33f77388e4cd3d2705429298e5a52f/rev2/qualification/E913/checks/power/diagnosis.json). Keep the room switch resistances, 1.25 A peak, 0.95 A valley, 100 ns delay, precharged bank and existing PWM waveform. Confirm the 1.25 ns control before changing inputs.
2. For the recalculated rows use the following fixed inputs, derived by iterating the 14 V nominal case. Preserve the local shunt model and leakage. For the original 821.142 mA rows retain the issued stimulus and split.

```python
digital_A = 0.655 * 3.46 / (0.80 * (4.8208 - 0.030))
excitation_A = 0.085 * 5.10 / (0.80 * (4.9320 - 0.030))
external_A = 0.027 + 0.055 + digital_A + excitation_A
args[9] = external_A
args[7] = 1 - excitation_A / (external_A - 0.150)
```

3. Vary the scratch seed’s `source_V` and `ton_scale` as listed. Keep `L_fraction=0.8`. For the hypothetical rows only, change the in-memory nominal inductance from 6 to 15 µH. The effective values are 4.8 and 12 µH. Keep the original DCR and other part properties fixed to isolate inductance. This deliberately omits any new part’s bias, loss and thermal characteristics. Geometry came from the native KiCad board using GEOS for the routing calculations. The control agreed with the published electrical outputs, with a floating-point difference below 10⁻¹⁵ in the current-balance residual.

## Next engineering decision

**Run one focused U121/L121 comparison.** Aim for 45 minutes with a 60-minute stop. Save unresolved cases and the evidence needed to finish them. Avoid another broad rerun while screening parts.

- Preserve the current 6 µH design as the control. Compare at least one real, sourceable 15 µH candidate. Consider 18 µH only with explicit model-range review. Check actual package and lands, DC resistance, inductance under current and temperature, saturation, RMS current, loss, inventory and JLCPCB assembly.
- Keep both the forced-current challenge and a voltage-dependent downstream model. Bound the actual regulator input after the protection path. Separate threshold crossing, pulse truncation, blocked demand, voltage excursion and recovery. Check startup, light load, step and release, the permitted write and the existing 930 mA ceiling. Preserve the prohibition on simultaneous renewed charging and writes.
- Carry forward all existing acceptance checks including 4.9005–5.0995 V at the four monitored points, at least 13 mV feedback ripple, switching limits and thermal margin. The [TI LM5164 data sheet](https://www.ti.com/lit/ds/symlink/lm5164.pdf) gives 1.25 A as the minimum peak threshold. E9.13’s ideal 12 µH effective estimate at 930 mA and long on-time leaves only about 2 mA. Require credible margin or retain the hold and specify the bench decision. The trial above does not approve a replacement.
- After separate first-article authorization, capture regulator input, switch node, winding current, feedback, rail extrema, temperature and recovery on the same operating cases. Include GNSS retention and autonomous restart with an explicit recording gap after crank. Crank ride-through remains outside scope.

## Order readiness for two lots of 25

Preferred production has 366 factory placements per board and owner-installed U401. R155 and C407 lack verified catalog IDs. Moving C407 to owner assembly leaves R155 unresolved. The dated snapshot shows 13 MPNs below one lot’s requirement, including the retained TDK capacitors. The recorded 56 pieces of R151 leave six against 50 boards before assembly losses. These are historical observations. No live allocation was verified here.

Before release, obtain priced allocations through JLCPCB for both lots or a pooled purchase, resolve D101 and J1201 assembly acceptance, and confirm the six-layer 2 oz outer / 1 oz inner build, 81–99 Ω USB tolerance, coupon, holes, capped vias and stencil. The [supplier and assembly checklist](https://github.com/tranquilWorks/gr86-cca-telemetry/blob/66abbcd00f33f77388e4cd3d2705429298e5a52f/rev2/reviews/B3-E9/918be7e/RESULTS.md#L87-L91) remains open. No design files, supplier records or orders were changed.

## Follow-up for E9.14 · 19 December

The [assignment](PERSISTENT.md) governs the next run. The [screen CSV](native-screen-HOLD.csv) contains the original control, the nine comparisons above and two additional winding estimates. [replay_write.py](replay_write.py) runs entirely against E9.13. It cannot qualify a new design.

### Provenance and limits

The parent board SHA-256 matched the issued PCB. I extracted six-layer data in KiCad 10.0.8 and used its native tracks, vias and pads for both solver inputs with GEOS geometry operations. Both files hashed to `51228916c39bb4cd62205beff2adc0d8f70da6877764d33b287497f313618932`. The issued native and CAM files have **different** hashes recorded in [u121.json](../../../qualification/E913/checks/power/u121.json). The native exercise used the same corrected solver source hash and recovered the published control. That establishes a useful comparison, while exact CAM reproduction is still pending. The default replay rejects the independent geometry. The optional native mode accepts only this exact alternative pair and labels it in the report.

The last two rows use the 821.142 mA forced external load, 15 V internal input, long command, 0.625 ns steps and room switch resistances with minimum comparator thresholds. Unlike the L-only rows, the estimates use each winding's nominal L times 0.8, 20 °C nominal DCR times 1.10 and then 1.02 to estimate the 25 °C upper value, followed by the issued row's loss factor. The auxiliary screen uses each part's rated current and typical 30% saturation current. The original 6 µH solver guards remain active. No bias, temperature, dynamic core loss or tolerance distribution was fitted. Neither estimate is inside the existing qualified parameter range.

| Screening input | Nominal | DCR at 20 °C | Current at 50 K rise | Typical 10% / 30% droop | Cuts | Rail span |
|---|---:|---:|---:|---:|---:|---:|
| [Würth 7443551151](https://www.we-online.com/components/products/datasheet/7443551151.pdf) | 15.4 µH ±20% | 14.8 mΩ ±10% | 9 A | 3.5 / 8 A | 0 | 4.9452–4.9903 V |
| [Würth 7443551181](https://www.we-online.com/components/products/datasheet/7443551181.pdf) | 18 µH ±20% | 22 mΩ ±10% | 7.5 A | 3.5 / 7.5 A | 0 | 4.9425–4.9928 V |

Compare the page 1 drawing and performance curves against [fitted 7443551600](https://www.we-online.com/components/products/datasheet/7443551600.pdf) and actual lands before selection. The 15.4 µH winding has 12.32 µH at the low tolerance limit before DC bias and temperature. That leaves little margin above the 11.93 µH ideal bound for 930 mA. The 18 µH option has more inductance reserve and higher resistance. Neither automatically wins. [Newark](https://www.newark.com/wurth-elektronik/7443551151/inductor-high-current-15-4uh-smd/dp/08P2603) and [DigiKey](https://www.digikey.com/en/products/detail/w%C3%BCrth-elektronik/7443551181/3315119) are identity leads only. Confirm actual JLCPCB sourcing and installation.

### Run the controlled comparison

Use the [E9.13 native and CAM recipe](../../../qualification/E913/README.md#reproduce-the-focused-checks) with the pinned tooling in a clean disposable checkout of `66abbcd`. Those scripts regenerate files in their working product. Never run regeneration over the sealed checkout. Reuse an existing matching board export if available. Set `CAM` to the provisioned interpreter, `board` to the absolute external output directory containing the matching CAD and both geometry files, and `review` to the absolute folder containing this replay in the handoff checkout. Run from that handoff checkout.

~~~bash
set -euo pipefail
export PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
unset PYTHONOPTIMIZE
root=$(git rev-parse --show-toplevel)
review="$root/rev2/reviews/B3-E9/66abbcd"
scratch=$(mktemp -d)
cd "$root/rev2/qualification/E913"
timeout -k 5 600 "${CAM:?set CAM}" -B "$review/replay_write.py" "$scratch/replay" "${board:?set board}"
printf '%s\n' "$scratch/replay/write-review.json"
~~~

The first row must reproduce the published 138 cutoffs and 566 periods before the comparison continues. A zero exit only verifies execution and the existing numerical checks. Review cutoffs separately and compare raw results. A geometry refusal is a provenance finding. Do not replace hashes, substitute native mode for the controlled replay or reinterpret a cutoff as a measured outage.
