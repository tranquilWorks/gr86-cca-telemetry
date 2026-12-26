# U151 bank substitutions on the 256 reference board

**Engineering screen, HOLD.** The seven local 10 µF parts with C157 retained at 22 µF, six remote and two switched are a promising space-constrained trial. At the weakest common model point the local group has just **0.618 µF** above 53 µF. If C157 can be replaced by two 10 µF parts, the all-10 µF option buys about 3.07 µF more local margin and about 6.84 mA more fast-charge allowance. Neither is a released population.

All results use the [issued control circuit and copper matrices](../../auxiliary/README.md). New locations are grouped at existing electrical ports and independently given extra series impedance. A physical variant needs extraction at its own pads, requalification of control and load dynamics, cold and aged parts, upstream limits, isolation and thermal checks. Neither the models nor the 1.56× upper sensitivity certify guaranteed capacitance. Keep every acceptance bound even when a nominal trace looks good.

## Charge available at operating bias

The [model provenance](../BIAS.md) describes joint temperature and voltage linearizations. The [22 and 47 µF spectra](../bias-HOLD.csv) and [10 µF spectra](../ten-HOLD.csv) cover seven temperatures from −55 to +125 °C. These are frequency-domain model responses. For each rated device apply the lower initial multiplier 0.90 and then a retained fraction for life. The voltage and temperature characteristics are already in the spectra. The low-side study includes 3.00 and 3.46 V, six frequency points from 100 Hz to 100 kHz. Temperature, voltage and frequency coincide across ceramic types. The controller signs are also independently crossed.

Retain C801. The remote low-side allowance used for C801 is 0.4 or 0.8 times the [6.87760634 µF aged reference](../../auxiliary/bank-life-HOLD.csv) at ten years with a one-hour origin, separately from the main bank. Count the small bypasses as 0.1, 6.4 and 0.1 µF respectively times 0.80 × 0.85 × 0.60 × life on the lower side. The switched bypass is conservative on discharge of C806 through its diode. Its installed contribution at the socket requires an independent check. Observe 53 µF local, 38 µF remote and 12 µF switched simultaneously. Observe the independent 8 µF socket fault challenge and the upper loaded envelope as well.

The table shows signed µF **above** each minimum after 0.90 tolerance and 85% life, with the low C801 allowance. All positions use Taiyo Yuden MCAST32MSB7106KPNA01, except for the 22 µF at C157 in the mixed case. The minimum is at −55 °C, 3.46 V, 100 kHz. At that point a 10 µF contributes 6.294952 and a 22 µF contributes 9.518495 µF.

| Local, remote, socket | Local | Remote | Socket | Minimum retained life if all age together |
|---|---:|---:|---:|---:|
| 7 plus C157, 6, 2 | +0.618 | +4.740 | +0.625 | 84.021% |
| 9, 6, 2 | +3.689 | +4.740 | +0.625 | 80.795% |
| 9, 5, 2 | +3.689 | −1.555 | +0.625 | 88.922% |
| 8, 6, 2 | −2.606 | +4.740 | +0.625 | 89.395% |

The mixed layout needs each of seven 10 µF parts to contribute at least 6.2067 µF on average with C157 at 9.5185 µF. With the 10 µF parts at 6.295 µF, C157 must contribute at least 8.901 µF. Do not spend both allowances. The 53.61784 µF sum leaves only 1.152% common error, or 77.2 nF per main local element if equally debited. Combined losses must fit within the same margin. Sweep actual excitation amplitude, DC and temperature together, with the same life reference. Measure charge over the startup trajectory separately from differential impedance over the load-step spectrum. At 70% life all three groups miss for both candidates. This result governs even if the simulated rail still passes. [Mixed bounds](mixed-floors-HOLD.csv) and [10 µF bounds](ten-floors-HOLD.csv) include every joint point. [Independent allocations](lower-HOLD.csv) test 5.5, 6.0, 6.2 µF and the lower product of the separate KEMET factors.

### What the original 22 µF and 47 µF trials show

The original MCAST32MSB7226KPNA01 is a 22 µF 25 V device. The MCASL32MSB7476KPNA01 candidate is 47 µF 10 V. The proposed pair replaces only C155 and C201. A mid case uses −40 °C, 3.46 V, 1 kHz, 90% life and the 0.8 C801 factor. The aged case uses the same temperature and bias at 50 kHz, 85% life and 0.4 C801. These are direct comparisons with the same fitted R183 and C177.

