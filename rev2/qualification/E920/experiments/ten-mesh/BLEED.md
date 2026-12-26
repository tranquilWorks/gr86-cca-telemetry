# Conditional release from the distributed mixed bank

**Engineering hold.** The [three-group bound](../banks/README.md) turns on the shunt no later than 295 µs into the 4.2 ms interval. The following independent bound allows nonuniform ceramic voltages, a shared resistive ground and one opening of U801. It retains the 0.30 V cutoff, the independent 0.10 V restart criterion and the adverse large socket. It does not certify any load waveform or the duration of Q152 enhancement.

## Copper

Run `python3 -B experiments/ten-mesh/bleed.py`. The [receipt](bleed-record-HOLD.csv) fixes the board and inputs. To solve the [full matrices](bleed-matrix-HOLD.csv) from the regenerated sorted export run

```sh
"$CAM" -B experiments/ten-mesh/bleed.py "$scratch/mixed/sorted.json" --full --jobs 2
```

The numerical functions in [the existing discharge study](../../design/discharge.py) run on the mixed placement. The exact original 15 paths are tested first against the existing allocations. Compare the [original](../../checks/si/bleed-copper-HOLD.csv) and [trial paths](bleed-paths-HOLD.csv). The DC foil solver applies the same hot, recessed pads, 80% nominal lines and finite via walls as the main positive and return study. It uses 0.050 mm at zero offset and 0.040 mm at 0.37 pitch offset. The principal discharge return to Q152 uses 0.115 and 0.100 mm with the same offset pair. Charge the larger resistance **plus** the entire spread. Test another factor of 1.10 separately. Retain each clipped boundary as an open perimeter.

* Independent electrode groups for C180–183, C158, C812 and C817 keep the original probe definitions intact. The additional socket return clip extends from (71,43) to (93,77) mm for C812 and C817. The logic side uses the [positive matrix](matrix-load-HOLD.csv) and [earth matrix](matrix-ground-HOLD.csv) at 0.050 and 0.100 mm respectively, plus the 0.080 mm coarse positive comparison for C201, C204 and C801. C213–216 have a single positive mesh for this remote check. The 10% increment is a sensitivity. Confirm these actual paths, clamp resistance and ESR at service temperature and as mounted.
* The 122 mΩ allowance includes each R165 or R184 foil route and its return. The 44 mΩ logic allocation starts at R177.2. The 1 mΩ bridge is already in the 146 mΩ total series allowance. Reserve 207 mΩ for the switched path before the separate 20 mΩ socket wiring. For a remote capacitor, split the return through U801.2. In a passive resistance network the end-to-end effective resistance cannot exceed the sum via this intermediate terminal. This follows from the maximum principle for unit-current potentials. The finite meshes with distinct probe sets are approximations to these physical resistances.
* With identical applied test currents, averaging the trial flow down each branch puts half the current in each 4.70 Ω resistor. By convexity the shared foil loss is at most the mean of the branch losses. The effective loss cannot exceed this trial loss. Use 4.70 × 1.08 / 2, add the full 750 mΩ limit for Q152 and the entire copper allowance, giving at most 3.410 Ω locally. The correspondingly allowed direct and switched driving-point resistances are 3.600 Ω and 3.827 Ω. Other small bypasses, package ESR, local spreading and analog leakage must fit within the tested totals or be charged separately.

## Distributed comparison

The [release table](bleed-distributed-HOLD.csv) uses equivalent loop resistance **upper bounds**. Use µF, Ω and µs. Let `C` be a positive diagonal capacitance matrix, `v` the individual differential storage voltages and `R` the symmetric positive-definite matrix of differential resistive transfers, with the shunt active. Series losses may be included as diagonal terms. Require a fixed passive resistance model and fixed differential capacitances over the counted interval. For capacitors between nonuniform local returns the entries of `R` need not have a common sign.

Put `M = √C R √C`, `x = √C v` and `bᵢ = eᵢ/√Cᵢ`. For independent port currents `uᵢ`, write

    x' = −M⁻¹ x + Σ bᵢ uᵢ
    τ = Σ Cᵢ,max Rᵢᵢ,max ≥ trace M ≥ λmax(M)

An open switch removes the common current of the isolated group. Let `P` have orthonormal rows spanning the perpendicular complement of `√C 1card`. Then the observable state after opening is `Px`, with matrix `N = P M Pᵀ` and forcing vectors `P bᵢ`. Indeed, the sum of the card-side currents entering the resistor network is now zero. The voltage change of the floating common terminal is eliminated by projection. The ceramic redistribution modes on that side are still present. A direct-logic measurement has `PᵀP bᵢ = bᵢ`. There is no claim about the isolated card's common voltage. A high-impedance logic probe can be included as a vanishingly small extra capacitor with the appropriate loop bound.

