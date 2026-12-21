# Live F1 and display envelope · HOLD

**A qualifying F1 voltage range and the U121 slew test can both be met while all three input current peaks fail.** The actual logger and display need synchronized measurements of voltage, branch currents, common current and remote demand. Preserve the [earlier requirements](../../E912/REVISION.md), [input and limiter trials](../buck/MITIGATION.md), [pointwise checks](../buck/INPUT.md) and [thermal tests](../thermal/README.md). No circuit in this folder is a new fitted limiter. No service restriction or component change has been approved on the strength of these examples.

## What was tested

The [195 source records](feed-HOLD.csv) and [60 repeated trajectories](repeat-HOLD.csv) use the energized E9.20 branches, the selected D105 trace at 80% width plus 4 nH, the archived supply harness and a 6.02875 W main-load model plus the inlet term. A 100 mΩ and 1 µH supply drives the actual shared copper model. The remote branch includes the diode, power switch, fitted limit setting, upstream bypasses, cable, remote reservoir and demand. [Source generation](source.py) and [repeated traces](periodic.py) reuse the [protected front end](../buck/input_protected.py) and [paired display fixture](../buck/input_display.py). A model with an unbounded display limiter is retained as a response-delay stress. The normal, hot and delay cases sample different loss and storage assumptions. No result here establishes the real display capacitance, a proprietary limiter response, a vehicle transient rate or a thermal qualification.

The nominal connector window remains 12.00–16.00 V. Require local U121 ≥10 V in normal service and the prior separate dip and recovery criteria. The active calculations apply a 10 mA allowance once to each measured criterion. Raw ceilings in this test are 0.790 A peak and 0.590 A RMS for F101, 0.890 A peak and 0.740 A RMS for F1101, and 1.790 A peak for the summed trace. The aggregate is computed before taking the maximum. Keep the D101 0.700 V ceiling plus 0.020 V uncertainty and U121 rise/fall ceilings of 0.020/0.250 V/µs. Retain display 7–36 V, active control, EN range, diagnostic trip timing and all independent limits. The [arithmetic](score.py) evaluates the complete record and the final cycle separately and uses the larger RMS result. These calculations do not bound unspecified inrush, duty, rate or hot-fuse life.

### Energized supply examples

A source upstream of the harness begins at 12.6 V. Each step below holds its new value for 2 ms and returns in the same edge time, with a 2 ms final plateau. The rows use the full/hot case and a 700 mA, 120 µF display load. Peaks are simultaneous trajectory maxima, before the allowance.

| Source endpoint | Edge time | F1 range V | F101 A | F1101 A | F1 A | Max U121 rise V/µs |
| --- | ---: | --- | ---: | ---: | ---: | ---: |
| 12.2 V | 20 µs | 12.075–12.477 | 1.02780 | 1.00103 | 1.95368 | 0.012614 |
| 12.2 V | 1 ms | 12.075–12.477 | 0.56567 | 0.74947 | 1.30767 | 0.000409 |
| 16.0 V | 20 µs | 12.477–15.888 | 5.07617 | 1.33794 | 6.38930 | 0.120166 |
| 16.0 V | 4 ms | 12.477–15.888 | 0.56207 | 0.80460 | 1.35192 | 0.000866 |

A small downward disturbance followed by a fast recovery therefore matters. At the 12.2 V fast case the U121 and branch limits disagree. Verify recovery and the current into depleted inputs even when terminal power never drops out. The 16 V fast example also exceeds the diode-drop criterion. Preserve the different pulse lengths and 0.75 A demand in the prior [main-only pulse challenge](../buck/watch-protected-HOLD.csv).

* [Joint decisions](source-check-HOLD.csv) retain 108 records inside the tested limits, 72 with an in-range F1 voltage but other misses, and 15 outside the F1 voltage window. The [65 source groups](common-feed-HOLD.csv) include 36 where all three models clear their arithmetic, before unresolved model assumptions. A nonzero final-cycle voltage residual deserves attention even where the short-run numbers look good. At 470 µF, a single-cycle display endpoint residual reaches 292 mV. The 1 mV residual column is an engineering diagnostic.
* A sinusoid adds 25, 50, 100 or 250 mV peak at 100 Hz, 1 kHz, 10 kHz or 100 kHz to the 12.6 V upstream source. These are sensitivity points. At 10 kHz and 250 mV all three show display-branch peak misses. The most adverse current peaks over the three reach 0.91817 A main and 1.08965 A display. Preserve the 100 kHz and smaller-excitation controls. Check the actual source spectrum, cable resonance and depleted-state recovery over repeated operation.
* [Step refinements](source-step-HOLD.csv) cover fifteen pairs. Largest changes of F101, F1101 and aggregate peak are 0.694, 0.836 and 1.026 mA respectively. These are sampled differences. Small residuals need a separate uncertainty bound. No switched-edge bandwidth, IC behavior or parameter error can be inferred from timestep agreement alone.

### Repeated battery and remote-current phase

The [cycle trials](cycles-HOLD.csv) start with 12.6→12.2 V over 2 ms. Each subsequent 12.2→15.8→12.2 V cycle includes two 2 ms plateaus. Four cycles at 120 µF use 5 ms edges. Three cycles at 470 µF use 16 ms edges. Both fixed demand and steps from 0.50 or 0.70 A to 0.75 A are tested, including 20 and 200 µs edges. [All 20 combinations](repeat-summary-HOLD.csv) retain each of the three inlet models.

| Demand | Reservoir | Worst F1101 RMS spare after allowance |
| --- | ---: | ---: |
| 0.70 A constant | 120 µF | +35.666 mA |
| 0.75 A constant | 120 µF | −14.079 mA |
| 0.70→0.75 A for 45% starting with the positive edge | 120 µF | +11.483 mA |
| 0.70→0.75 A for 75% starting 1 ms later | 120 µF | −1.031 mA |
| 0.70→0.75 A for 70% starting one-quarter cycle later | 120 µF | +2.747 mA |
| 0.70→0.75 A for 70% starting one-quarter cycle later | 470 µF | −0.427 mA |

Percentages include the rise and fall intervals. All nine misses are F1101 RMS. The other 51 trajectories clear the numerical screen, with the tightest +2.747 mA. A [mean-square mix](duty-HOLD.csv) of separate 0.70 and 0.75 A traces suggests roughly 71% high time on this particular 5 ms edge. Repeated phased transitions expose the missing dependencies in a two-level estimate. Do not promote this number to an approved limit or average the RMS currents linearly.

## Next evidence

1. Measure both F1 terminals, both fuse currents, the sum, rail and remote voltages, and the demand waveform with common timing. Include the actual fuse burdens, selected production display, cable and connectors. Capture energizing, positive and negative steps, repeated small steps, ripple, crank, rapid key cycles and long high-demand intervals. Record transducer response and uncertainty.
2. Bound installed charge and dynamic capacitance, remote current versus supply voltage, response delays, thermal pulse limits and the measured source impedance versus frequency. Replay the fitted circuit against the acquired histories. Verify every peak and true hot RMS over the actual cycles, retaining current margin, protection windows, earliest warning, recovery, local voltage and display limits.
3. Any engineering remedy must also demonstrate its effect on both cold launch and already-powered recovery. A programmed startup ramp alone leaves the latter unspecified. If the trace or measurement uncertainty breaches the existing limits, keep the hold and rework the corresponding hardware or qualified interface before release.
