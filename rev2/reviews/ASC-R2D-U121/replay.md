# U121 independent replay

Use KiCad 9.0.9, a C++17 compiler, Python 3 and ngspice. The editable ZIP contains the complete marked KiCad project, local symbols, footprints and models. The board and both edited schematic symbols contain the same part identities. All 208 files were checked against their ZIP CRC on extraction. The stored trial uses the original board outline, copper, drill coordinates and population positions. Six native files differ from E2 through component properties and revision strings.

Run these commands from this directory in the repository checkout.

```sh
work=$(mktemp -d)
unzip -q editable-PWR-E3.zip -d "$work"
kicad-cli sch export netlist --format kicadxml -o "$work/native.xml" "$work/cad/GR86_Rev1.kicad_sch"
c++ -O3 -std=c++17 controller.cpp -o "$work/u121"
python3 replay_baseline.py "$work/baseline.csv"
python3 replay_baseline.py "$work/baseline-fine.csv" --row 195 --dt-ns .625
python3 test_binding.py "$work/native.xml" RFQ/BOM.csv "$work/u121"
python3 replay.py "$work/native.xml" RFQ/BOM.csv "$work/u121" timing "$work/timing.csv.gz"
python3 replay.py "$work/native.xml" RFQ/BOM.csv "$work/u121" uvlo "$work/uvlo.csv.gz"
python3 replay.py "$work/native.xml" RFQ/BOM.csv "$work/u121" main "$work/main.csv.gz"
python3 ripple.py "$work/native.xml" RFQ/BOM.csv "$work/ripple.csv"
python3 boundary_cases.py "$work/native.xml" RFQ/BOM.csv "$work/u121" "$work/boundaries.csv"
python3 crossed_ripple.py "$work/native.xml" RFQ/BOM.csv "$work/u121" "$work/low-line-ripple.csv"
python3 passive_trials.py "$work/native.xml" RFQ/BOM.csv "$work/u121" "$work/passive-trials.csv"
```

The design commit is `d5ee9a66fed943bc9095634db462fade8ecd9d5a`. To replot trial drawings with the repo’s KiCad and PDF Python environments, run `python3 factory_review.py "$work/dfm"` after setting `KICAD_PYTHON` and `PDF_LIB`. For KiCad 10 assembly rendering, also set `ASSEMBLY_KICAD_MAJOR=10` and `ASSEMBLY_PYTHON`. The native E3 PCB matches E2 byte-for-byte after only the two BOM identities and rear revision mark are normalized. The E2 placement and datum files are reused on that basis. The geometry record gives content hashes for all six changed native files. [Native identity](evidence/native-identity.json)

The baseline applies the sealed E2 patch followed by the independent counter patch. E3 reads the component identities and values from XML, the BOM and the reviewed pad map. R121 tolerance and drift use ±(0.1% + 125 × 25 ppm). R110 uses ±(1% + 125 × 75 ppm). The winding uses ±20% L and 16.5 mΩ maximum DCR at 25°C, scaled by the temperature factors in the issued cases. The two shunt-voltage extremes and capacitor/reservoir hypotheses come from the E2 inputs. Each output row points to its original CSV line, counting the header as line 1. [Winding data](https://bourns.com/docs/Product-Datasheets/SRP1265A.pdf)

Counters report starts, first-to-last rate, shortest and longest period, programmed on-time, effective off-time and starts at zero current. For settled decisions use pre-step 5.85–6 ms, heavy or normal load 7–8 ms, unload 8.75–9 ms, and 129–130 ms for controlled reservoirs. Startup, full post-step windows and irregular firing are separate. A no-start window has no defined pulse width. The current model records whole-run peak and rejects any qualifying case at or above the 3.7 A limit. It does not emulate TI current-limit recovery.

The sag fixture falls from 16 V at 10 ms, holds through 24 ms, and restores over 1 ms. It records the 21–24 ms plateau and 38–42 ms recovery. A constant-current load tapers below 4.5 V during collapse. Below the 6 V recommended operating input, internal switching is unspecified and this sag fixture suppresses new starts. The 6.5/7.5/7.9 V failures occur above that cutoff with the output still in regulation. The FB waveform is the comparator input. Physical PG and instrument loading require the first article.

The independent waveform ZIP includes a 40 µs whole-run overview and a 5 ns or finer switching detail from 7.500–7.506 ms. Sag detail uses 22.000–22.006 ms. The 20.395 V stage test is a held outer bound from the protection circuit. [Measured traces](evidence/limiting-waveforms.zip) · [Numerical extrema](evidence/limiting-cases.csv)

The protected-input cutoff sweep is reproducible with `python3 protection.py "$work/upstream-uv.csv"`. The original 5 ns held high-line grid recorded zero frequency violations. In the same worst row the 2.5, 1.25 and 0.625 ns replays measured 996.802, 1,001.166 and 1,003.364 kHz. [Fine-step data](evidence/high-line-convergence.csv)

For a binding regression, replace both native and BOM R121 fields with the supported E2 14.7 kΩ part on a disposable copy. The row-195 rate rises above 1 MHz. Changing just the BOM should trigger a mismatch. Replacing L121 with a 47 µH winding should fail until a qualified winding model exists.
