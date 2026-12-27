# E9.21 power decisions · first article and both lots HOLD

**Keep the fitted power paths as the reference for diagnosis. Do not order them as a validated solution.** The [native changes](../sourcing/DECISIONS.md) leave U121, U151, U801, U1401, U152 and U806 electrically intact. The [native delta](../design/effect.py) checks connectivity, changed copper and fills. C177 and D101 retain the same electrical construction in new packing. Model results below are conditional on the original terminal and return bounds. They do not certify a changed supplier, dielectric, copper process or enclosure.

The decision depends on the **joint** limits in [ELECTRICAL.md](../../../reviews/B3-E9/1eaaa67/ELECTRICAL.md). Keep the modeled failures even when field occurrence is unknown. No trial frequency is a reliability estimate. See [discriminating measurements](MEASURE.md) for owners, probes, uncertainty and pass criteria. The numbers here are offline evidence.

## 5 V and 3.3 V

[Independent rail readback](rails-HOLD.csv) separates 1,320 primary cases, 192 equal-charge waveforms and 80 fitted CT cases across the two retained width models. [Reader](rails.py) selects from the original histories by the installed conditions, checks the 10 mA injection, and recalculates current and winding margins. [Source equations and guards](../../E920/buck/README.md) insert that uncertainty once into physical demand. The extra current in the inclusive result is the divider. Keep the measurement channels separate.

| Conditional maximum | Observed | Ceiling | Spare |
|---|---:|---:|---:|
| Absolute R128 | 918.192 mA | 930 mA | 11.808 mA |
| Inclusive and SD peak | 918.585 mA | 930 mA | 11.415 mA |
| Complete cycle | 875.166 mA | 930 mA | 54.834 mA |
| Write only | 902.490 mA | 930 mA | 27.510 mA |
| L121 | 1,150.202 mA | 1,250 mA | 99.798 mA |

P/A/S/T have 4.674 mV remaining against 4.9005–5.0995 V, off time 144.669 ns, X 3.288 mV above 4.87 V and Y 21.614 mV above 4.70 V under the modeled demand. Preserve [low line, prebias, sequencing and CT boundaries](../../E920/buck/issued-HOLD.md). The 22 mΩ retired control still reaches 932.815 mA despite a passing 917.171 mA write. Forced sharp and concentrated fronts reach 950.369 mA. Keep the slower 3800/4600 coefficient groups, paired charger trial and faster challenges separate. Do not infer a production charging profile from the average current.

The U151 readback independently recomputes six local extrema and the extra pickup from the stored AC and step witnesses spanning 4,264 frequency cases and 8,688 loaded steps. Phase and gain minima are 51.741° and 7.482 dB against 45° and 6 dB. Guarded low and high reserves are 2.180 and 2.088 mV **after** 5 mV. [Redistribution](../../E920/auxiliary/remote-partition-HOLD.csv) narrows these to 1.751/1.581 mV. The severe control fails both. The [original 5.725 dB failure](../../E920/auxiliary/README.md) stays adverse.

