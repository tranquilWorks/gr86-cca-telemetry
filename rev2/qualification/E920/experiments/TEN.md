# Logic and card capacitance alternatives · HOLD

**The original bank misses its storage floors in the manufacturer's model. The new layout is a conditional alternative.** The linked trials change capacitance, stored energy and physical current distribution together. Do not interchange them with the issue 256 bill, placement or approval records.

## Candidate populations

Each entry is an independent board location. “Local” means 3V3_SOURCE and “remote” means +3V3. Keep C801 and the smaller bypasses in their own terms.

| Bank | 256 | [Mixed overlay](ten_native.py) and [paired overlay](pair_native.py) |
|---|---|---|
| Local | Four 22 µF | Keep C157 at 22 µF. Fit 10 µF at C155, C156, C179 and C180–C183 |
| Remote | Two 22 µF | Fit 10 µF at C201, C204 and C213–C216 |
| Card | One 22 µF | Fit 10 µF at C803 and C817 |
| Input Y and charger | C151, C175, C408 and C411 each 22 µF, C409 at 4.7 µF | Unchanged on mixed. [Paired only](PAIRED.md) changes C151, C408 and C409 and adds C184 and C412 |

[TYSPYCE method](BIAS.md) · [mounted screens](banks/README.md) · [supplier, land drawing and assembly](ten-source/README.md) · [layout comparison](TRIALS.md)

## Cold and hot limits

Read the signs as µF **above** the required 53 local, 38 remote and 12 on the board at the card. These are minima over seven temperatures, six frequencies through 100 kHz and 3.46 V. Take 90% initial value and apply the chosen history factor independently to the joint temperature and voltage response. Keep the 10-year C801 control with 40% bias and one-hour reference, and 80% initial, 85% thermal and 60% bias on the small parts. A model of nominal parts cannot give a limit on a purchased lot.

| [Population](wide-cases-HOLD.csv) | History | Local | Remote | Card |
|---|---:|---:|---:|---:|
| 256 | 85% | −14.928 | −14.011 | −2.456 |
| Wider 22 µF in all seven positions | 85% | −3.381 | −8.237 | +0.431 |
| [Mixed](ten-floor-HOLD.csv) | 85% | +0.618 | +4.740 | +0.625 |
| Mixed | 70% | −8.844 | −2.317 | −1.603 |
| 8, 5 and 2 ten-microfarad parts | 90% | +0.359 | +0.427 | +1.367 |
| Same 15, aged further | 85% | −2.606 | −1.555 | +0.625 |

The mixed group needs at least 84.021% of the sampled response after tolerance. Swapping C157 with C215 preserves part counts yet fails the local floor at 15 of the 42 combinations at 85%. Keep the [site check](ten_scope.py). The 8, 5 and 2 option needs [89.395%](wide-retention-HOLD.csv) locally, equivalent to at most 2.146 percentage points per decade of hours under a linear log-time loss law from hour one over ten years. Establish actual loss at the rated bias, AC stimulus and temperature, including de-aging at reflow. No generic aging rate qualifies this part.

## Charge and minimum nameplate sum

The [mixed launch calculation](ten-charge-HOLD.csv) integrates piecewise linear differential capacitance from 0 to 3.46 V and checks the steepest point separately. The 13 new devices upstream of U801, C157 and C801 total 162 µF nominal. The two socket parts charge separately. The full stress is 162 × 1.56 + 11.872 + 1.608 = **266.2 µF**, 31.2 above the 235 µF check. For 1.50 ms, 254.3 mA standing, 4.55 V and 80% conversion, the scalar result reaches 925.895 mA inclusive, leaving 4.105 mA. It exceeds 930 mA at 1 ms. At 1.265 times nameplate the corresponding sum including the same allowances is 218.41 µF. An upper charge screen cannot establish the physical shunt peak or the actual starter slope.

[The search](wide.py) enumerates all 196 nonempty combinations of the following four parts through 132 µF nominal per unswitched bank. C801 remains 10 µF, so even the full 132 µF at one bank alone exhausts 235 µF under the 1.56 pressure. Behind the socket switch enumerate four options through 22 µF with the separate 34.788 µF upper challenge. Each bank has its own lower limit and the upper logic charge is additive. Minimizing nameplate independently in each bank therefore gives a lower bound even with unlimited routing area.

| Code | Automotive trial | Public response |
|---|---|---|
| O | [MCAST32MSB7226KPNA01](https://ds.yuden.co.jp/TYCOMPAS/or/detail?pn=MCAST32MSB7226KPNA01&u=M), 22 µF | [Issued and 47 µF](bias-HOLD.csv) |
| W | [MCAST32MAB7226KPCA01](https://ds.yuden.co.jp/TYCOMPAS/or/detail?pn=MCAST32MAB7226KPCA01&u=M), 22 µF | [Wider 1210](wide-HOLD.csv) |
| T | [MCAST32MSB7106KPNA01](https://ds.yuden.co.jp/TYCOMPAS/or/detail?pn=MCAST32MSB7106KPNA01&u=M), 10 µF | [Ten-microfarad](ten-HOLD.csv) |
| F | [MCASL32MSB7476KPNA01](https://ds.yuden.co.jp/TYCOMPAS/or/detail?pn=MCASL32MSB7476KPNA01&u=M), 47 µF | [47 µF comparison](BIAS.md) |

At 85%, the [smallest successful lower combinations](wide-widths-HOLD.csv) require 90 and 60 µF plus C801. This yields 263.08 µF at the 1.56 stress, 28.08 too much. At 70% even the card no longer fits its combined lower and upper limits. At 90% the best nameplate comparison gives 231.88 µF. These conclusions cover this menu and the chosen tolerance histories only. Keep every failed row.

The W part has a maximum 2.80 mm width and thickness. It is outside the 2.70 mm allowance and has no confirmed factory path. It yields 16.204 µF before tolerances at +125 °C and 3.46 V, and [11.778 µF after initial tolerance and 85% history](wide-reservoir-HOLD.csv) at 5.10 V on Y. It offers no justified drop-in solution. The T part has an exact [public Global Sourcing lead](ten-source/README.md). With a common reel, the mixed quantity screen adds $138.39 per 50 boards before losses, placement charges, customs and freight. Require a JLCPCB allocation, lot traceability and support for opposing-face pads, double reflow, flex, stencil and the moving probe before selection.

## Reproduction

In addition to the [original 133 models](BIAS.md), obtain 63 files for T (230906 version 1.0) and 63 for W (260415 version 1.0) from the manufacturer's temperature and bias download, with each MPN in its own subdirectory under `TY_MLCC_MODELS`. Use the paths and public URLs printed by the commands. Verify the model hashes in the AC tables. No manufacturer netlist is redistributed. For each additional model ngspice and the independent nodal solve must agree at all 13 frequencies. Use the first six for the installed-capacitance screen.

```sh
"$CAM" -B experiments/ten.py --sources
"$CAM" -B experiments/wide.py --sources
"$CAM" -B experiments/ten.py --simulate
"$CAM" -B experiments/wide.py --simulate
```

Both new distributions remain engineering trials. Require installed differential and integral charge, impedance and aging evidence on the exact population, converter and input replay, and the separate physical and supplier gates.
