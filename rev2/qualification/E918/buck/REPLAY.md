# E9.18 · reproducibility and numerical investigation

The [E9.17 archive](../../E917/VERIFICATION.md) is unchanged. Its 24 inlet rows reproduce byte for byte under ngspice 39. Fresh library runs reproduce the independent review's **25 field discrepancies** at the original absolute and relative tolerance of 1e−7, including **−43.71289 mV** at row 16 turnoff. Preserve this strict disagreement. The E9.18 inlet's original 24 stimuli yield 41 field discrepancies, including **+94.61387 mV** on that same event. Both populations preserve start/stop counts and edge order. No recorded margin changes sign. Each shared build produced byte-identical tables and trace extracts to the other shared build on these decks.

## Case 16, ignition cycle

[All mismatches](solver-deltas-HOLD.csv) · [Sample times and interpolated voltages](key16-HOLD.csv) · [E9.17 traces, 39](replay39-trace-HOLD.csv) and [44.2](replay44-trace-HOLD.csv) · [E9.18 traces, 39](inlet-trace-HOLD.csv) and [44.2](inlet44-trace-HOLD.csv)

The legacy sample is local VIN when the simulated switch first reports its low state. Separately bracket the closest descending 1.10 V EN crossing and linearly interpolate all signals. Use 1.25 V for ascending edges. The state change alters the load, which then alters VIN. In E9.17 at 500 ns under v39 the switch reports low with EN still 1.21034 V, 229.4 ns before the interpolated crossing. In E9.18 the v44.2 coarse trial reports 1.21427 V, 224 ns early. Interpolation alone cannot undo the changed load history.

| Maximum step | E9.17 v39 | E9.17 v44.2 | E9.18 v39 | E9.18 v44.2 |
|---|---:|---:|---:|---:|
| 500 ns | 4.120557 | 4.076632 | 3.202155 | 3.297074 |
| 125 ns | 4.068712 | 4.075622 | 3.200181 | 3.200874 |
| 31.25 ns | 4.068910 | 4.068040 | 3.191391 | 3.190650 |
| 15.625 ns | 4.068758 | 4.068828 | 3.190909 | 3.192082 |
| 7.8125 ns | 4.068964 | 4.069465 | 3.190781 | 3.192223 |

Values are VIN in V at interpolated EN. The two finest cases retain the entire 69 ms integration, saving data from 63.95 ms. These release-only windows each have one falling edge. The final cross-solver gaps are 0.502 mV and 1.442 mV. Convergence is nonmonotonic. The electrical switch proxy extends below the controller's specified 3.5 V operating floor in the new case. Internal bias collapse and power loss must be observed independently. Use the pinned model for strict regression. Do not infer a physical cutoff or adopt an enlarged universal voltage tolerance.

## Reproduce

From this directory, use CPython 3.11.2, g++ 12.2.0 with the flags in [run_switched.py](run_switched.py), and ngspice 39 on Linux x86-64. Set NGSPICE to the absolute path of the binary if it is outside PATH. Use a scratch volume with several GB free. No hardware connection is required.

~~~sh
export PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1
python3 -B verify.py
python3 -B verify.py --replay
~~~

The fast command checks native part, pin and numeric invariants, deliberate failures and regenerated comparisons. The replay builds 25 core tables under a temporary directory and compares bytes. Set BUCK_JOBS to choose the number of independent C++ partitions. Five and six workers gave identical switched evidence. To retain scratch output instead, run `python3 -B rebuild.py "$work"` followed by `python3 -B verify.py --compare "$work"` with an empty working directory.

Library and long refinement runs are separate. The once-per-deck [adapter](shared.py) uses the shared library command interface. It omits only the batch quit command to avoid detaching the library during source. Set NGSPICE_SHARED to a trusted absolute library path. On a system using a separately extracted matching Linux runtime set NGSPICE_RUNTIME to its x86-64 library directory containing the dynamic loader, libc, libm, libgcc, libstdc++ and OpenMP. Otherwise leave it unset. The tested shared builds warned that spinit was absent. All used models are supplied in the decks.

~~~sh
work="$(mktemp -d)"
python3 -B shared.py --version
python3 -B shared_replay.py "$work" "$work" 44.2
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

The [E912 inlet prefix](../../E912/checks/protection/12V-6.3n-60u-fast-1.0us.cir) is SHA-checked. The [D101 model](../../E912/tools/d101.py) retains cold and reject controls. The replay runs the historical builder directly. The later row 24 and 25 resolutions are extensions outside the original comparison set.
