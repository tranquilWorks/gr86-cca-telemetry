# Oil port engineering alternatives · HOLD

Issue 255 is the reference for this study. Its two passive amplifier inputs can exceed the declining local supply by more than 300 mV under sparse loads. **Keep the unpowered voltage and pin-current gate open pending measurement.** A pressure case predicts exposure before a clamp could conduct. It cannot establish a failure rate or qualify a clamp.

An alternative with separate lower-arm return pads uses 20 kΩ and 499 Ω at the signal and excitation inputs, 20 kΩ and 625 Ω equivalent in feedback, and 33.2 kΩ for R1218. It requires new parts, four extra positions, verification of the return routing and fresh calibration. A change to R1218 alone cannot resolve the original input-voltage risk. Neither passive nor switched alternatives here authorize an assembly change.

The [issue 254 connection repair](../design/CONNECTIVITY.md) changes the sensor feedback copper. The 253 label in electrical comparisons identifies the unchanged resistor values and launched circuit. The ground tables here use the newly extracted board. A [separate experiment](../experiments/README.md) examines the additional return pads on a different layout. Its results cannot establish the installed pad voltages on this issue.

## Reproduce

From the E920 directory, using the environments in the [qualification instructions](../VERIFICATION.md), run

```sh
/usr/bin/python3 -B oil_study/check.py
/usr/bin/python3 -B oil_study/check.py --full
/usr/bin/python3 -B oil_study/check.py --full --ground
```

The default compares regenerated CSV bytes with the retained files and checks the [input digests](inputs.sha256), including the compiled station results. Full mode also recompiles the independent station host and runs the alternate networks with the selected firmware. The last command requires PY and CAM for the KiCad and numerical Python installations, a C++17 compiler and RAM for the four full-board ground meshes. It verifies the direct geometry in a temporary directory and compares each archived resistance with a numerical tolerance of 1 pΩ. Manufacturing and mesh uncertainty are separate. Normal use leaves the checkout unchanged. Use `--write --full` only to regenerate tables in a disposable working copy. Add `--ground` when regenerating the copper matrices. Independently compare and review every changed input. The files ending in HOLD are calculations, never substitute captures.

## Four positions per channel

A second [ratio comparison](four_site.py) uses a 20 kΩ and 499 Ω input divider and 16 kΩ and 499 Ω feedback pair. It needs the same number of positions as the earlier 12.7 kΩ design. The feedback gain rises to 33.06 and its nominal signal transfer is 0.80486853. The [station cases](station-HOLD.csv) use the inherited 0.8047847652 initial gain. The [independent four-leg returns](four-ground-HOLD.csv) and [joint drift limits](four-reserve-HOLD.csv) assume the two lower arms still terminate at their actual issue 255 pads. Four independent 2 ppm/K arms retain positive modeled margin through a 65 K change with the nominal 1 kHz white-noise allocation. At 85 K or 125 K they fail. Replacing either upper part by a 5 ppm/K grade can also fail at 60 K. The [pressure combinations](four-surface-HOLD.csv) retain drift, leakage, copper and noise. Verify installed matching after assembly, output load, signed pin voltages, loop response and bias before substituting any parts. No part is changed by this calculation.

## Six resistors per channel

A is R511 or R521, B is R512 or R522, C is R513 or R523 and D is the network below the corresponding inverting input. R514 or R524 remains 1 kΩ. Adding 2 kΩ and 10 kΩ in parallel at each D gives 625 Ω. The [independent six-part test](six-resistors-HOLD.csv) uses 64 initial signs and 64 subsequent drift signs per condition. D carries 62.5%, 31.25% and 6.25% through the three legs. Even losing the 10 kΩ leg changes the ideal ratio by over 6%. [Each open](six-leg-open-HOLD.csv) needs assembly and calibration coverage.