- The [two-shunt lifetime cases](../../E920/auxiliary/shutdown-HOLD.csv) peak at 56.422 mV at 4.2 ms on logic, 283.237 mV including rebound and 78.540 mV at 140 ms on the socket. The 80 ms restart challenge fails 0.10 V by 77.228 mV. The 150 ms lookup leaves only 5.059 mV on logic. Always verify actual U151 enable, SS reset and remote pads independently. The firmware's 150 ms socket-off period cannot by itself enforce the hardware restart.
- Keep C127/C128 [CGA6M1X7S1A336M200AC](../../E920/buck/README.md), 16.5/39.6/97.02 µF combined and the wider controls. C140/C1401, C151/C175 and C408/C411 each have their own biased limits. No proof transfers between banks.
- The [Taiyo Yuden replay](../../E920/experiments/BIAS.md) checks 133 model inputs and 1,729 complex AC results. Reintegrating C(V) with endpoint weights at eight biases yields maximum Q/V of 154.147 µF and differential peak 176.155 µF for the reference. The 1.56 upper pressure reaches 233.392 µF, 1.608 µF below 235, and 852.724 mA in the separate 1.5 ms ramp calculation. Two 47 µF upgrades push it to 1,023.747 mA.
- **Installed floors are unproven and the screened response fails.** At −40 °C, 1 kHz and 3.46 V, 90% tolerance retention, 90% life, favorable C801 and 95% small-part bias, the bank estimates are 43.089/32.114/10.816 µF versus 53/38/12. [Inverse limits](storage-limits-HOLD.csv) require each equal 22 µF bulk site to deliver 16.340/16.914/14.743 µF after temperature and bias, before those two 90% factors. The respective minimum installed averages in the same scenario are 13.235/13.701/11.942 µF. Use actual distributed values, ESR and uncertainty for acceptance. One nominal or zero-bias measurement cannot qualify this population.
- The [wider 22 µF model and count search](../../E920/experiments/TEN.md) needs up to 2.80 mm against 2.70 mm and the 85% history search exceeds the total ceiling. [Mixed 10 µF](../../E920/experiments/ten-mesh/README.md) increases the upper charge and fails transfer. [Layout D](../../E920/experiments/KEMET.md) has just 69 nF host reserve under one aging convention. Its 12.562524 µF case still exceeds the U801 limits by 11.436 mA and 3.654 mV. Neither is suitable for a blind substitution.

## Socket current and isolation

[Separate socket supply](BRANCH.md) reduces the modeled recharge peak but fails other requirements. The shared warning reference has no fixed gain window in the release and cutoff stresses. The alternative divider misses the 20 µA logic reserve. The compact capacitor set uses the entire charge allowance in one model and fails a separate retention pressure. Keep the present PCB on hold.

