# Upper socket feed during host load release

**Engineering hold.** Keep the [D board and its gates](../d-mesh/README.md) unchanged. This supplement retains the original paired controls and varies one or more conditions explicitly. It tests a host unload while U801 is still conducting. The subsequent card-origin opening has a separate 300 mV check. A larger socket capacitance can improve that check and worsen this earlier transient.

## Signed witnesses

The [instrumented replay](witnesses-HOLD.csv) repeats all 60 command strings from the D [feed records](../d-mesh/feed-HOLD.csv). During a 1.25 ms high-demand pulse the host carries the increased processor load and the card draws 183.67 mA. Time zero is the **end** of the falling processor demand. Keep U801 on. The instrument observes the signed difference between the C801.1 supply point and J801.4 relative to J801.6, and sums the forward currents headed toward C803 and C817. It interpolates each crossing linearly between consecutive solver states, including both sides of switching events. The signed 50 mV and 244 mA comparisons use the same intervals as the original peaks.

The [matched charge sweep](branch-HOLD.csv) changes socket capacitance on one history at a time. The rows below all use V11960_loss at 4.55 V regulator input, 570 kHz, 8.16 µH, the 0.05 cycle offset and 1.01× step with 90 ns release. The silicon and copper use the hot pressure and the installed lower caps use the conservative aging treatment with independently crossed −40 °C, 560 kHz package loss, halved ESR and 2.25 nH additional lead inductance per leg. This is a deliberately mixed stress. It is not a same-temperature claim.

| Socket µF | Peak mA | Peak mV | Greater than +244 mA | Greater than +50 mV |
|---:|---:|---:|---|---|
| 8.000 | 237.741 | 49.97618 | None | None |
| 8.160 | 238.478 | 50.12940 | None | +2.611 to +4.168 µs |
| 12.562524 | 255.436 | 53.65441 | +2.151 to +8.667 µs | +1.726 to +10.129 µs |

At the installed lower assignment the peak current occurs at +4.35825 µs. The difference peaks at +4.30825 µs, where the host is at 3.339567 V and the card at 3.285913 V. At that instant the assumed 206.5 mΩ path accounts for 52.746 mV. The remaining 0.909 mV includes the modeled copper and dynamic terms. Both excursions are positive. The current limit is exceeded for 6.517 µs and the voltage precondition for 8.403 µs. The pressure remains with 5 and 2.5 ns time steps, within 0.0001 mA and 0.0001 mV of the 10 ns peaks.

The charge check is independent of multiplying an assumed switch resistance by the current. From just before the host release, evaluate ΔQ = C803 Δv803 + C817 Δv817 on the internal capacitor states. Integrate the switch current minus 183.67 mA by trapezoids independently. At +9.9964 µs the caps have taken up 0.595700 µC. At the end of the approximately 50 µs interval the two methods give 1.090035 µC, agreeing within 1 pC. The peak additional current is +71.766 mA. For 12.562524 µF the corresponding capacitance-weighted rate is +5.713 mV/µs. A 244 mA ceiling allows **60.330 mA**, about **4.802 mV/µs** at this capacitance before uncertainties. The 50 mV limit and dynamic voltage terms can constrain it further.

## Sizing

The [part-count scan](bounds-HOLD.csv) enumerates 2,002 local, 792 remote and 21 socket combinations. It allows unfilled sites and these candidate parts.

| Code | KEMET part | Nominal µF | Low estimate µF |
|---|---|---:|---:|
| TEN | C1210C106J3RACAUTO | 10 | 6.26392 |
| FLEX | C1210X106J3RACAUTO | 10 | 6.11332 |
| D47 | C1210C475J5RACAUTO | 4.7 | 3.14166 |
| B33 | C1210C335K5RACAUTO | 3.3 | 2.08173 |
| D22 | C1210C225K5RACAUTO | 2.2 | 1.38860 |

This is a numerical eligibility screen. Values use the [K](../k-model-HOLD.csv), [B](../b-model-HOLD.csv) and [D](../d-model-HOLD.csv) model rows. Take the lowest zero-bias 25 °C value through 100 kHz, rated X7R temperature factor 0.85, separate voltage and small AC penalties, then 0.95 production tolerance for J or 0.90 for K. At 3% loss per decade through 87,660 h grant the 10 µF parts a 48 h reference and the trims a 1,000 h reference. The latter is an optimistic comparison where family qualification is pending. Smaller bypass terms retain 0.85 age, adding 0.03468, 2.21952 and 0.03468 µF respectively to the three banks. Require at least 53, 38 and 12 µF. Keep 1.56 times printed values for maximum charge, with 11.872 µF plus 1.608 µF other direct storage, and 0.468 µF additional switched storage. Retain 235 µF as the high direct stress tested upstream and 34.788 µF for the socket including media. Initial eligibility of the board alone does not qualify unaccounted card capacitance.

The [six surviving count assignments](roster-HOLD.csv) all retain the same remote population. The local group may substitute one FLEX for a TEN. The socket can substitute one or two FLEX units. The 2.2 µF choice leaves 69.39 nF under the ten-year remote comparison. Even substituting only one remote TEN by FLEX consumes 150.60 nF. The 3.3 µF pair leaves less than 38 µF with these aging and temperature assumptions.


## Position and total value

