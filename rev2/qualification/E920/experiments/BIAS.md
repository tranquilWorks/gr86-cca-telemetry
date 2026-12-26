# Ceramic capacitance at the installed voltage · HOLD

**The fitted 22 µF marking does not establish the 53, 38 and 12 µF installed floors.** Cold small-signal predictions warrant a direct per-bank measurement and a second population trial. A 47 µF substitution alone would increase startup load and leave the socket short.

[Bank model](../auxiliary/README.md) · [model identities and AC measurements](bias-HOLD.csv) · [replay](bias.py)

## What was checked

The issued population contains eleven [MCAST32MSB7226KPNA01](https://ds.yuden.co.jp/TYCOMPAS/ap/detail?pn=MCAST32MSB7226KPNA01&u=M) parts. The isolated comparison uses [MCASL32MSB7476KPNA01](https://ds.yuden.co.jp/TYCOMPAS/ut/sm/detail?pn=MCASL32MSB7476KPNA01&u=M). No substitute has a confirmed order or assembly path. The manufacturer's [temperature and bias service](https://spyce.yuden.co.jp/TYSPYCE/ap/C/spyce.html?productNo=MCAST32MSB7226KPNA01) exposes ordinary two-terminal circuits at specified operating points. See its [model guide](https://www.yuden.co.jp/en/product/support/com_lib/upload/TYTempDCBiasModel_e.pdf). Each bias and temperature combination is a separate linearization.

* Run `"$CAM" -B experiments/bias.py --sources` from the candidate directory for the acquisition list. Keep the original 133 plain SPICE responses outside the repository under `$TY_MLCC_MODELS`, preserving the indicated paths and bytes. Do not use a different simulator format or normalize line endings. The IDs are 260115, version 3.0 and 251203, version 1.0 respectively.
* `"$CAM" -B experiments/bias.py --simulate` rebuilds the 1,729 AC points at 100 Hz through 2 MHz with ngspice and an independent complex nodal calculation. Agreement must be within 0.1 ppm or 0.1 nΩ. The input digest, control, revision, part, grid, passive elements and derived values are checked. Above resonance an inductive reactance earns no equivalent capacitance. Without the flag the reader checks the archived results, 12 corruption controls and the derived tables offline.
* Agreement checks the numerical translation only. A typical curve supplies neither a joint production minimum nor a storage guarantee. No transient large-signal, piezoelectric, mounting, lot spread or crack model is implied. Preserve the earlier severe assumptions beside the predictions.

## Cold minimum

At −40 °C, 3.46 V and 1 kHz the two parts predict **13.281 and 29.18 µF** per device before applying initial tolerance or aging. [The 6,048 combinations](bias-floor-HOLD.csv) use the joint DC and temperature result once, an adverse 10% initial tolerance and the retained lifetime and smaller capacitor assumptions from the [original calculation](../auxiliary/bank-life-HOLD.csv). Use the component-specific C801 contribution. It is not interchangeable with C803. At 90% retention, 0.95 small-capacitor bias factor and 1.00 C801 bias factor the following values are in µF.

| Temperature, frequency | 47 µF local / remote count | Local | Remote | Socket |
|---|---|---:|---:|---:|
| −40 °C, 1 kHz | 0 / 0 | 43.089 | 32.114 | 10.816 |
| −40 °C, 1 kHz | 1 / 1 | 55.969 | 44.994 | 10.816 |
| −55 °C, minimum across six frequencies | 1 / 1 | 52.729 | 43.132 | 10.127 |
| +25 °C, 1 kHz | 0 / 0 | 50.673 | 35.906 | 12.712 |

The original −40 °C margins are −9.911, −5.886 and −1.184 µF. Even the mixed comparison misses the local floor under the colder pressure and still needs a separate socket remedy. At 5.1 V the [individual reservoir study](bias-reservoir-HOLD.csv) gives minima of 8.896, 8.402 and 6.919 µF respectively at 90, 85 and 70% retention. Preserve 7.70 µF in the established stress tests. A more favorable model cannot waive an installed limit.

## Upper charge

[The 3,528 launch rows](bias-ramp-HOLD.csv) integrate the piecewise linear C(V) curve with eight bias points from 0 through 3.46 V. Compute both charge divided by final voltage and the highest differential value. The reference case applies +10% initial tolerance to the two modeled parts. The other cases use the earlier independent 1.265 and 1.56 factors for the large capacitors. Smaller bypasses and C801 remain separate. The screen maps total and peak slope to 5 V current at 4.55 V, 80% efficiency, 253 mA logic, and 100.5 mA upstream including the 10 mA allowance once. It reproduces all seven constant-capacitance controls. It does not replace either regulator or the time-domain R128 result.

| Counts of 47 µF across six positions | Max average / peak µF from reference curves | Reference peak A | 1.265 peak A | 1.56 peak A |
|---:|---:|---:|---:|---:|
| 0 | 154.147 / 176.155 | 0.727 | 0.761 | 0.853 |
| 1 | 177.108 / 204.354 | 0.789 | 0.830 | 0.938 |
| 2 | 200.707 / 232.554 | 0.851 | 0.900 | 1.024 |
| 3 | 224.857 / 260.754 | 0.913 | 0.969 | 1.109 |

All currents here use 1.5 ms rise. At two replacements the upper case has 311.392 µF and misses 930 mA by about 94 mA. A bank that improves cold droop can still break startup. Before fitting a change, bind its differential impedance at load-step frequencies, charge and slope during startup, actual rise distribution, release and enable delays, damping, discharge, terminal geometry, stock route and both power-transfer tests to the same population.
