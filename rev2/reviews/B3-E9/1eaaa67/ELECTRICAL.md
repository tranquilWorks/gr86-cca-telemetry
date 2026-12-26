# GR86 Rev 2 electrical decisions after E9.20

**Keep first-article fabrication and both production lots on hold.** Issue 257 at `1eaaa67c` retains the issue 256 circuit. All 87 inherited opens are routed. The next decision is which power paths to keep, change or measure before committing to another layout. Paths below start at `rev2/qualification/E920/`. Preserve that baseline.

## Establish what each limit protects

For each open mechanism record its source requirement, protected function, observation point and return, sign, time window, uncertainty, consequence and owner. Distinguish a component rating, a system allocation and a fixture setting. Preserve each existing limit. Document any recommended change separately with the downstream analyses it would invalidate and the decision required from the owner.

Classify the actual stimulus as supported service, bounded fault, deliberate stress or unknown. Include the car harness, powered display, media, environment and load timing. An unknown combination that can change the decision stays open. Excluding a challenge requires a guaranteed bound, a physical constraint or representative evidence with uncertainty. Counts from parameter grids give no field probabilities.

## Resolve these mechanisms first

### U801 socket feed during host unloading

The host rail rises when processor demand falls. The switch then supplies both the card and the recharging socket capacitors. The independent eight-port replay reproduced 261.883–279.235 mA in all 24 service cases meeting the three capacitance floors. Six also exceed 50 mV. The 244 mA allocation and the switch's continuous rating answer different questions.

Run the separated-release probe alongside `experiments/ten-mesh/TRANSFER.md`. At 4.84 V, 25 °C, 750 kHz, 15.404 µF and 183.67 mA card demand, separating the 230 and 227.93 mA withdrawals by 15 µs still produces 245.802 or 247.083 mA. With 570 kHz and 3.12 µF more storage, all eight 25 µs cases miss. The two modeled loads need physical identification before firmware can claim control of their timing.

Integrate feed current minus card demand and compare with the storage charge change. Bound the host slew, switch impedance and response needed before the first crossing. Select a realizable current-control or supply change, or identify the exact host and card traces needed to defend the existing path. Keep 244 mA peak, 50 mV delivery and 300 mV absolute differential separate. Preserve startup, veto, discharge and rejoin. The 8.00–8.16 µF interruption fixture cannot qualify the installed ≥12 µF socket. The finite-drive sink in `experiments/current-sink/` missed in all 44 trials.

### U1401 sensor startup and the shared vehicle feed

Reconcile the 644.106 mA cycle demand and 535.969 nC sliding microsecond in `experiments/sensor/` with the 480 mA and 480 nC allocations. Subtract signed local bypass currents at the actual pins and independently check charge conservation through R128. Compare depleted and retained starts with the diagnostic burst off and on. Select an enforceable startup sequence or a circuit that also delivers 4.905–5.095 V at every outlet. The proposed cascade remains unqualified.

In `case/SOURCE.md`, a 12.6→12.2→12.6 V source excursion with 20 µs edges keeps F1 in range but leaves −237.80, −111.03 and −163.68 mA at F101, F1101 and the combined input. Retain the passing 1 ms control. Derive the feasible recharge current from harness impedance, display demand, reservoir state and protection response. Sum synchronized traces before finding the peak. Verify true hot RMS, pulse energy, voltage drop and repeated recovery separately. A startup ramp alone leaves energized recovery unresolved.

### U152 reverse transfer and U806 clock handover

Model both current directions through enabled, partially biased and disabled states. The alternative detector in `experiments/advance/` allows 41.501 µC reverse at 100 µs despite 0.022 µC at 105 µs. Include local switching loss without a warning. Derive allowable reverse energy and rejoin conditions from both rails and the affected devices. If recognition cannot precede the loss, evaluate hardware isolation including its startup, bias and discharge behavior.

For U806, follow the complete clock handover through clamp engagement. The submitted trace has 24 rising crossings of 1.790 V during opening and another at 30.05 ns. Determine receiver sensitivity, overlap, feedthrough and the last consequential edge. Test 10 and 20 MHz, both directions, partial power, busy media and recovery. Require positive timing slack after opposing errors. Voltage crossings alone cannot establish card transactions.

## Protect the gains already demonstrated

The selected 1,592 primary records leave +11.415 mA at R128, +99.798 mA winding and +4.674 mV at P/A/S/T. Retain 930 mA inclusive, the single 10 mA allowance and 1.25 A winding. Report physical peak, corrected demand, cycle and write windows independently. Keep the 22 mΩ adverse control. Treat paired charger and forced short ramps as separate experiments. Check real prebias, C409 charge, leakage and repeated attempts.

U151 selected extrema give 51.741° phase and 7.482 dB gain. Guarded load margins are only +2.180/+2.088 mV. Require ≥45°, ≥6 dB and the 5 mV reserve. Verify differential capacitance, ESR and integrated startup charge across bias, temperature, age and placement. Retain ≥53/38 µF local/remote and ≤235 µF equivalent startup charge. Preserve logic and socket discharge, GNSS retention, thermal limits and the independent five-second BLE and durable-sync deadlines.

## Finish with a decision

Start with one failure and one passing control. Predict the change in a measurable quantity before changing the design. Test the proposed remedy against the opposite disturbance, coupled loads and an independent calculation. Refine near a crossing until numerical error is small relative to the decision. Stop expanding the grid when an unknown physical parameter dominates. Record the parameter, switching condition, required accuracy and threshold that would change the decision. Continue independent work.

Promote only a selected circuit into editable sources. Recheck routing, extraction, return paths, component availability, cost, thermal paths and affected regressions on the same revision. Report signed worst margins and unresolved items by mechanism. If hardware evidence is indispensable, propose the smallest discriminating test with channel references, bandwidth, timing, uncertainty and pass criteria. Identify whether it needs a component fixture or a deliberately instrumented prototype. Keep physical work, supplier engagement and manufacturing release subject to separate authorization.