| Test | Candidate result | Interpretation |
| --- | ---: | --- |
| Gain B/(A+B) × (1+C/D) | 0.80330748 | Keep the initial acquisition constant 0.8047847652 in the simulation |
| Initial bound at 4.9–5.1 V | 25.06 mV | 40 mV maximum before fitting |
| Minimum span spare | 1.448 mV | 0.647 mV after 1 mV opposing droop, 0.147 mV if each end also loses 250 µV |
| 340 coarse / 248 critical fits | 0.00114759 / 0.00115527 | Both below 0.00130 with the simulated standards |
| Settling to 250 µV for 5.1 V | 7.647 ms | Independent analytic upper screen 8.790 ms |
| Unpowered IN+ at 5.30 V | 180.81 mV | 280.81 mV including a 100 mV filter-return reversal |
| IN− from 5.55 V output | 220.54 mV | Only for the passive, quasi-static case |
| Empty-filter current at 5.10 V | 256.51 µA | 250.29 µA after settling. Keep the independent 380 µA source test |

The [station replay](station-HOLD.csv) uses the actual host, reference shunt partition and ADC math. For each of eight networks it repeats 340 coarse trials, 248 critical transitions, six controls, 25,565 contact cells, 8,717 overlaps and 250 meter perturbations. For the 625 Ω network 201 perturbations are admitted and 49 refused. A 600 µV switching difference rejects 19 of 20 trials and the remaining fit reaches 0.00129857. Retain installed fit, uncertainty, output-off and no-write requirements. The [initial scalar screen](acquisition-HOLD.csv) also repeats 170 nominal shunt positions.

### Pad voltage and current

For passive IN+, capacitor return g, lower divider return b, sensor or excitation input u and externally injected current I, the state obeys

```text
C d(v−g)/dt = (u−v)/A + (b−v)/B + I
```

Voltages share U502.4 as reference. With −50 mV ≤ u ≤ 5.30 V, independent ±50 mV b and g, ±1% resistance, and |I| ≤ 1 µA, the upper bound for v−g is the worst DC v plus 50 mV. A later reversal of g from −50 to +50 mV adds at most 100 mV. The scalar differential inequality holds for any prior trajectory inside that envelope, provided the initial capacitor charge is bounded too. Applying the lower endpoint gives −150.5 mV. Solving for the highest input gives 10.102 V at fixed return and 6.073 V with the full reversal. These values only locate the mathematical limit. The retained 12 V stress violates it. The [pad comparisons](six-pads-HOLD.csv) include a second 2 µA case, forced slopes and the original input.