[180 switched histories](socket-HOLD.csv) expose the effect of a processor load release with the card still drawing 183.67 mA. In each case integrate feed minus card demand independently and compare against C ΔV of the storage state. The largest discrepancy stays below 0.001 nC. All 24 fitted, floor-qualified cases repeat the prior 261.883–279.235 mA range. Six exceed 50 mV, worst 54.263 mV. First overcurrent comes as early as 0.975 µs. The installed [TPS22917](https://www.ti.com/lit/ds/symlink/tps22917.pdf) continuous rating of 2 A does not protect rail regulation or pre-cut headroom. Preserve **244 mA feed, 50 mV positive delivery and 300 mV absolute mismatch** separately. Keep the historical current-times-206.5 mΩ screen too.

The 230 and 227.93 mA terms are grouped consumption allocations at C201 and C204 in the [load generator](../../E920/auxiliary/experiment.py). They have no separately enforceable enable times. Each release alone clears the room-temperature check. Both together at 15 µs separation still give 245.802/247.083 mA at the specified phase. The slower controller with 3.12 µF extra misses all eight ±25 µs tests. Do not promise a software delay solution. The maximum internal storage slope with 183.67 mA held is (244 − 183.67)/C in mV/µs, just 1.734 at 34.788 µF. [Endpoint inequality](../../E920/experiments/ten-mesh/TRANSFER.md) also accounts for changing interconnect voltage.

| Counterproposal | Result and decision |
|---|---|
| Add resistance or damping | [Routed study](../../E920/experiments/ten-mesh/WINDOW.md) cannot cover RON spread, storage, load release and opening together. The 8.00–8.16 µF fall fixture cannot qualify ≥12 µF installed. |
| Reduce RON and insert an ideal limiter | At 34.788 µF, 20 mΩ alone gives 387.676 mA. An instantaneous 240 mA cap leaves 1.372 mV delivery spare at 20 mΩ but misses by 2.381 mV at 40 mΩ. At 218 mA even 20 mΩ misses by 13.368 mV. The ideal 234 mA cap misses delivery 18 times in the 24 fitted histories. |
| [TPS2553-Q1, §8.5.1](https://www.ti.com/lit/ds/symlink/tps2553-q1.pdf) | The guarantee equations give 125.880–127.119 kΩ for 183.67–244 mA before resistor error. No ±1% solution. Even the best lower guaranteed limit gives 185.507 mA. Its idealized zero-delay model reaches 113.441 mV. A typical short response cannot guarantee control before 0.975 µs. The test grants no startup, discharge or reverse credit. |
| Active sink | [All 44 finite-drive cases](../../E920/experiments/current-sink/README.md) fail. Rate and current cannot be set from an ideal response. |

## U1401 and the common inlet

[28 starts](launch-HOLD.csv) include drained and 0.35 V retained output, disabled prehistory, an alternative internal initialization, two extracted input paths and early diagnostic off/on. The injected 75 mA load at 77.5 µs is a deliberate external-load fault. U501 must prevent it. The stress does not replace the [actual launch and outlet tests](../inspection/LAUNCH.md).

Feed into U1401 minus both signed bypass currents and any separately modeled terminal capacitance reconstructs chip demand. Cross-check against Vmon, integrate storage independently and check the sliding maximum with a second trapezoid evaluation. [The earlier no-burst nominal](../../E920/experiments/pulse/README.md) takes 644.106 mA in one internal cycle and 535.969 nC in 1 µs, missing the two 480 ceilings by 164.106 mA and 55.969 nC. Even the retained case without the early fault reaches 596.074 nC. With it, 596.598 nC. Triggering only on L1 can merge or split cycles. Instrument both terminals.

The 18 complete records include an unverified 100 pF terminal sensitivity and alternate initialization. Eight stop at a solver discontinuity and two stall. No useful bound comes from an incomplete record. Keep the zero-terminal cases, the disabled-state controls and the contrasting [prehistory](../../E920/experiments/sensor/README.md). A favorable starting state cannot be commanded at the die. Maximum storage discrepancy in the complete set is 0.940 nC rounded up, far below the adverse deficits.

**Reject output precharge as a cure.** [Twelve separate challenges](prebias-HOLD.csv) ask whether charging the output before enabling U1401 avoids the surge. Use ideal initial states at 3.70, 4.20, 4.60, 4.84 and 5.00 V with settled external feedback. Do not count the energy needed for precharge against these tests. The hot route uses the normal 2.07 mA load rising to 85 mA above 3.95 V. The fine route holds 2.07 mA. Both include divider current and the unverified 100 pF pin sensitivity. The normal 5 V run stalls. Two extra hot runs with only the divider and no added terminal capacitance abort. All nine that finish the early window miss both limits. The light 5 V case still takes 987.963 mA and 858.030 nC. Across completed cases the charge reconstruction error through the input bypasses is ≤11.876 nC. Direct pin integration for the worst internal cycle agrees within 0.01 mA. These runs screen the first 102–110 µs only. The [TI soft-start description](https://www.ti.com/lit/ds/symlink/tps63070.pdf#page=12) gives a typical 1 A current limit below power good, with no assured ceiling at 480 mA. Actual switch waveforms, shutdown isolation, prebias history and outlet regulation still require evidence. Do not populate a precharge path.

[44 signed shunt integrations](shunt-HOLD.csv) compare stored charge differences downstream of R128 against physical shunt current less the independent demand. Both widths, two timesteps and eight new source traces give at most 700.665 mA on the new pulses. Worst charge residual over all runs is below 0.000001 µC. A sustained 600 mA control reaches 940.442 mA. **Do not use the shunt result to approve U1401.** Forcing a sampled current into the reduced high-frequency network produces nonconverged VIN excursions from 0.66 to 9.76 V. It tests charge conservation, not a validated pin-voltage envelope. The [cascade study](../../E920/experiments/cascade/README.md) has no complete 4.905–5.095 V outlet proof. Delaying the CPU already separates the launches and cannot limit a switching pulse inside U1401.

[58 source histories](inlet-HOLD.csv) use [the paired harness model](../../E920/case/SOURCE.md). At 0.70 A and 120 µF display, 12.6→12.2→12.6 V with 20 µs edges keeps RAW in range. F101/F1101/F1 margins in the full hot case are **−237.801/−111.034/−163.685 mA**. In the fast delayed case F1101 loses 352.320 mA. Simultaneous sum peaks at about 1.954 A in the full hot case. The 1 ms controls all pass. Across additional 47/470 µF and 0.75 A challenges the independent minima become −241.194/−406.310/−213.967 mA and F1101 hot RMS misses by 15.132 mA. These are separate witnesses.

Subtract 10 mA for each required comparison to the original 0.800/0.900/1.800 A peaks and 0.600/0.750 A hot RMS. Sum synchronized branches first. Integrate each linearly interpolated interval for RMS and I²t over the last complete cycle. The [capacity bound](inlet-limits-HOLD.csv) uses the available 190 mA on the display branch at 0.70 A. A full 0.4 V change on 120 µF requires 48 µC, at least 252.63 µs at constant current before combined-path limits. The actual reservoir need not move by the full source step. The fast path brackets F1101 at −0.515/+0.153 mA for 244/245 µs edges. Neither result sets a vehicle slew limit. Keep [repeated duty and thermal tests](../../E920/case/SOURCE.md) separate. A cold-start soft ramp or uprated fuse cannot close live recovery.

## U152 transfer on lost and restored power

[Signed charge identities](reverse-history-HOLD.csv) preserve 152 interruption and 213 prebias histories. For each bank independently balance depletion plus incoming charge less outgoing charge and demand, including signed inductor delivery on X. Y drops under 2.738 V eleven times and under the 35 mV guarded floor thirteen times. BIAS drops below 2.50 V in eighteen evaluated contact windows. Another eighteen [probe](../../E920/experiments/reverse/probe.hpp) histories leave aPin and aDeb at the 99 sentinel. The readback marks these missing, even when a subsequent rejoin was counted. Twenty-eight tails exceed the 1.727 µC stress reference of 100 mA for 5 µs plus 10 µs plus one 440 kHz period. That reference confers no permission to sink reverse current.

- [TPS22953](https://www.ti.com/lit/ds/symlink/tps22953.pdf) gives 2.5–5.7 V BIAS and specifies shutdown reverse leakage under particular conditions. The 11 µA check at VOUT 5 V, VIN and EN zero and −40 to 105 °C and typical 10 µs blocking response do not bound an enabled or collapsing switch. Forward ratings cannot establish reverse SOA.
- [Equivalent banks](transfer-HOLD.csv) over 150–4,202.273 µs on drop 0 give 184.849 µC reverse, 710.202 µJ from Y and 3.407/3.416 V endpoints. Direct distributed net transfer is 185.241 µC over the same interval. Ideal immediate isolation raises Y to 4.151 V and drops X to 2.388 V. A partially conductive path still transfers charge. Reclosing at 2 ms produces a 4.286 A reverse impulse in this model. Resistive equalization of precharged X into empty Y starts at 23.05 A at 211.246 mΩ before any current control. That is a [prebias challenge](rejoin-HOLD.csv).
- [Allowable bank transfer](support-HOLD.csv) follows from net Y depletion above 2.738 V plus 35 mV and any X support needed above 2.50 V. The final interval is 20.249–346.433 µC **if** BIAS must survive the entire shutdown. Bound it at every intermediate time. The exact Y energy limit is initial stored energy less the guarded final store and local load work, plus forward input work. Check the observed transfer sign and device limits independently. Equivalent and pin voltages differ, so the interval alone cannot clear an enabled reverse pulse.
- [Detector replay](detector-HOLD.csv) retains 41.501 µC on a 100 µs interruption versus 0.022 µC at 105 µs. Local loss can have no advance at all. [TPS25947](https://www.ti.com/lit/ds/symlink/tps25947.pdf) in series offers active blocking but the [recovery comparison](barrier-HOLD.csv) loses 105.801 mV to the 4.70 V floor at the upper 125 mV threshold and a 50 µs example delay, even with instantaneous 4.87 V source recovery. A 45 mΩ static-path comparison alone leaves 7.271 mV. The [minimum current-limited refill](retry-HOLD.csv) can need 5.075 ms at 253 mA other demand, even allowing the entire residual R128 budget. Reopen only with proven partial-power behavior, reverse SOA, current control, restored PG ordering and discharge. Do not install a series switch on these assumptions.

## U806 opening, clamp and rejoin

[68 time-domain tests](handover-HOLD.csv) use the routed CLK path, 47 Ω driver resistor and 150 Ω clamp. The independent 1.790 V crossing counter matches the [original trace](../../E920/experiments/clock-trace-HOLD.csv) exactly for the 20.1 MHz falling-edge witness. There are **24 rises before clamping and another at about 30.045 ns**. The 1.25 ps solution has 0.680 ns longest complete above-threshold pulse after break and 329.476 mV rebound in the threshold interval. Requiring 50 or 150 mV hysteresis leaves 25 or 16 rises respectively. Independent line-delay and integrator changes retain the later crossing.

The same test leaves +35.825 ns to the 80 ns sustained-low deadline after adverse timing errors, yet socket excursion including 10 mV error misses the zero-volt lower bound by 25.069 mV. Keep pin and receiver guards separate. Partial supply, overlapping contacts, unpowered leakage, heavier busy load, both host directions, increased coupling and charge injection are sensitivities. With a 2.5 V local rail and a still-live 3.46 V driver the headroom is −658.548 mV. That condition is outside the valid card range. At 320 kHz release with host held low, the model records no 1.790 V rise. Requesting with a live high records a rise.

[TS3USB221A-Q1](https://www.ti.com/lit/ds/symlink/ts3usb221a-q1.pdf) select timing bounds of 30/12 ns at 3.3 V ±10% and 50/23 ns at 2.5 V ±10% do not guarantee a break trajectory. An [extra delay](../../E920/experiments/split/aperture-HOLD.csv) must lie strictly between −1.9381 and +0.5701 ns at 20 MHz with opposing APB edges and 2 ns skew. Even [120 Ω extra at CLK](../../E920/experiments/clock-receive-HOLD.csv) consumes the available setup time. Waiting for a falling edge can exceed 1.7 µs in identification or stall indefinitely. Keep the hard veto. [All 900 pending-transfer cases](../../E920/interlock/race-HOLD.csv), including 250 ms busy, get zero commit credit. The analog model has no card state machine. No conclusion about a transaction follows solely from threshold crossings.

## Reproduce in a clean checkout

Use [the pinned tools](../../E920/VERIFICATION.md) with private scratch, no optimization of Python assertions, ngspice 39, NumPy and the original external models. The numerical scripts compare the issued files by default. Preserve diagnostics as outcomes. Run from E921.

~~~sh
work=$(mktemp -d)
export GR86_PULSES="$work/pulses" GR86_THREADS=4
mkdir "$GR86_PULSES"
python3 -B power/rails.py
"$CAM" -B ../E920/experiments/bias.py --simulate
"$CAM" -B power/card_current.py
"$CAM" -B power/inlet.py
python3 -B power/limits.py
"$CAM" -B power/launch.py
"$CAM" -B power/shunt.py
env -u GR86_PULSES "$CAM" -B power/prebias.py
python3 -B power/exchange.py
python3 -B power/barrier.py
"$CAM" -B power/handover.py
~~~

Keep [the CPU and GPU challenge](../../E920/experiments/overlap_draw.py) separate. It includes deliberate overloads. Reproduce 84,448 events with 52,423 meeting the original screens. Review simultaneous monitoring, C409 precharge and repeated attempts under the [A08 supplement](../experiments/OVERLAP.md). No stored result grants component or installation approval.