| Case | Local, remote, switched µF | Lowest extra falling / rising guard, mV | Phase / gain above 45° and 6 dB |
|---|---|---:|---:|
| Original mid | 43.068, 29.368, 10.795 | +0.561 / +0.467 | −1.708° / +0.149 dB |
| Original aged | 39.924, 24.915, 10.007 | −1.670 / −1.405 | −4.525° / −0.259 dB |
| Two 47 µF mid | 55.948, 42.248, 10.795 | +3.623 / +3.538 | +7.978° / +1.919 dB |
| Two 47 µF aged | 51.966, 36.957, 10.007 | +2.260 / +2.144 | +5.723° / +1.510 dB |

These columns use the 33 selected step tests and primary complex terminal loop screen, with electronics corners applied independently. The original mid loop narrowly clears the cold-only controls. The original aged case also misses within the cold controls. Supplying a real 12 µF at the socket improves the original mid falling and rising numbers by 0.556 and 0.384 mV, and the two-47 mid case by 0.317 and 0.334 mV. Test the socket independently. The other two groups cannot compensate for its deficit.

The [step records](step-HOLD.csv) and [return ratios](returns-HOLD.csv) include each placement pair, unequal capacitance, both single replacements, contact and frequency model sensitivities, 3 V retests and COMP changes. A larger remote part helps more than increasing just C155 on the mid selected tests. Reducing R183 to 16.5 kΩ recovers phase while losing the stepped voltage limit. Increasing it to 20 kΩ exacerbates phase loss. Reducing or increasing C177 alone also leaves phase failures. None restores the charge floors.

[Required component performance](TV-HOLD.csv) solves each lower inequality for the typical value needed at the stated operating point, before the new component's tolerance and ageing. For the mid case at 10% tolerance, a single replacement per group must reach about 25.55 and 23.94 µF respectively. Replacing all sites calls for at least 16.35, 18.61 and 14.77 µF per part. Recheck every other row before selecting stock. A 33 µF label alone does not establish those values.


## Dynamics and mounting assumptions

The frequency sweep uses the issued converter linearization, inner sampling test and seven complex port equations at each frequency. Return ratio uses the feedback taps including the separate C170 path. The 22 and 47 µF comparison retains both constant series models and characteristic impedances. Interpolate log resistance and frequency times reactance separately on the log-frequency axis. Below 100 Hz freeze resistance and inverse capacitance. Shift inverse capacitance by the ageing and tolerance amount anchored at the specified reference frequency. The unshifted complex values must reproduce the table knots within 10⁻¹² Ω. The response extends from 10 Hz to 0.495 times the switching frequency. Preserve 45° phase, 6 dB gain, positive sampling margin, 135 ns on, 100 ns off, and −0.75 to +2.9 A. Crossing estimates depend on interpolation and the grid. Very narrow unmodeled resonances and the actual inner compensation require measurements.

The switched calculation retains the eight-port copper and feedback matrices, R183 19.1 kΩ, C177 1.8 nF, C178 75 pF, C170 220 pF and a 5 pF addition at each COMP or pickup node on top of the extracted trace stress. It measures all six local taps against 3.25 to 3.46 V, plus a strictly positive reserve **after** 5 mV. Keep the separate 3.00 to 3.46 V remote and card limits, 3.11605 V plus 5 mV logic holds, settling, ripple, feedback, current and clamp tests. The instrumented trajectories retain [U804B](../../interlock/tracking.py) timing signs at 3.60 and 4.25 µs reference poles, with socket minima over 3.11605 V. A row with zero electrical misses can still violate a capacitance limit or a sourcing condition.

The 10 µF studies put 2, 2, 2 and 3 units at C155, C156, C157 and C179 and 3 each at C201 and C204. The mixed study puts 3, 1, 1 and 3 at the four corresponding locations. Its third local entry is always the retained 22 µF. Additional locations cluster around existing pad groups in the model. The split AC study keeps the original member at its existing port and adds a separate lead to each other member. The switched approximation gives each occupied branch one equivalent series resistance, inductance and capacitance. The outward path penalty is then charged to the whole group wherever the count exceeds one. This tests common wiring loss. It cannot resolve the higher internal resonances, local pad bounce or distant stub geometry. The alternate distributions exercise lateral constraints on the copper.