**Initial charge.** Let `T` be elapsed time after handoff. For `t ≥ τ/2` the spectral norm of `M⁻¹ᐟ² exp(−t M⁻¹)` is at most `exp(−t/τ)/√τ` by maximizing over scalar eigenvalues. The same holds for `N`. Both exponentials are contractions by `exp(−t/τ)`. Across the opening, `N⁻¹ᐟ² P M¹ᐟ²` has orthonormal rows. For `T ≥ τ` at least one segment is long enough for the first estimate. Apply it on that segment and ordinary contraction on the other segment, using the row contraction if the first was long. Since `‖N¹ᐟ² P bᵢ‖² = Rᵢᵢ` and `‖x(0)‖ ≤ 3.46 √Σ Cᵢ,max`, the resulting magnitude is bounded by

    3.46 √(Σ Cᵢ,max Rlogic,max / τ) exp(−T/τ)

Here `Rlogic,max` multiplies the whole capacitance sum. The same expression bounds the uninterrupted case. It includes non-coincident maximum capacitances across locations.

**Signed leakage.** For an interval with no switch transition, integrate the absolute value of the impulse transfer. The kernel `exp(−t M⁻¹)` is positive-definite at each time. Cauchy–Schwarz over terminals and over time gives at most `√(Rᵢᵢ Rⱼⱼ)` for the integral from input `j` to probe `i`. With an opening followed by time `d`, define `q = P bᵢ` and `a = qᵀ N exp(−d N⁻¹) q / Rᵢᵢ`, so `0 ≤ a ≤ 1`. The post-opening response has the same bound multiplied by `√(1−a)` from its truncated output integral. For the pre-opening response the effective output vector is `Pᵀ exp(−d N⁻¹) q`. Its quadratic form with `M` uses `2d` in place of `d` and is at most `a Rᵢᵢ`. The total multiplier is at most `√a + √(1−a) ≤ √2`. This covers one abrupt opening at an arbitrary time or one already-open bank. Use the sum of individual absolute peak currents. Under the existing 13.5 µA per group plus 1.45 mA remote leakage assumption, the independent upper envelope adds

    √2 × 0.0014905 × √(Rlogic,max Rcard,max)

Do not apply this argument to unbounded post-cut loads, uncontrolled replenishment, a repeated U801 connection, changing FET conductance, turn-off charge injection, or a slow dielectric mode absent from the RC model. A negative external load can have a nontrivial shared return. Establish the residual bound or measure that the actual loads cannot lift the monitored nodes. Verify the initial 3.46 V bound, no added inductor energy after handoff, actual VGS, rail and socket trajectories, timing, ESR and dielectric rebound directly.

At 266.200 + 34.788 µF, `τ ≤ 1064.155236 µs`. Counting from 295 µs gives 88.986112 mV from initial charge and 7.823975 mV from signed leakage, or **96.810087 mV by 4.2 ms**. This leaves 3.189913 mV to 0.10 V. The corresponding 31.668 and 54.632 µF controls give 93.217554 and 121.161609 mV. A negative calculated headroom means this bound cannot establish the condition. It is not a predicted failure waveform. The additive resistance sweep debits the same extra resistance once per driving-point path. A negative admissible increment indicates how much common resistance would have to be recovered **under these assumptions**. No additional resistance or current is authorized by the study.

### The long C812 branch

For the 34 paths, the largest local copper loop is C181 via R184 at 63.159 mΩ. The largest remote loop is C801 at 25.024 mΩ. C817 is 8.809 mΩ, and the socket contact pair is 4.597 mΩ. Those loops, the bridge and all 15 original probes stay inside their respective copper allocations after the separate 10% increment.

There is an important exception to extrapolating the 20 mΩ socket allowance. C812 bypasses U806 on a longer branch. It was outside the original 15-probe set. The new positive and return solves give 162.564 and 2.114 mΩ respectively. Their total **fails the same 20 mΩ comparison by 144.678 mΩ**, or 161.146 mΩ with the extra 10%. Keep the outlier. A local drop at U806.VCC is not the drop at J801. Check the actual supply there against its digital, switching and timing thresholds.

The limiting calculation above (row family `allocation`) is therefore a control. Three new independent sensitivities retain all of the bypass charge. For 143.676 µF local, 122.524 µF remote, 34.788 µF switched, 295 µs handoff and one opening they give the following results.

| Resistance hypothesis | Logic upper bound at 4.2 ms | Additional common resistance to 0.10 V |
|---|---:|---:|
| `extracted10`, largest extracted path in each group times 1.10 | 92.633 mV | 78.50 mΩ |
| `C812_only`, 20 mΩ near the socket, 200 mΩ for C812 | 96.999 mV | 31.61 mΩ |
| `all_at200`, 200 mΩ for the whole switched bank | 98.657 mV | 14.10 mΩ |

For `C812_only`, charge the extra 180 mΩ against 0.156 µF in the trace and use the full 4.007 Ω loop for **all** leakage. The 0.156 µF is already in the bank sum. This adds 28.08 ns to the trace. The logic bound retains only **3.001 mV** before ESR and measurement allowances. In `all_at200`, retaining the entire 54.632 µF pressure case gives 124.212 mV. The extra tests challenge whether this long branch would by itself exhaust the timing margin. They do not waive the failed resistance comparison or the requirement to capture the actual C812 and rail trajectories. Include uncertainty, inductor current, leakage, ESR, partial power and the measured onset and duration of shunt conduction in any decision.

