# Can we disconnect the retained supply earlier?

**Keep the fitted switch on engineering hold.** A check on X alone cannot distinguish a charged Y from a discharged one. Watching the inlet release signal as well catches a commanded shutdown earlier. A short shutdown pulse or a local loss of PWM can still leave the output feeding the input. No tested option warrants a BOM change yet.

## What changed in the editable trials

The [single supervisor](../rejoin/README.md) uses U155 to qualify X before U152 can conduct. The [second supervisor](../advance/README.md) splits the 19.1 kΩ release leg into 16 kΩ and 3.09 kΩ. U156 monitors the junction through 53.6 kΩ and pulls U155's manual reset low on loss. [Schematic generator](tap.py) and [routing generator](tapboard.py) create a fresh native KiCad project in scratch space. Changing the starting board, package map or copper invalidates the receipts. No issued schematic, drill file or purchasing line uses these parts.

| Native check | X alone | X plus release |
|---|---:|---:|
| Audit and returns | [Layout](layout-HOLD.json) · [Returns](returns-HOLD.json) | [Layout](split-layout-HOLD.json) · [Returns](split-returns-HOLD.json) |
| Nets / plated barrels | 329 / 957 | 331 / 967 |
| Segments / ground stitches | 5,025 / 357 | 5,074 / 359 |
| Factory placements / through hole | 457 / 10 | 461 / 10 |
| Via faces / physical holes requiring disposition | 69 / 68 | 70 / 69 |
| ERC, DRC, parity errors and opens | 0 | 0 |

KiCad 9.0.9 and 10.0.6 provide independent exports. [Readback](reader.py) checks the pin map, geometry, nets after etch, both stencil and mask layers, component positions and 40 access points. The closest C407 access is 0.501002 mm against 0.500 mm, only 1 µm modeled spare beside R188. The split trial adds a top ISO_PERMIT via face at (48.42, 34.81) mm. DSE paste area ratio is 0.7622 at 125 µm. These dimensions need factory and fixture tolerances. The local catalog snapshot had zero stock for both C1849511 and C2863756. No new placement is authorized.

## Copper decision

A bottom-layer pickup joined the regulator and GNSS feeds downstream of their intended common point. [The bridge](bridge-tap-HOLD.csv) gave 2.869–3.626 mΩ mutual resistance and [an added stitch](stitch-tap-HOLD.csv) gave 7.569–7.909 mΩ. Both exceed 1.5 mΩ. Removing both and retaining a dedicated In2 connection brought the [three pitch checks](split-tap-HOLD.csv) below 0.224 mΩ.

[DC transfer](power.py) compares the [single](single-loaded-HOLD.csv) and [split](split-loaded-HOLD.csv) layouts with the existing [port limits](../../buck/input_network.py). The two widths and four temperature, stack and mesh cases give 0.20323 mΩ maximum mutual resistance. The split trial reaches 44.87270 mΩ from T to X, 220.79478 mΩ from X to Y and 42.63324 mΩ to GNSS. That leaves +0.46730, +9.20522 and +12.86676 mΩ respectively. The guarded DC estimate at U403 has +22.263 mV. The 940 mΩ analog stress at −40 °C gives 947.799 mΩ, **−12.201 mΩ** to 960 mΩ on both layouts and on the [issued control](../../buck/pwm80-budgets-HOLD.csv). Keep this adverse case. The [local ground transfer](split-return-HOLD.csv) is a clipped DC calculation, with up to 3.895 mΩ between ports. It cannot bound switching pickup or common-mode motion.

## Electrical decision

In the [island comparison](../advance/island-choices-HOLD.csv) the unloaded trial at index 7 sends 316.463 µC in reverse. The forced sink at index 85 gives 630.927 µC and falls outside the voltage or winding model. Keep the latter as a fault control. Of 429 switched trials, 424 lost RUN and rejoined. All 424 rejoined without positive sampled prebias, but 37 of the 429 exceeded the guarded shunt limit. Twenty-four are on the earlier reference 83 pressure case and thirteen are outside the winding or voltage model.