Each element gets terminal resistance from 560 kHz, with 50 kHz as an independent sensitivity. Estimate inductance from the 2 MHz reactance after removing the ideal capacitance term determined at 100 kHz. Divide element resistance and inductance by multiplicity, then add the common branch impedances once. In the frequency solve each bank includes the small bypass in parallel at the appropriate anchor. The switched solve lumps its charge. The switched control reconstructing the original ESR/ESL vector must reproduce the original trace digest. The trials include half resistance, doubled resistance, 0 to 1 nH additional per element, 0 to 4 mΩ and 0 to 5 nH common. Separate outward paths use either 10 mΩ with 5 nH or 30 mΩ with 10 nH. These pressure values are hypotheses for additional wiring, with the existing 256 paths always present.

* [10 µF loop](ten-returns-HOLD.csv) covers 5,084 cases including the independent signs. [10 µF steps](ten-steps-HOLD.csv) covers 2,253 electrical cases including 5 ns refinement, plus [396 boundary cases](ten-sockets-HOLD.csv) from 8 to 54.632 µF and altered placement. The 9, 6, 2 case at −55 °C, 85% life and 50 kHz leaves at least +8.134° and +1.919 dB over the loop gates and +4.151 / +4.117 mV after the local voltage reserve. At 70% life the stepped result still leaves +2.503 / +2.521 mV, with the separate charge failures retained.
* [Mixed loop](mixed-returns-HOLD.csv) covers 4,204 cases. The 100 kHz anchor at −55 °C and 85% life leaves at least +6.724° and +1.570 dB. With individual outward leads the 10 mΩ / 5 nH and 30 mΩ / 10 nH cases leave +7.124° / +1.733 dB and +7.874° / +2.024 dB. Added damping may improve phase while reducing transient margin. The separate 70% age pressure clears electrical limits by as little as 0.361° and 0.322 dB but fails all three capacitance floors. [Mixed steps](mixed-steps-HOLD.csv) holds the same controller and tests the common wiring interpretation. All 1,725 mixed steps clear the tested electrical and card checks. The first 99 selected steps without added outward leads leave +4.251 / +4.113 mV. With 10 mΩ / 5 nH that becomes +3.549 / +3.152 mV, and with 30 mΩ / 10 nH it becomes +3.464 / +2.964 mV.
* [KEMET C1210C106J3RACAUTO](https://search.kemet.com/download/specsheet/C1210C106J3RACAUTO) is a separate 10 µF trial. The 5% tolerance, 0.85 thermal, 0.90215 ageing, 0.98 bias, 0.92 excitation and 0.95 frequency factors give 6.2396 µF. Use 6.2 µF as a lower stress. The last four factors are assumptions for selection. Approximate the page 2 ESR curve by 200, 30, 14, 10 and 8 mΩ at 1, 10, 25, 50 and 100 kHz and 6.3 mΩ at 385 and 560 kHz. Extrapolate to 2 Ω at 100 Hz, use 0.75 nH intrinsic and the same mounting sweep. The 9, 5, 2 case also needs C801 or the other small bypasses to deliver enough effective charge. An aged 0.4 C801 assumption fails that allocation.

## Fast charging and slow readiness

The independent [input comparison](draw-HOLD.csv) retains the [joint ramp study](../bias-ramp-HOLD.csv). [Component windows](window-HOLD.csv) also retain the original 1.56× upper bound and an extra 1.608 µF independent stress. Calculate the flat 1.50 ms envelope as 100.5 mA plus the 254.3 mA logic load and 3.46 V charging demand reflected through 80% efficiency at 4.55 V. Limit that sum to 930 mA. The resulting allowance is 268.0721875 µF, or +22.231 µF marked over the original 132 µF large direct bank, reduced to +21.200 µF with the additional 1.608 µF stress. Pre-existing 253 mA controls are separate.

| Population | Upper direct µF | Spare at 1.50 ms | Minimum rise |
|---|---:|---:|---:|
| Issued | 233.392 | +76.040 mA | 1.306 ms |
| 9, 6, 2 with extra | 263.080 | +10.946 mA | 1.472 ms |
| Mixed | 264.592 | +7.631 mA | 1.481 ms |
| Mixed with extra | 266.200 | +4.105 mA | 1.490 ms |
| Two 33 µF | 267.712 | +0.790 mA | 1.498 ms |
| Two 33 µF with extra | 269.320 | −2.736 mA | 1.507 ms |
| Two 47 µF | 311.392 | −94.983 mA | 1.742 ms |

The mixed 266.2 µF point draws 925.895 mA in this accounting. At 1.50 ms it requires efficiency at least 79.605% if input stays at 4.55 V, or input at least 4.5275 V at 80%. These are one-variable sensitivities only. Preserve the 80% and 4.55 V assumptions and the independent 4.58 V startup requirement. Test the fastest physical slope in addition to rise time.

The two switched 10 µF sites plus the other 0.468 µF upper allowance use 31.668 µF of the 34.788 µF limit. Include the card itself and every bypass in the measured total. The upper arithmetic leaves just 3.120 µF for anything outside that allocation. A 33 µF socket part exceeds the upper by itself with 1.56× applied. The historical 54.632 µF adverse remains separate.

The [startup runs](starts-HOLD.csv) add high-side conduction charge observations to the original switched model. Integrate by the trapezoid rule over each on segment, retain positive contributions separately and divide by the entire cycle. Keep inductor peak independent. A one-cycle U151 reading cannot certify R128, the startup of U121 or their combined switching peaks. The 776 runs include 128 each at 311.392 µF with nominal 10, 12 and 15 nF. Their positive cycle maxima are 0.617, 0.569 and 0.530 A. Each of these primary 128-run panels passes the controller screen. Forced no-wait 0.30 V restarts show reverse excursions and cannot justify rearming above 0.10 V. [Distributed starts](ten-start-HOLD.csv) keep the fitted C153. At 263.08 µF all 128 corner cases pass with positive cycle maximum 0.578 A and inductor peak 1.535 A. [Mixed starts](mixed-start-HOLD.csv) cover 80 cases across both upper values, cold minimum and extra common paths. All 80 clear the controller screens, with a 0.578 A maximum positive high-side average and −0.6254 to +1.5368 A inductor extrema. These are selected witnesses using 4.352 µH. The broader 263.08 µF test additionally varies the inductor and the electronics signs independently.

[The station](../../operator/clock_capture.py) retains 9.4 to 10.6 nF effective C153, 1 to 3 µA, the pre-start level below 40 mV and the actual clock and power events. The separate 14.78 ms allowance comes from the timing stack. At 12 nF nominal the scaled 1.80 ms sensitivity would buy about 18.8 mA above the 311.392 µF challenge. Its slow command at 12.72 nF takes 14.198 ms, leaving 0.582 ms before 14.78 ms. Preserving the existing 2.948 ms balance for other effects misses the [930 ms powered sensor requirement](../../buck/sensor_port.py) by 2.013 ms. At 15 nF nominal even the command alone takes 17.748 ms. Neither larger part meets the installed band. The separate direct-scaling sensitivity for two 33 µF with extra would need C153 at least 9.444 nF or a measured effective rise at least 1.507 ms. A timing change would require coordinated requalification.


## Shutdown, repeat attempts and the protected supply

The [original single-path discharge check](dump-HOLD.csv) retains the 3.827 Ω upper path, both peak currents, 13 µA residual, freewheel, pulse sharing and an adverse energy-only delay. For 311.392 + 34.788 µF and 5.3 A it reaches 0.30 V by 3.534 ms with the assumed freewheel drop. The energy-only delay gives 8.342 ms. Establish the actual freewheel and shunt handoff. An absolute 0.30 V deadline and the separate 0.10 V restart interlock both apply.

The [three-group bound](late-HOLD.csv) allows 295 µs before crediting the shunt. Use R0 = 4.70 × 1.08 / 2 + 0.122 + 0.750 = 3.410 Ω, R1 ≤ 0.190 Ω and R2 ≤ 0.227 Ω to local, remote and card respectively. Add 13.5 µA into **each** leg and 1.45 mA into the remote leg. For fixed paths during discharge the inverse conductance matrix contains the common path resistances. In the slow positive mode w, normalize w0 = 1. Then τ = R0 Σ Ci wi ≥ R0 Σ Ci. Subtract the first row equation from the card row. Using w2 ≥ w1 ≥ 1 gives

    w2 ≤ 1 / [1 − {R1(C1+C2)+R2 C2}/(R0 Σ Ci)]
    w1 ≤ 1 + R1(C1+C2) w2 / (R0 Σ Ci).

Insert both upper bounds in τ. Starting from at most 3.46 V on each node, bound the voltage by its stationary injection term plus 3.46 w exp(−t/τ), with time counted from the shunt handoff. The componentwise bound follows from positive-system comparison using the actual slow vector and then replacing its entries by the upper bounds. Smaller shunt resistance helps. Smaller capacitances can only reduce the differential inequality needed for this decreasing bound. Opening the socket removes a possible positive contribution at the remote leg. Assume no reconnection. Do not apply the restart claim to the isolated card.

| Direct + card, µF | Latest 0.30 V, ms | Latest 0.10 V, ms | Logic bound at 4.2 ms |
|---|---:|---:|---:|
| 263.080 + 34.788 | 2.871 | 4.044 | 86.75 mV |
| 266.200 + 31.668 | 2.868 | 4.040 | 86.45 mV |
| 266.200 + 34.788 | 2.897 | 4.082 | 89.86 mV |
| 266.200 + 54.632 | 3.078 | 4.345 | 113.18 mV |
| 311.392 + 34.788 | 3.279 | 4.639 | 141.87 mV |

The mixed 266.2 + 34.788 calculation allows 857.58 mΩ maximum for Q152 under the assumed conditions. Retain the existing 750 mΩ gate. At 311.392 + 34.788 the calculated maximum falls to 402.24 mΩ. The extra 439 µs would consume 66.92 mV of hold potential with full ongoing load, leaving −7.08 mV against the gate and −62.39 mV against the source model. A measured second peak of at most 100 mA after 80 µs would instead give +83.23 / +32.63 mV under the remaining assumptions.

The [reverse sensitivity](reverse-HOLD.csv) challenges the **existing** [split supply estimate](../../auxiliary/split.py). This starts C162 at 4.025 V, with at least 210.56 µF there and minimum combined 233.66 µF. The original credit requires reverse current limited to 100 mA for about 17.27 µs. Qualification must measure enabled reverse, the SNS and Enable crossings, disable delay, residual reverse, any re-enable, and voltage and VGS through the complete gate interval. In particular, starting near the 4.125 V supervisor threshold does not show when U152 stops conducting. The table is an incremental sensitivity. There is no universal 17.27 µs turn-off guarantee.

Preserving the full original peak envelope and its time windows, only a further 1.057 µC can be spent at the weakest supplied history before reaching 2.738 V at the model source, equivalent to 10.57 µs at 100 mA. Allowing an independent extra 100 mA peak over all other charges already costs 6.94 mV more than the source reserve. The directly modeled gate still clears by 48.37 mV in that peak-only case. Under an independently verified 500 or 100 mA second peak, the extra 100 mA pressure can persist for 100.34 or 205.82 µs respectively at the source criterion. The split estimate is a conservative sum of worst charge and impedance terms. A coupled transient may avoid those simultaneous extremes. Prove the 2.50 V gate while the shunt is credited, no rebound, and the actual 0.10 V condition before the next enable. Keep 2.738 V as a model eligibility check and preserve depleted-rail proofs. Obtain a physical turn-off waveform under full and light loads.

### Pulse heating

[Transient limits](bank-heat-HOLD.csv) reuse the [256 preheated pads](../../thermal/banked-HOLD.csv) at five film coefficients. Count the upper bank energy, magnetic energy at 8.16 µH, 100 ns overlap and either the original 13 µA term or the full added 1.4905 mA for 4.2 ms. Use only 135.8 ms of idle for preheat. At 266.2 + 34.788 µF, 5.3 A, full added current and 150 µs allowed for Q152 in transition, the conditional bound is 1.059 mJ per imbalanced resistor and 0.708 mJ for Q152. At 20 W/(m²·K) the maximum transient thermal impedances for R165, R184 and Q152 become 12.648, 13.207 and 26.573 K/W. Debiting the entire 295 µs at maximum linear-mode power raises Q152 to 0.908 mJ and tightens its limit to 26.368 K/W. The weak cooling failures remain. The shunt must be transient. A stuck branch could dissipate 2.769 W against a 2 W rating.

Repeat the local preheat and pulse checks on any rerouted board. The fixed 60 °C pad shortcut overstates allowable impedance where the preheated pad already exceeds 60 °C. Check actual pulse impedances and recurrence at the measured initial temperatures. Additional time past the 4.2 ms window, if needed in a pressure calculation, would require a new energy and thermal bound.

## Reproduce

From the E920 directory the retained checks need only Python. Full recomputation uses the same NumPy and C++17 environment as the auxiliary solver. Both paths verify source and output bytes against [the receipt](banks-HOLD.csv). Paths are resolved relative to the scripts. The normal paths write only temporary compiler inputs and traces. Use a disposable copy for explicit regeneration.

    python3 -B experiments/banks/verify.py
    "$CAM" -B experiments/banks/verify.py --full --jobs 2

Full mode uses no more than two simultaneous simulation workers and one thread per NumPy process. Expect substantially more time than the default integrity and arithmetic checks. The controller, placement approximations, residual charging, ageing and parasitic assumptions remain engineering challenges. Continue to require the original production and station evidence.