[TI OPA2333, pages 5–7 and 13](https://www.ti.com/lit/ds/symlink/opa333.pdf#page=5) gives the absolute voltage and current limits. Use the stricter 1 mA rating from the table despite the larger protection current mentioned in the text. The comparison estimates the open-circuit pin potential. It does not establish the onset or current transfer of an internal clamp. Measure all four inputs with respect to U502.4 and U502.8, including fast analog-supply loss, partial bias, reverse power and warm restart. Reject excursions below the negative rail minus 0.30 V or above the positive rail plus 0.30 V or |I| > 1 mA including uncertainty. Observe the local capacitor voltage relative to **its own** return. If current cannot be measured directly, reconstruct it with both branch currents, actual capacitance and a bounded derivative, accounting for probe current and any other coupling. A hypothetical near-zero clamp with 1.56 µF at 0.30 V/ms gives 369.89 µA resistive plus 468 µA displacement. At 5.86 V/ms it exceeds 9 mA. Keep the [existing direct measurement conditions](../auxiliary/README.md). Check IN− separately for output transitions, parasitic capacitance and return jumps.

### Linearity, filter and transient loading

At a 60 K change the [linear screen](linear-HOLD.csv) spans 6.93–127.88 mV common mode and 0.228–4.222 V output. It retains 4.75–5.25 V excitation, 0.06–0.94 ratios, at least 4.55 V amplifier supply and ±1 mV excitation skew. Keep the stricter real AVDD and REFP acceptance checks. The 642.8 µV offset screen includes 54.57 µV amplified bias and a 100 nA ADC input trial. A 10 kΩ test load to half the supply draws 217.5 µA at 4.45 V and 4.55 V supply. The candidate requires about 205.24 µA into a differently terminated feedback network of at least 20.584 kΩ. This compares endpoint currents only. Establish actual open-loop gain, stability, chopping, output swing across temperature and loading, and the driven [ADS112C04](https://www.ti.com/lit/ds/symlink/ads112c04.pdf#page=6) in the intended operating mode. Typical 10 nA examples and a single load-line point cannot guarantee these conditions.

The [240 dynamic checks](six-dynamic-HOLD.csv) solve the step and sinusoidal response of the input RC, amplifier pole and output RC. The input spans 0.20–1.56 µF, the driver 0–10 Ω and the 100 Ω output resistor and 4.7 nF filter vary independently. Gain-bandwidth and slew are estimated at 0.5–1.5 times the typical 350 kHz and 0.16 V/µs. Noise gain rises from 11 to 33. The conservative settling estimate includes full-swing slew time plus a separate tail allocation for each pole. At the slow extreme about 8.1 mV can remain after 5 ms, and 11.36 µV after 10 ms. Worst modeled 200 Hz amplitude is 0.722, compared with 0.481 on the original circuit. Verify actual phase, overshoot, startup and input-charging response. A valid sample age alone does not ensure settling.

The [independent skew screen](six-skew-HOLD.csv) adds pole-delay mismatch to conversion skew. Even an ideal 25 ms skew and maximum capacitor mismatch can consume 1 mV with only 0.039 mV/ms of sustained rail slew. Enforce settled excitation or directly compare the weighted excitation during each actual aperture. Time-varying pressure also needs an independently measured transducer response.

## Temperature, drift and routing

The [ratio model](gain.py) keeps ±0.01% initial tolerances, 40 MΩ filter insulation, bias, gain and scale changes, 1 mV excitation skew, a 0.00130 installed fit, 380 µA into the independent 10 Ω allowance and the 15 ft 20 AWG loom at 10 mA. The limit is an absolute ratio error of 0.00570 over the 0.76 span. A ppm in the following table is one millionth of ratio. Transducer and calibration-standard errors still need separate treatment. Every temperature is a **difference from trim**. Add self-heating before comparing with the limit.

| Temperature change | [Drift reserve](thermal-HOLD.csv), ppm | [Including opposed hot returns and 3σ](six-reserve-HOLD.csv), ppm |
| ---: | ---: | ---: |
| 60 K | +402.02 | +142.59 |
| 65 K | +313.78 | +54.35 |
| 85 K | −39.25 | −298.69 |
| 125 K | −745.59 | −1005.06 |

All six resistors have independent 2 ppm/K signs. The upper four-leg bound charges 625 Ω for D, including a conservative resistance-dependent wear term. The explicit six-part test retains all 4,096 initial and drift combinations per temperature and wear case. At 60 K with initial error and thermal change alone the effective D covers 624.8625–625.1375 Ω. The additional independent ±(0.05% + 0.01 Ω) change stress misses by 3,336 ppm even before noise and return effects. Catalog tolerance at purchase cannot establish residual stability after soldering, temperature, vibration, moisture or life exposure.

[Six-leg load cases](six-load-HOLD.csv) separate dissipated power and series copper. The 20 kΩ upper signal resistor sees about 1.34 mW at 5.30 V, with less at the nominal full-scale port. [The surface sweep](six-surface-HOLD.csv) adds series copper at 3,930 ppm/K, independent shunt changes and extra input bias beyond the intrinsic allowance. It charges every leg the largest fractional copper error at 499 Ω and the largest parallel error at 20.2 kΩ, including cross-products. The dry residual after the 60 K stress and opposed ground and noise is enough for any one of about 19.46 ppm per resistor, 7.89 nA at each input, or 8.92 µV per extra return difference. These are competing allocations. Charging 10 mΩ copper per leg and a reversal between open and 2 GΩ leaves about +33.96 ppm. With 25 mΩ that deliberately combined stress gives −17.99 ppm. Actual post-fit changes and their signs must be measured.

[Noise estimates](noise-HOLD.csv) use 55 nV/√Hz voltage noise, a 100 fA/√Hz current-noise trial, 398.15 K resistor noise and gain 33. At 1 kHz equivalent bandwidth the white estimate is 57.62 µV RMS per channel. Three independent RMS multiples per side are charged in the table. This deterministic scenario provides no guaranteed confidence bound. Without acquisition filtering the approximate one-pole bandwidth is 16.15 kHz, giving about 232 µV RMS and a negative six-times residual. [Spectral sensitivity](six-spectral-HOLD.csv) keeps time-domain and calibration endpoints separate. Include aliasing, chopping, ground noise, transducer bandwidth and cross-channel correlation in the qualification capture.

### Ground-current assumptions

The [four reciprocal meshes](reextract.py) drive 1 A individually from each of R512.2, R514.2, R522.2 and R524.2 to U502.4 on the exact six-layer 255 artwork. Voltage across any other source and return can then be applied as a transfer resistance for the reverse experiment. Matrix entries are mΩ. The 0.100, 0.115, 0.125 and 0.135 mm meshes use the 125°C, 80% line, hot 7628B assumptions. The 0.125 mm case also includes an explicit J705.2 display return. Plane fill, plated connections and all existing branches come from the [same copper solver](../design/foil.py). This is a DC sensitivity study. Only a fresh reroute solution and direct Kelvin measurements can qualify an added return.

[Current combinations](ground.py) exercise 8, 12 and 16 V, 0.130–0.240 A CPU and 0.120–0.236 A logic stages, 3 mA additional bias, SD startup or writes, 85 mA excitation, 24.106 mA charger and optional 0.750 A display. The independent 0.400 A CPU, co-located logic/CPU and 0.900 A display cases stay as overloads. The six-resistor projection assumes the added returns share the present D endpoint. The first [transfer comparison](ground-transfer-HOLD.csv) isolates the gain-sensitive split between the two local returns. The [additional six-leg comparison](six-ground-HOLD.csv) includes local common gain and a stricter ratio endpoint. For channel transfer K and m = C/D the local term is

```text
m (gB − gD) + (1 − K) gB
```

Here gB and gD are relative to U502.4. Charge |m| ≤ 32×1.002/0.998, |1−K| ≤ 0.21 and independently maximize both absolute channel shifts across the meshes. Use a ratio endpoint of 0.9457 and an output denominator of 0.8×(4.90−0.010) V less reference motion. The zero-to-full study costs 173.78 ppm. Starting at the corresponding acquisition state gives the smaller 80.79 ppm debit. `no-display` includes energizing a display previously absent. Verify actual ADC AVSS, REFN, local returns, excitation wiring and source alignment independently. In particular, avoid adding the new 2 kΩ and 10 kΩ legs to a moving digital-power return.

An optional [disposable-layout script](trial_ground.py) accepts a six-layer extraction and a new directory **outside** E920. It never writes a board or replaces a control. Use only for the corresponding pole assignments, when R516/R526 are 2 kΩ and R517/R527 are 10 kΩ with GND on pin 2. Verify the assignment in the trial XML first.

```sh
"$CAM" -B oil_study/trial_ground.py "$trial_board_json" "$new_output_dir" --h .125
```

The full result has eight pickup columns. The effective D weights for the 1 kΩ, 2 kΩ and 10 kΩ entries are 0.625, 0.3125 and 0.0625. Repeat for .10, .115 and .135 using separate directories. Branch shares use nominal admittances. Charge variation in shares and actual series lead changes separately.

## Can the port discharge sooner?

The [port budget](../buck/input_sensor_control.py) allows 550 µA before the additional 300 µA C507 stress. The original split includes 380 µA for R521/R522 and 53 µA for R1218. Preserve the remaining 117 µA and all connector, regulator, eFuse, aging and 85 mA requirements independently.

* On the 20 kΩ input the [33.2 kΩ trial](standby-HOLD.csv), using the R826 grade at ±1.25% installed, takes 155.56 µA at 5.10 V. With the empty upper filter at −0.2% resistance, 256.51 µA leaves 20.93 µA inside the 433 µA allocation. With −1% top resistance, 150 mV adverse step and 50 mV adverse bleed offset the reserve is 9.76 µA. Raising the bleed tolerance to ±5% leaves 3.56 µA. The 5.25 and 5.30 V rows are additional pressures and include misses. If both the independent 380 µA peak **and** 53 µA individual bleed limits are required simultaneously on this branch, the 33.2 kΩ trial fails the latter. Keep the separate transducer drive qualification in every case.
* The [no-load reservoir](residual-HOLD.csv) compares two coupled RC states with +1% divider resistance and 1.56 µF local storage. With 168.14 µF on OIL the 33.2 kΩ trial leaves 4.779 V after 140 ms. Adding 100 µF leaves 4.896 V after 140 ms and 2.130 V after 3 s. The old pair plus 100 kΩ at +5% leaves 4.887 V and 2.042 V in that last case. The stronger pull largely compensates for the lighter divider. It cannot establish the port's physical excitation provenance or clear an unknown sensor state. Exercise warm retry, externally backfed oil, early fault clearance, partial bias and invalid excitation with the existing station.
* Keeping the **issued** 12.7 kΩ network gives a different result. [Reducing the pull](bleed-HOLD.csv) from 100 kΩ to 75 kΩ costs 17.89 µA of the 22.50 µA minimum fresh port reserve. The 69.8 kΩ trial already misses by 0.724 µA. Of 495 internal cases 44 miss the passive input bound at 100 kΩ and 42 at 75 kΩ. A further 31 of 165 extended-harness cases miss at each. At 177.985 µF on X and 50 mA proportional load at 1.8 V, with no external port load, the [limiting pull](bleed-threshold-HOLD.csv) is about 1,195 Ω for 168.14 µF and 725 Ω for 268.14 µF. The latter costs another 7.35 mA. A fixed resistor cannot close both the retained charge budget and these decay cases.

### Switched discharge checks on the issued network

[The coupled model](bleed.py) removes source support when X crosses 4.125 V, applies constant current until 1.80 V, then a proportional tail plus installed passive paths. It solves both oil storage states and searches the stationary crossing against declining supply. After OIL reaches 3 V it gives no credit for further discharge. The initial PG event and X near zero are different instants. This open-circuit exposure is conservative only within the stated load, capacitance and source hypotheses. A continued source, higher branch drop, abnormal shutdown, unbounded return motion or late reverse injection needs the full physical trace. [The issued distributed checks](../auxiliary/README.md) remain applicable.

With the additional 100 µF, 5.30 V, 50 mV return lift and 1 µA injection, the [isolated 150 Ω trial](dump-HOLD.csv) needs up to 24.216 ms of effective drive to bring OIL to 3 V after upstream cutoff. This includes +5% and a further 1 Ω of hot path resistance. With 1.03 A active and a 50 mA tail on X, useful action has to start within 10.442 ms. X itself reaches 2.5 V by 0.281 ms under that assumption. A direct gate drive dependent on X staying high cannot support the required discharge. A separately powered gate must keep sufficient drive without a new backfeed path and must re-arm cleanly.

The comparison uses the [Diodes DMG2305UXQ-7](https://www.diodes.com/datasheet/download/DMG2305UXQ.pdf#page=2), an automotive SOT-23 P-channel example listed as [C508197](https://jlcpcb.com/partdetail/DiodesIncorporated-DMG2305UXQ7/C508197). Source is OIL, drain is the resistor to ground, and the 100 kΩ port bleed remains. The gate limit is ±8 V. The 25°C on-resistance points are 200 mΩ at −1.8 V and 100 mΩ at −2.5 V. The 0.5–0.9 V threshold uses 250 µA. A threshold measurement provides no assurance of low leakage at 0.36 V gate bias or adequate conductance at elevated temperature.

1. With [SENSOR_REG as gate](pmos-sensor-HOLD.csv), require gate ≤1.10 V or ≤0.40 V before counting the full −1.8 V or −2.5 V drive down to 3 V, including a 100 mV offset. Imposing the full 11 ms Q1402 dump after 0.30 ms, 173.0352 µF, 22.5 Ω and up to 100 µA reverse gives useful action by 6.278 or 10.231 ms. At the faster X withdrawal the assumed dump may lose drive before it begins. The separate weak case retains only the 6,364 Ω feedback path after lost drive. VSG can then stay below 0.186 V through a potential −69.61 mV passive exposure at 47.04 ms. This conditional example merits simultaneous U501 and SENSOR_REG measurements, including whether the eFuse still maintains OIL. An 11 ms dump proved at restart does not demonstrate one during the original falling edge.
2. With [X as gate](pmos-X-HOLD.csv), the same slow tail reaches 1.10 V by 3.529 ms, 0.40 V by 9.954 ms and 0.10 V by 18.758 ms. Prompt interruption of U501 support gives only 0.489 ms time reserve for −2.5 V drive, or 3.39 mV voltage reserve. Delaying cutoff to 11 ms or imposing faster tails can defeat it. The independent [overlap check](pmos-static-HOLD.csv) gives VSG up to 0.36 V with X = 4.84 V and OIL = 5.10 V. At X = 4.65 V it gives 0.55 V and at 4.125 V it gives 1.075 V. Turn-on can therefore coincide with an energized eFuse, and the threshold-test current alone exceeds both the fresh and life spare. With oil discharged and X high, positive VGS stays within the absolute gate rating for these endpoints. Check startup, rebound and all turn-off trajectories, including body-diode polarity and any overlap at U501.

At 5.35 V and 142.5 Ω, [full conduction](pmos-stress-HOLD.csv) draws 37.54 mA extra and the resistor sees 201 mW. With 75 mA ports and the other modeled loads, total SENSOR_REG demand can reach 116.19 mA. Even a hypothetical 500 mW resistor derated linearly above 70°C to zero at 155°C would have only 176.5 mW continuous at 125°C. Check the actual pulse-energy and repetition curves. The 3.84 mJ stored-energy example excludes renewed sourcing. Maximum transistor loss along the resistive load line is 50.22 mW. A 90 K/W example gives 4.52 K rise, subject to the stated copper area and validated SOA. A graph marked −10 V gate cannot supersede the ±8 V absolute rating. Do not assign a qualified linear pulse or operating life from this calculation.

Typical Ciss = 808 pF and Crss = 77 pF give a 731 pF Cgs example. [Displacement current](pmos-gate-HOLD.csv) at 5.86 V/ms can reach 4.73 µA for 808 pF and 29.3 µA in the 5 nF stress. These trials add 100 nA for gate leakage. The 10.2 nC gate-charge example depends on test voltage and current. Qualify the actual gate trajectory, reverse current and capacitive injection. **Neither single-gate alternative has a supported off-state, timing and powered-overlap proof.**

## Parts and screening record

These are design identities and public references. No stock, purchase, price, approved alternate, solder compatibility or allocation follows from a catalog entry.

| Positions per channel | Trial identity or arrangement | Check before implementation |
| --- | --- | --- |
| A and C | Vishay P2TC0805D2002LNTA, 20 kΩ, ±0.01%, 2 ppm/K | Four high-value parts per board. [DigiKey listing](https://www.digikey.com/en/products/detail/vishay-sfernice/P2TC0805D2002LNTA/15858145) and [LCSC listing](https://www.lcsc.com/pl/product-detail/C4184852.html) give search references. Confirm exact orderability, lot evidence and delivered cost before changing the release. |
| B | Stackpole RNCF0603TKW499R, 499 Ω, ±0.01%, 2 ppm/K | [Catalog entry C2601957](https://www.lcsc.com/product-detail/C2601957.html). Check small-quantity supply separately. |
| D | 1 kΩ, 2 kΩ, 10 kΩ RNCF0603 W-grade legs | Four additional 0603 placements per board. Use the same precision grades as R203, R156 and R813. Check all solder joints and return branches independently. |
| R1218 | TNPW060333K2BEEA 33.2 kΩ, one per board | [C2075328](https://www.lcsc.com/product-detail/C2075328.html) candidate shared with R826. Bound delivered resistance including temperature and wear. |

The [Vishay P2TC sheet](https://www.vishay.com/docs/53080/p2tc.pdf) and [Stackpole RNCF sheet](https://www.seielect.com/catalog/sei-rncf.pdf) cover the precision families. Verify the 0805 P2TC recommended 2.76 mm toe-to-toe, 0.74 mm inner gap and 1.40 mm pad width against the actual lands, stencil, fillet and reflow process. A modest dissipation cannot establish stability after assembly or a common drift for independent resistors. Use measurements after assembly, qualification and service-like exposure.

[Alternative ratios](alternatives-HOLD.csv) retain both favorable and adverse results. Replacing just the four 1 kΩ parts by 499 Ω gives 388.17 µA settled and a 74.25 mV initial error. The 24.9 kΩ / 20 kΩ tops with the original lowers give 52.95 mV. The 22.6 kΩ / 18 kΩ tops with both upper parts at 5 ppm/K miss the 60 K check by 81.3 ppm. At 2 ppm/K all positions their reserve increases to 564.5 ppm, but a 100 mV reversal exceeds the 22.28 mV static pad margin. A 50 kΩ / 1 kΩ / 10 kΩ / 250 Ω combination raises noise gain to 41 and the 60 K reserve before noise or ground motion is 267 ppm. The 20 kΩ / 499 Ω / 10 kΩ / 312.07 Ω feedback alternative approximately doubles the output load current compared with 625 Ω. Series approximations with extra upper-arm junctions also need explicit leakage, thermal and pickup margins.

The nominal [E96 grid](e96-HOLD.csv) constrains the A and C search to common values and the target gain to 0.800–0.810. Among 28,503 transfer and DC-load candidates, 20,077 reach the acquisition, span and settling cut. Of these 18,232 have positive 60 K arithmetic at 2 ppm/K throughout and none with 5 ppm/K at both upper resistors. The [opposed screen](e96-opposed-HOLD.csv) also asks for a 100 mV reversal, the empty-capacitor current pressure at 5.30 V, passive feedback voltage and the output-current test. It leaves 8,767 at all 2 ppm/K. These counts exclude later added drift, noise, routability and sourcing tests. The search envelope and short list are reproducible in [gain.py](gain.py).

## U1401 launch sensitivity

These trials concern a separate question on startup. [The launch inspection](../inspection/LAUNCH.md) and all issued branch, converter and shunt limits still apply. Measure signed input charge after subtracting both input capacitor currents. A winding peak, feed current or long-time mean cannot substitute for worst 1 µs sliding charge. Neither the sensor amplifier option nor a bleed change resolves a launch failure.

[The reduced interval screen](square.py) assumes VOUT up to the 1.2 V transition, 4.65–5.10 V input, 2.1–2.7 MHz operation, positive tracking slope at most 0.808 V divided by the ramp time, a nonnegative C1409 differential at initial catch, no early port unless selected, and fixed forward drops. The model includes two diodes during the off portion and the output diode during on-time, with 80 mΩ high-side and 30 mΩ winding stress. It divides 206.8–233.2 nF into 32 bins, uses an upper time constant and lower incremental capacitance within each, and takes the controlling demand. The [trace cross-check](trace-HOLD.csv) finds prior FB up to 35.4995 mV across 1,440 stroke and 2,304 warm design cases, supporting the separate 37 mV screen. The 350 mV qualification on the output does not by itself guarantee that FB value. Retain the full 350 mV FB pressure as well.

For a stationary positive CCM triangle the highest 1 µs window includes two complete periods and up to one additional high-side pulse. Compare both frequency endpoints, the boundary where the remainder equals on-time, and the analytic stationary point. The DCM sensitivity charges three complete zero-current pulses. Include 5 mA internal draw and three 20 nJ losses at the low rail. At 0.7 µH, 1 V per diode and 37 mV catch, the [range calculation](diode-range-HOLD.csv) gives +18.17 mA for 133.2 µF at 400 µs and +16.92 mA for 172.802 µF at 600 µs against 480 mA. Full 350 mV FB reverses both signs. With 172.802 µF and 400 µs even 0.70 V per diode gives −43.58 mA. These are model sensitivities. Phase changes, output prebias, ESR, actual switch states, power reversals and other crossover regions require independent evidence.

[The stationary RL check](rectifier.py) also solves the on/off exponential current and compares endpoint duty and charge. It retains [positive-valley cases](diode-witness-HOLD.csv), [split storage and ESR cases](diode-banks-HOLD.csv) and [conditional launch boundaries](diode-endpoint-HOLD.csv). The selected limiting supply is reported for each compressed group. For example, at 4.65 V, 0.7 µH, no early port, 206.8 nF, zero initial voltage, 1 V drops and 20 nJ, the simple endpoint screen suggests at most 139.91 µF at 400 µs or at least 557.06 µs at 172.802 µF. Its 400 µs exact RL witness misses by 107.13 mA. A boundary from a stationary current waveform cannot certify a moving transient. Keep all unresolved powered checks on HOLD.