The [378 seat calculations](seats-HOLD.csv) apply V11960_loss on D. Move the local 4.7 µF part among nine pads, the host 4.7 µF among seven, and the 2.2 µF among six remaining pads. Keep small bypass at C155 and C201. Each moved part carries its 560 kHz ESR, inductance, and differential capacitance. The electrode matrix, switch resistance, DC load, controller and voltage probes remain unchanged.

The 54 assignments preserving the C216 land give a best peak of 255.43558 mA and a best drop of 53.654296 mV by putting the local 4.7 µF unit at C155. This is a modeled change smaller than practical measurement resolution. The best of all 378 gives 255.302390 mA and 53.631307 mV with D47 at C179 and C204 and D22 at C801. That arrangement would require new land verification and extraction. **None passes** either screen. Reassigning values among unchanged sheet coordinates does not model new land geometry.

With the rest of D fixed, the 38 µF floor requires C216 ≥1.319213 µF differential. Its own upper allowance is 3.432 µF. At this value the sweep reaches 253.34985 mA and 53.22042 mV. The 235 µF direct comparison leaves 0.624 µF above the original 234.376 µF. Even allocating the entire difference to C216 permits a 2.6 µF nominal replacement at most, or 4.056 µF under the high-charge multiplier. This is a generous feasibility bound. It grants the proposed site its maximum while holding every other site at its low value. Putting 3.3 µF nominal at C216 without any other change would take the direct bank to 236.092 µF.


The [direct value controls](limits-HOLD.csv) at 4.056 µF still give 252.735 mA and 53.0928 mV. At constant ESR and inductance, C216 alone would need between 14.0 and 14.5 µF effective for the current test on that one trace. Even then the voltage precondition would fail. It takes between 23.9 and 24.0 µF to cross the 50 mV screen. Those last two samples give 50.01026 and 49.99816 mV. Conversely, with C216 held at the D lower value, 8.02 µF on the socket clears that voltage screen and 8.03 misses. Current passes at 9.42 and fails at 9.43 µF. The installed minimum is 12 µF. These are brackets between sampled points. They do not establish monotonicity under changed controller, loss, route or load timing.

The [FLEX checks](flex-HOLD.csv) cross the eight possible single local substitutions plus unchanged local against four socket populations. They also retain five isolated remote failures. Use the 0.70 nH FLEX package and its own halved −40 °C, 560 kHz resistance. The most favorable compliant result retains the original local and remote groups and uses FLEX at both C803 and C817. It still reaches 254.417 mA and 53.443 mV. The count scan, position scan and FLEX runs address separate questions. The latter two cover the indicated assignments alone. Additional mixed families, route changes and combined permutations require their own simulations.

## Fixture sensitivity

In the original feed table, 8.16 µF runs at 99% and 110 ns. The [crossed fixture](fixture-HOLD.csv) tries all four controllers at 8.00 and 8.16 µF, 99% and 101% amplitude, 90, 100 and 110 ns release, and two impedance settings. The crossed setting halves the modeled ESR, removes the 0.5 mΩ allowance and adds 2.25 nH to package inductance instead of 0.5 nH. Keep the original current, slope and timing limits.

All 48 primary 8.00 µF tests clear the voltage precondition, with only 11.79 µV left in the worst case. At 8.16 µF **all 24 of the 101% cases exceed 50 mV**. All 24 of the 99% cases remain inside. V11965_loss reaches 50.139791 mV at 110 ns release and exceeds 50 mV from +2.619 to +4.114 µs. All 96 stay below 244 mA. The additional eight runs use V11960 and V11965 at 101% and 90 ns, 5 and 2.5 ns maximum time steps, and crossed losses. They retain the same classifications.

[Matched 5 ns controls](siblings-HOLD.csv) repeat every 90 ns, 101% trial against the three distinct extracted 18-terminal layouts. Each geometry uses its own lower storage and its own losses. The maximum signed opening preparation differences in mV are shown below. Each column includes the same four controller cases.

| Alternative | Base 8.00 | Base 8.16 | Crossed 8.00 | Crossed 8.16 |
|---|---:|---:|---:|---:|
| [B](../b-mesh/README.md) | 49.81665 | 49.95988 | 49.88172 | 50.02826 |
| [C](../c-mesh/README.md) | 49.81235 | 49.95542 | 49.87862 | 50.02497 |
| [D](../d-mesh/README.md) | 49.92864 | 50.07362 | 49.98812 | 50.13961 |

The impedance stress and geometric approximations cannot establish a physical failure in a particular assembled unit. Their numerical excesses give a reason to retain the hold. Distinguish loss of the modeled precondition from whether the actual cut completes within 800 ns. Record host-to-card potential directly with both reference returns, through the entire high-current interval, while measuring U801 current, socket demand and card voltage. Capture the release phase with the host alone unloading and with both loads unloading. Include uncertainty in all four comparisons, including 50 mV before opening, 244 mA through U801, and 300 mV and 800 ns on isolation. A slower fixture, smaller card charge or a later measurement trigger would omit these witnesses.

## Verification

Run in E920 after verifying the three extracted alternatives. The [manifest](provenance-HOLD.csv) binds the 18-port studies, model summaries, instrumentation and result tables. The [timing code](timing.inc) and [signed probes](current.inc) attach only to the temporary copy of the existing C++ solver. The full replay compiles from the retained sources, reads the verified matrices and recomputes all 734 connected histories, including 48 independent comparisons. Each family runs in its own interpreter. Use the same exported CAM executable as the other full studies.

```sh
python3 -B experiments/d-window/verify.py
"$CAM" -B experiments/d-window/verify.py --full --jobs 2
```