The [429 switched cases and 72 gate simulations](../advance/README.md) include a 100 µs release command that provided 97.73 µs of recognition and allowed 41.501 µC to return. At 105 µs the return was 0.022 µC. Sensing soft start instead still allowed 40.753 µC at 50 µs. Keep the existing protection, the initial [185.447 µC failure](../reverse/README.md), the short pulses, local PWM dropout and prebiased rejoin as controls.

[Combined charge and monitor check](../overlap_draw.py) reads all 84,448 events and reproduces current, rail and winding/controller decisions per profile. Of the 52,423 clearing those three screens, the entire additional DC budget for the released detector pair would consume the remaining current spare on 3,597–3,943 events. For assertion, that sensitivity is 11,550–12,581. This charges the full detector load, credits no removed divider, and does not assume assertion normally coincides with host demand. It is a headroom calculation. Only a switched replay and synchronized current capture can establish actual incidence. Cases mix service and deliberate stress.

## Reverse-blocking switch alternative

[Direct substitution check](bidirectional.py) uses TI [TPS25947, SLVSFC9C, sections 6.3–6.7, 7.3.5.1 and 7.3.7](https://www.ti.com/lit/ds/symlink/tps25947.pdf) for TPS259472ARPWR. The fitted enable and sense dividers would require at least 7.009 and 9.134 V respectively. Neither works on this rail. The recommended PG ceiling is 5 V and the existing pull source can reach 5.10 V. A changed package and netlist would be mandatory.

A 4.99 kΩ / 2 kΩ divider on each input gives PG pickup at 4.096–4.316 V and release at 3.725–3.938 V with independent 0.65% leg errors and pin leakage. A 150 kΩ PG shunt gives 3.387–4.843 V high across the modeled pull and leakage range. Low drive, interrupted startup and the 10 µs minimum reset still require proof. Using the single-trial copper, ±3% installed R151 and a hypothetical 0–45 mΩ switch, 150 mΩ misses the 230 mΩ ceiling by 6.133 mΩ. With 140 mΩ the calculation leaves +4.167 mΩ. TI gives 45 mΩ at 3 A. It does not guarantee this resistance at the actual operating current.

For a 4.65 V step, C168 at 3.432 µF and the revised divider give 12.85 ms to enable. Keep the [930 ms schedule](../rejoin/time-HOLD.csv), replacing the original ramp and adding this delay. As a sensitivity only, scale the equation 4 nominal slew with 0.81–3.82 µA relative to 2.21 µA and oppose ±6% dV/dt capacitance. Preserving the previously tested fastest ramp requires at least 62.09 nF. Reaching 5.10 V within the schedule allows at most 18.69 nF. At 15 nF, a nominal redesign would need the recommended series 100 Ω and a new current replay. The fast corner alone demands 170.43 mA into 695.117 µF before loads. The current-to-slew ratio is an assumption. These numbers reject reuse of the old timing and current evidence. They do not establish that all new designs fail.

TI's 1 µs reverse response at the specified overdrive and 50 µs recovery are typical. The startup test uses a discharged output. Neither supplies a maximum transient reverse charge during the measured failure scenarios. Obtain device behavior under the actual prebias, PG drive through partial power, worst-case delays, and X/Y voltage and signed current through interruption and retry before any selection.

## Replay

From E920, run `python3 -B experiments/uv/verify.py` for readback and add `--full --scratch /external/new-directory` for both native projects and the two rejected copper controls. The full [interlock command](../README.md) adds the switched and overlap checks. For a CUDA cross-check use `python3 -B experiments/overlap_draw.py --cuda` with PyTorch and a CUDA device. The ordinary replay uses NumPy. Both use 64-bit values and the same limits.
