# Reproduce the crank review

Use the [follow-up archives at 9cb5afe](../ASC-R2D-U121-E4-native/base-logger/base-3-follow-up/README.md). Verify their outer and extracted SHA256SUMS first. Set REVIEW to the absolute path of this peer review. Unpack verification.zip into a fresh working directory. Run the following from that directory with Python 3, NumPy and ngspice. The peer replay used ngspice 44.2 via its shared library. The scripts use the normal batch CLI.

```sh
export NGSPICE="$(command -v ngspice)"
python3 events.py events-peer.csv
python3 "$REVIEW/return_sweep.py" > return-peer.csv
python3 "$REVIEW/boot_load.py" > demand-peer.csv
python3 "$REVIEW/late_stop.py" > late-peer.csv
```

- Compare the original events to trials/dynamic-events.csv from power-trials.zip. The additional rows are independent synthetic tests. The scripts emit observations, including negative controls. Read the verdicts in the CSVs.
- [return_sweep.py](return_sweep.py) keeps the issued component and current models. Battery starts at 12 V. At 115 ms it ramps down to 6.5 V in 1 ms. Recovery starts at 235 ms. Direct and slow return times are 1 and 100 ms. The staged recoveries go to 8.260 or 11 V in 1 ms, dwell for 80 ms, then reach 12 V in 1 ms. Ignition remains at 12 V except in key_shed, which drops it until the battery is restored. The last 30 ms of the 150 ms final plateau must have enable high and the modeled rail within 4.90–5.10 V. A clean result also requires valid initial operation, disabled status at the bottom, one edge into the dip and one on return. The gate is at the converter only. The end window is too short to attest MCU boot or media behavior.
- [boot_load.py](boot_load.py) changes only the submitted Bload demand coefficient during the staged return. Initial and final demand are 0.99 A. The original charge and discharge model is retained. These currents are sensitivity values, not measured loads.
- [late_stop.py](late_stop.py) repeats the two 8.317 V restart-memory cases at 5, 2.5 and 1.25 µs integration steps. The additional dwell parameter is 40 or 160 ms, corresponding to a total programmed approach-plus-plateau interval of 120 or 240 ms. The final hold window remains 30 ms.

## Check the FA24 analyzer

From a separate extraction of H2-service-station.zip, the first command below should exit 1 on the original analyzer because it overlooks the injected 3V3 drop. It must also reject a separate bad 5 V trace. Apply the patch only to a disposable copy or the working station source under base-3-follow-up/station, where the two source files match. The original package and design branch are unchanged.

```sh
python3 "$REVIEW/test_reducer_gap.py" .
git apply --check "$REVIEW/rail-check.patch"
git apply "$REVIEW/rail-check.patch"
python3 "$REVIEW/test_reducer_gap.py" .
for suite in tools/test_*.py
do
  python3 "$suite" || exit 1
done
```

Supply the new positive field `rail3v3_uncertainty_V` in the capture settings using the actual measurement chain. The valid synthetic trace passes and both faults are rejected after the patch. Four extra tests cover an on-state hold fault, a recovered dropout, uncertainty at both limits and omitted uncertainty. Before issuing a new package, synchronize source and ZIP, update the settings instructions, rebuild the checksums and rerun tests. The patch does not change hardware or firmware.
