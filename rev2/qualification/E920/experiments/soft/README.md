# U1401 passive startup controls · unissued trials

**Retain the existing network and keep the 480 mA hardware limit open.** No passive change tested robustly removed the first packet. The pin-current model is sensitive to solver prehistory. A benign short simulation cannot clear the regulator for service.

The 44 cases in `initial`, `gates`, `drains` and `diagnosis` use the six to eight nanosecond maximum-step Gear setup in `experiments/sensor` with a stiff 5 V input, 1.5 µH and 30 mΩ winding, 94 + 7.37 µF output, 220 nF feedforward and 5350/1014.3 Ω divider. The observation ends 82 to 84 µs after the history interval. Startup is incomplete. The initial group uses the normal 2.07 mA load scaled linearly from zero to 50 mV output with the dump open. Divider runs instead include 50 kΩ, 37.4 kΩ and 46.5 kΩ paths to ground, an extra 1.7 mA ramp from 100 to 200 mV and a conductance dump released over 0.4 µs at the release command. No actual onboard DC initial state is inferred.

Signed converter pin current is integrated between internal clock rises, between L1 rises and across every sliding 1 µs using piecewise linear interpolation. The edge thresholds are 0.5 V for both timing signals. The internal period at the first edge is 416 ns. It is a diagnostic. Bench limits still apply to the independently witnessed complete switching cycle and every continuous 1 µs. A failure of a current screen in this model requires physical investigation. Any comparison using the diagnostic clock alone may differ from the external cycle result.

| Profile | First clock mA | Highest complete L1 cycle mA | Highest sliding 1 µs mA |
|---|---:|---:|---:|
| p0, open dump | 644.47 | 501.72 | 534.67 |
| p10, 100 nF injection | 644.26 | 474.67 | 490.43 |
| c0, 20.2 Ω | 644.38 | 433.24 | 507.12 |
| c1, 10 Ω | 1.15 | 7.35 | 9.13 |
| c2, 10 Ω and +5 µA | 644.38 | 463.33 | 517.59 |
| c3, 10 Ω and +100 µA | 644.50 | 508.21 | 542.63 |
| forced0, 10 Ω and 0.51 V integrator initial condition | 644.19 | 369.50 | 325.51 |

- An isolated 350 mV FB held through the DC solution gives 1.20 mA on the first clock. Applying it at 1 µs gives 644.42 mA and a 541.54 mA sliding peak. Both are counterfactual stimuli. The FB column records the original external divider node even when the model input is isolated.
- A 3.3 V edge at 5 µs through 220 Ω and 10, 47 or 100 nF raised FB at the first clock to 0.100, 0.435 or 0.810 V. All three missed the sliding limit. Series 1, 100 or 1000 Ω in C1409 missed too.
- An idealized separate 5 V drive through 47 kΩ with 1.5 nF and switched 50 Ω pull-down represents the dump gate. A resistive gate-to-FB path from 100 kΩ through effectively open did not fix the sliding limit. A 500 µs source ramp with 1 ms prehistory produced about 1.17 mA on the first clock with or without bias. The ideal drive keeps that current outside the converter pin measurement. The gate and dump conductance are separate imposed stimuli.
- The three forced-state rows set the internal integrator initial condition to 0.51 V. All three returned to 644 mA on the internal clock. Their external and sliding averages remained below 480 mA on these captures. This mixed result reinforces the need to preserve the actual cycle witness and history sweeps.

The independent 352-case shutdown panel uses the existing `launch_study/plant.timeline` piecewise RC model with the fitted divider corner 5355.4215/1013.131975 Ω, 5.10 V output and 808 mV FB initially. At 49.528 µF, 233.2 nF C1409, 300 µs dump delay, 11 ms conduction, zero injection and 85 mA through the 3.943 V crossing plus 100 µs, the unconstrained minimum FB was −550.07 mV at 10 Ω, −427.38 mV at 12 Ω and −344.18 mV at 13.7 Ω. This already crosses the −300 mV absolute floor in [TI's TPS63070 data sheet](https://www.ti.com/lit/ds/symlink/tps63070.pdf) and the −250 mV design screen. The RC model omits pin clamping, so predicted excursions past the limit indicate unsafe modeled demands without predicting actual clamp voltage. The stronger dumps also raise instantaneous dissipation. They have no rating approval.

## Recheck

Run from this directory using the [same driver](../sensor/drive.py). Set CAM to the pinned numerical Python and VA to the read-only TI SLVMBP8A ZIP (SHA-256 `235d1a8efd991f8340dafd2e5b7f2d72280a1e1ab129fcc26b6cabf6a0e1cb5f`). No TI library is included. The quick check reconstructs all stimulus hashes, checks outcome signs and recomputes the RC panel. The optional loop emits fresh CSVs in a temporary directory and byte-compares in sequence. It requires matching ngspice and driver revisions.

```sh
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
nice -n 9 "$CAM" -B check.py
(
  set -eu
  tmp=$(mktemp -d)
  trap 'rm -rf -- "$tmp"' EXIT
  for name in initial gates drains diagnosis
  do
    nice -n 9 "$CAM" -B explore.py "$name" "$VA" "$tmp/$name.csv"
    cmp "$name.csv" "$tmp/$name.csv"
  done
)
```

The [exploratory bias log](bias-rejected-HOLD.txt) records a discarded setup whose extra branch changed the monitored supply current. The gates panel uses the corrected independently mirrored bias source. No failed setup is counted as a usable result.
