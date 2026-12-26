# Protected-input buck followed by an LT3042 · unfitted 256 study

**Keep issue 256 unchanged. No candidate is ready for layout or purchase.** The two stages can recover the missing outlet voltage range. Moving the sensor converter to the protected feed can also reduce R128 current, but there is very little spare current at F101. The smaller buck has only **+0.329 mA** against its output rating during the modeled launch. With the full reference current allowance that becomes **−0.401 mA**. The larger buck fails the local fit test and can exceed the 480 mA input budget under delayed current limiting.

The most useful follow-up experiment would be a loaded cold start on the **one-polymer** design, using simultaneous SET, OUTS, REF, buck switch-current and remote outlet measurements. Include a hard loss of input near maximum demand. This version avoids the worst delay of the two-polymer bank and the extremely tight current bound of the smaller buck. Its unresolved physical size, thermal, control and fault problems still preclude selection. No bench activity is authorized here.

## What changed in the calculation

The [direct branch](../direct/README.md) identifies a reference-spread problem. The [other regulator screen](../HYBRID.md) considers loading the existing low-voltage branch. Here a separate rectifier taps **R110.2 on 5V_VIN** after F101 and the existing protection and sense paths. The net carries protected battery voltage despite its name. A high-voltage buck precharges an isolated intermediate reservoir when local logic power rises. The existing sensor permission and discharge sequence still controls a separate series regulator. Preserve C1402 and C1408 on +5V, R1408 supplied by +5V, U501 and the downstream outlet hardware. No board data, firmware or test fixture has been changed.

The margins below combine a common precision stage with three storage options. Values are model conditions, with positive spare inside the respective screen. Negative results remain in the replay.

|Screen|LM5168P + two existing 47 µF|LM5168P without C1405|LM5165 + ceramics only|
|---|---:|---:|---:|
|New local 10 µF ceramics replacing C1406/7|1|1|2|
|Installed upper output storage incl C502, µF|177.638|96.986|31.9332|
|Modeled buck launch demand, mA|218.080|218.080|149.671|
|Spare against 300 or 150 mA output, mA|+81.920|+81.920|+0.329|
|Worst steady cycle / sliding 1 µs high-side means across loaded 8.8–16 V cases, mA|180.57 / 221.71|180.57 / 221.71|122.32 / 156.94|
|Outlet spare after 9 ms charging plus 1 ms allowance, 0.3 V clamp trial, mV|−6.706|+15.878|+15.392|
|Fresh 79 mA spare at 10 kHz, low ceramic bound, mA|+1.718|−1.355|−6.704|
|Fresh 79 mA spare at 25 kHz, same bound, mA|+3.150|+3.150|+3.150|
|Net additional placements per board|25|24|24|
|Added component estimate per board at one 25-board intake, USD|16.73|16.35|19.63|
|Same estimate with two lots pooled, USD|10.17|9.86|11.67|

The [transfer and launch model](TRANSFER.md) explains the 1 mV settling diagnostic, retained 5 mV reserve, current debit, clamp cases and independent electrical step tests. The [input and sequencing study](INPUT.md) includes warning coupling, timing, heat, high-line, low-line and adverse interruption controls. The [physical and purchasing notes](IMPLEMENTATION.md) identify the exact parts, packing assumptions and remaining evidence.

## Replay

From the issue 256 qualification directory, the normal and extended Python checks are separate from the optional dynamic calculation.

```sh
python3 -B experiments/cascade/review.py
python3 -B experiments/cascade/review.py --full
python3 -B experiments/cascade/response.py
```

The first two need only Python 3 with assertions enabled. They verify the pinned issue inputs, local catalog snapshot, calculated tables and the dynamic replay digest. The extended run independently integrates the switch-pulse windows, refines the gate and clamp models and checks the input-power solution. There are **4,604 static and event records** across 42 tables, including summaries of **18,240 switching trials**. The third command compiles [response.cpp](response.cpp) in a temporary directory using a C++17 compiler named `c++`. It independently recomputes **5,400 cases** and repeats the limiting 75 twice at finer resolution. The checks take approximately 3, 5 and 19 CPU seconds respectively on the development machine. They need neither a network connection nor access to an assembled product. When testing a standalone study copy, append `--root /path/to/qualification/E920` to each command. Both scripts default to comparing the records in place. The maintainer-only `--write` mode regenerates study outputs and changes no qualification disposition.

This study cannot satisfy the [installed startup receipt](../../inspection/LAUNCH.md). The current signatures, linear feedback relationship, energy storage, launch markers and switching nodes would change. Retain all 16 blocked gates. Any future experiment requires separate traceable hardware, signed measurement uncertainty, revised test-point bindings and an independently reviewed equivalent or tighter acceptance procedure.
