# E9.19 · reproducibility and numerical investigation

The [E9.18 reproduction](../../E918/buck/REPLAY.md) records the original E9.17 25-field disagreement, sealed 39 output and E9.18 plots. Preserve that strict comparison. On E9.19 the original 24 inlet stimuli produce 56 differences per shared solver at the original absolute and relative tolerance of 1e−7. All 26 rows including refinement cases yield 80 differences per shared solver. No reported margin sign changes. Version 39 remains the pinned regression tool. The identical 44.2 and 45.2 results on these decks do not establish general tool equivalence.

The [additional EN check](slew44-HOLD.csv) reruns the five 16 V regressions and the candidate extrema for both EN limits, reverse current and reverse charge. Its 11 distinct v44.2 rows match the corresponding v39 rows at 1e−7 absolute and relative tolerance, with unchanged sequences and margin signs. The separate [tail replay](tail44-HOLD.csv) confirms all four stacked upper-limit failures at the same tolerance. These are targeted comparisons. The unselected rows, including intermediate slew and independent capacitance sensitivities, have only pinned v39 coverage.

## Case 16, ignition cycle

[All mismatches](solver-deltas-HOLD.csv) · [Sample times and interpolated voltages](key16-HOLD.csv) · [v39 traces](inlet-trace-HOLD.csv) · [v44.2 traces](inlet44-trace-HOLD.csv) · [v45.2 traces](inlet45-trace-HOLD.csv)

The raw sample is local VIN at the first low switch state. In the 500 ns deck this changes from 3.01691986 to 2.92993536 V, a −86.9845 mV difference. Separately bracket the descending 1.10 V EN crossing and linearly interpolate VIN. The v39 switch reports low while EN is still 1.21057 V, 324.1 ns before the interpolated crossing. Cutting load changes the subsequent VIN history. Interpolation cannot restore that history.

| Maximum step | v39 VIN at EN crossing | v44.2 VIN at EN crossing |
|---|---:|---:|
| 500 ns | 3.017212 V | 2.929949 V |
| 125 ns | 2.924617 V | 2.933432 V |
| 31.25 ns | 2.928639 V | 2.928055 V |
| 15.625 ns | 2.927436 V | 2.927119 V |
| 7.8125 ns | 2.927708 V | 2.928401 V |

The two finest trials integrate all 69 ms and save from 63.95 ms. Each saved window has one falling edge. The cross-solver gap at 7.8125 ns is 0.693 mV. Convergence is nonmonotonic and this proxy event falls below U121's specified 3.5 V floor. Measure bias collapse and loss of power separately. Keep the solver disagreement open without increasing the regression tolerance.

## Reproduce

From this directory, use CPython 3.11.2, g++ 12.2.0 with the flags in [run_switched.py](run_switched.py), and ngspice 39 on Linux x86-64. Set NGSPICE to the absolute path of the binary if it is outside PATH. Use a scratch volume with several GB free. No hardware connection is required.

~~~sh
export PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1
python3 -B verify.py
python3 -B verify.py --replay
~~~

The fast command checks native part, pin and numeric invariants, deliberate failures and regenerated comparisons. The replay builds 36 core tables under a temporary directory and compares bytes. Set BUCK_JOBS for the C++ partitions and SD_JOBS for the concurrent recorder overlays. The reference comparison used independent scratch outputs for each generator. To retain scratch output instead, run `python3 -B rebuild.py "$work"` followed by `python3 -B verify.py --compare "$work"` with an empty working directory.

Library and long refinement runs are separate. The once-per-deck [adapter](shared.py) uses the shared library command interface. It omits only the batch quit command to avoid detaching the library during source. Set NGSPICE_SHARED to a trusted absolute library path. On a system using a separately extracted matching Linux runtime set NGSPICE_RUNTIME to its x86-64 library directory containing the dynamic loader, libc, libm, libgcc, libstdc++ and OpenMP. Otherwise leave it unset. The tested shared builds warned that spinit was absent. All used models are supplied in the decks.

~~~sh
work="$(mktemp -d)"
python3 -B shared.py --version
python3 -B shared_replay.py "$work" "$work" 44.2
python3 -B slew_solver.py "$work" "$work/slew"
python3 -B tail_solver.py "$work" "$work/tail"
python3 -B refine.py "$work" "$work" 39
python3 -B refine.py "$work" "$work" 44.2
for file in "$work"/*-HOLD.csv
do
    cmp "$file" "$(basename "$file")" || exit 1
done
~~~

Select the 45.2 library and matching runtime, then repeat shared_replay.py with 45.2 and compare the corresponding files. The three builds used here had these SHA-256 identities.

| Tool | Build date | SHA-256 |
|---|---|---|
| ngspice-39 batch | 2023-02-05 | `9a3a7c79eb4b839f2ca69aa5c1d2c7499b584dc671c69213eb15203aab979bc8` |
| libngspice 44.2 | 2025-01-12 | `8b24e526865425243ee57efa9dcbdde99e7220393eb77a1ab863e849a2e0d761` |
| libngspice 45.2 | 2026-02-28 | `9fd55167db67277942dc7fa6a92360f5c5303b949284dcd3e8d7760624b87b29` |

The [E912 inlet prefix](../../E912/checks/protection/12V-6.3n-60u-fast-1.0us.cir) is SHA-checked. The [D101 model](../../E912/tools/d101.py) retains cold and reject controls. The previous E9.17 and E9.18 solver tables stay in the [input archive](../../E918/buck/). Only E9.19 inlet and selected EN cases were regenerated with the shared libraries.
