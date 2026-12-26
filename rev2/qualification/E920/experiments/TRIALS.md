# Editable alternatives and hot paths

**Provisional designs only.** These are reproducible changes to the native issue 256 schematic and routed board. They have no released manufacturing files or inspection package. They share 324 nets. They do not share the same land, via, charge or thermal assumptions.

## Recreate outside the checkout

Use the [pinned environment](../VERIFICATION.md), from E920. Choose a new, absent directory under an existing external scratch root. Keep assertions enabled.

```sh
NEW="$TMPDIR/e920-unfitted-$(date +%s)"
python3 -B experiments/verify.py --full --part mixed --jobs 3 --scratch "$NEW"
python3 -B experiments/verify.py --full --part recharge --jobs 2
```

For each of `mixed`, `paired` and `precision`, open the project under `$NEW/<name>/cad`. Compare `audit.json` and the normalized native extraction `sorted.json` with the reference **test inputs** below. Do not copy these files over the working project. The [first stage](ten_stage.py) and [second stage](pair_stage.py) recreate the overlays from the same issued PCB digest. The earlier [storage](TEN.md) and [charger](PAIRED.md) screens cover different operating points.

| [Trial](pair_scope.py) | Base | Added factory operations | Footprints / segments / vias | Pads / factory fits | Via faces / drills requiring review |
|---|---|---|---|---|---|
| [Mixed](ten-layout-HOLD.json) | 256 | 9 SMT insertions | 513 / 5,010 / 912 | 1,580 / 459 | 69 / 68 |
| [Paired](pair-layout-HOLD.json) | Mixed | 2 more SMT insertions | 515 / 5,019 / 912 | 1,584 / 461 | 70 / 68 |
| [Precision](precision-layout-HOLD.json) | 256 | No extra placement | 504 / 4,993 / 903 | 1,562 / 450 | 69 / 68 |

All three have zero ERC, DRC, parity and open errors under the [two-version checks](ten_read.py). The extraction checks connectivity at nominal, reduced-width and extra 75 µm loss. Read both sets of masks, paste and positioning data. Retain the 0.15 mm mask web check, all ten factory through-hole fits and 40 test contacts. The [body check](pair_body.py) uses maximum review envelopes on each changed face, including the original neighbors and placement sweep. It does not clear fixture support, reflow, actual adjacent component temperatures, solder fillets or bent hardware.

### Storage and paired GNSS

* [Mixed authoring](ten_native.py) and [routes](ten-routes.json) change six locations and add nine. Use the [10 µF DXF](ten-source/README.md) with a 2.00 mm gap and 1.00 × 2.50 mm lands, 0.05 mm mask expansion and matching paste. Move TP305 from (18.00, 19.50) to (13.76, 15.16) mm. Rebuild the fixture before using this variant. Check all 3,273 changed-site body comparisons. The [mounted charge trade](TEN.md) drives startup to a new 266.2 µF pressure.
* [Paired authoring](pair_native.py) also moves R163, R167, C411 and four vias and reroutes the +5 V connection to R401. The [4,983 comparisons](pair-clearance-HOLD.csv) leave 0.179698 mm at C155/L151. Neither same-face clearance nor mask overlap qualifies ceramics placed back-to-back. Confirm board bending, second-reflow retention, feeder access, AOI and electrical probing. The GND via at (34.68, 12.08) mm already serves the exposed U151 pad. Now it also intersects C184.2. Require **planar fill and cap on both faces**. Do not tent or leave solder to wick through it.
* [C409 lands](pair_read.py) use the original C101 geometry and independent aperture checks. Measure effective impedance on the actual U405 loop. Keep the 200 mΩ limit inclusive of copper.

### Lower drift at R415

[This independent layout](precision_native.py) puts TNPW08053R30DEEA at R415. Apply the [Vishay reflow geometry](https://www.vishay.com/docs/28950/recsoldpaddims-drabeyresfus.pdf) for the [same series](https://www.vishay.com/docs/28758/tnpw_e3.pdf) at R414, R911, R921 and R931 without changing their 1 MΩ codes. Gap is 1.00 mm, land length 0.90 mm and width 1.45 mm. At the former R921 center, clearance falls to 0.1527 mm. Change X from 66.75 to 66.7125 mm and remove the short AUX2 jog. The [1,300 comparisons](precision-clearance-HOLD.csv) leave at least 0.306767 mm. The [thermal pressure](feed/README.md) still favors HP at 105 °C with repeated 12 ms bank loss. Average duty spare is +130.80 mW for HP and −33.90 mW for TNPW. Require measured frequency, pulse energy, joint loss, drift and hot limits before selection. No test here combines TNPW and the paired plate.

[The reader](precision_read.py) handles two exact KiCad 9 tessellations of the otherwise unchanged inner 3V3_SOURCE wing. It accepts the second known digest only with the original net, layer, region, vertex metadata and fill hashes. It bounds symmetric difference below 0.0000004 mm², boundary distance below 0.0000008 mm and each changed piece below 0.00000005 mm². It checks both renderings on 24 grids, requires three connected etched renderings and checks the full [reference region](precision-region-HOLD.json) and final digest. A new or unrelated difference must fail. The separate hot paths below do not use this wing.

## Resistance and shutdown

[Extracting the mounted paths](pair_paths.py) includes three grid conditions and both foil allowances, including the hot returns. The via inside C184.2 must remain in the field solution. Use the complete ring, land and barrel geometry plus an internal 0.56 × 0.50 mm excitation patch, displaced by 0.675 mm in the fine grid. A full equipotential terminal over the barrel would suppress its contribution. See [mixed](mixed-paths-HOLD.csv), [paired](paired-paths-HOLD.csv) and [precision](precision-paths-HOLD.csv).

| [Worst case](pair-limits-HOLD.csv), mΩ | Mixed | Paired | Precision | Limit |
|---|---:|---:|---:|---|
| X to GPS | 42.6332 | 46.1541 | 42.6332 | 55.5 |
| C162 | 19.1688 | 19.1809 | 19.1687 | 20 |
| C175 with 55 mΩ part | 64.1272 | 64.1290 | 64.1272 | 65 |
| R415 path to U405, copper | 29.0976 | 29.4649 | 29.0980 | Include joints, wear and resistor |
| C409 including conservative return | 12.1477 | 12.7298 | 12.1463 | 200 mounted |
| C409 mutual-return comparison | 4.1780 | 4.7348 | 4.1778 | Diagnostic |

All 18 failures in 348 rows are at 59 mΩ C175, down to −3.129 mΩ. The mounted limit remains. Separately [repeat the RUN study](pair_run.py) across 15,120 controls. In the [loaded_extra cases](pair-run-HOLD.csv) with reference loads and 15 mV added to copper, minimum Q152 spare is +59.835, +59.164 and +59.836 mV respectively. Paired Y spare is +4.514 mV. The independent pinned 50 mV test yields −24.641, −25.695 and −24.641 mV at Q152. Loss of C175, no ceramic support, excessive loads and leakage also remain challenges. Verify actual endpoint motion, cooling and duty. Do not infer a real-world offset from a DC copper calculation.
