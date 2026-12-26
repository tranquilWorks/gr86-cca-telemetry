# Capacitor selection after the host load falls

**Keep the issued population on hold.** Four native layouts solve different parts of the storage problem. None establishes that the fitted switch can supply a writing card during abrupt host load release. Increasing socket storage helps after cutoff and increases recharge current before cutoff.

| Trial | Segments | GND stitches | Plated barrels | Upper effective charge expressed as µF | Reserve to 235 µF |
|---|---:|---:|---:|---:|---:|
| [K, fifteen 10 µF units](k-mesh/README.md) | 5,008 | 361 | 964 | 231.880 | +3.120 |
| [B, revised distribution](b-mesh/README.md) | 5,017 | 360 | 964 | 234.376 | +0.624 |
| [C, local trim and split host storage](c-mesh/README.md) | 5,017 | 361 | 964 | 233.908 | +1.092 |
| [D, 4.7 µF trims and remote 2.2 µF](d-mesh/README.md) | 5,018 | 361 | 965 | 234.376 | +0.624 |

The [generator and check](k_stage.py) use the issued board at SHA-256 `6336da91507fb06dad61b83387dd0f436b414441b2adaa2e6e4bb6bb765d7328`. All four retain 324 nets and zero opens. ERC, DRC, netlist parity, three etch cases, two sets of plated continuity and the return and field checks apply to each project separately. The generated projects are engineering alternatives. Do not send their fabrication or placement files to a factory.

## Why D still fails

On the [D layout](d-layout-HOLD.json), the lower storage estimate after ten years gives 53.28771 µF at U151, 38.06939 µF at the host and 12.56252 µF at the socket. This leaves 0.28771, 0.06939 and 0.56252 µF. The [age comparison](d-mesh/age-HOLD.csv) uses 3% per time decade through 87,660 hours from 48 h for the 10 µF parts and 1,000 h for the trims. Applying the same 48 h origin to every part fails the host floor. At 70% joint retention D falls to 45.255, 32.174 and 10.696 µF. The temperature, AC level, tolerance, displacement, aging and installed charge bounds require supplier and mounted-part evidence.

The [matched V11960 release](d-window/branch-HOLD.csv) gives three different decisions at the same controller setting. The table uses independent peaks, which occur at different times.

| Socket storage | Peak feed | Spare to 244 mA | Peak difference | Spare to 50 mV |
|---|---:|---:|---:|---:|
| 8.000 µF | 237.741 mA | +6.259 mA | 49.97618 mV | +0.02382 mV |
| 8.160 µF | 238.478 mA | +5.522 mA | 50.12940 mV | −0.12940 mV |
| 12.562524 µF | 255.436 mA | −11.436 mA | 53.65441 mV | −3.65441 mV |

Even the installed lower estimate exceeds 244 mA from +2.151 to +8.667 µs. Permuting 378 placements did not resolve the problem. The [D timing analysis](d-window/README.md) preserves the narrow fixture failures, slope and phase effects, voltage recovery, host and socket terminal checks and signed charge balance. The small interruption fixture does not represent installed storage. Compare the [active response trial](ballast/README.md) before changing any capacitance.

## Cost and sourcing

[Original K and B ledger](k-source/README.md) · [C and D sourcing](k-source/additional-HOLD.csv) · [Cost by lot strategy](k-source/additional-cost-HOLD.csv) · [Trim sheet revisions](k-source/additional-sheets-HOLD.csv)

The pooled estimates including the existing setup allowances are $229.07 for C and $235.26 for D, against $220.79 for issue 256. Both have 460 factory placements. The D public snapshot lacked 750 C1893295 and 45 C1864363 parts for that setup. These are component estimates, without allocation or a landed quote. Neither option solves the power issue or meets the commercial target. U401 remains the only owner placement.

## Repeat and inspect

Run `python3 -B experiments/k_supply.py` for the stored numerical tests and `python3 -B experiments/k_stage.py` for the four layout receipts. The [full replay](README.md) requires local model data from [Yageo Y-SIM](https://yageogroup.com/search/simulation). No board or circuit file goes to that service. The repository retains the reduced results and hashes. It does not distribute the vendor model files.

Set `KEMET_YSIM` to the data parent. Use the part and folder maps, requested points, file names and checksums in [K](k_model.py), [B](b_model.py), [C](c_model.py) and [D](d_model.py). The input consists of per-part frequency and bias curves in JSON and matching CKT responses at the requested frequency. Request a shunt curve at 50 Ω, 100 Hz to 10 MHz, using the exact MPN, tolerance, voltage and temperature specified by each record. Preserve the returned file locally. Changed models require review before regenerating evidence. The [model replay](k_supply.py) parses the inputs, checks identities and reconstructs circuit checks from bounded values. The trial covers 14,592 model rows, 231 independent AC comparisons and 26 negative controls.

Use `python3 -B experiments/verify.py --full --part kemet --scratch /external/new-banks --jobs 2` to regenerate the layouts and rerun the four mesh checks. To check only the host-release decision with saved inputs use `python3 -B experiments/d-window/verify.py`, or `"$CAM" -B experiments/d-window/verify.py --full --jobs 2` for the 734 trajectories.
