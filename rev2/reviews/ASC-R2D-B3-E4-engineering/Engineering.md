# GR86 R2D B3-E4 engineering notes

**Hold orders.** The [register](Findings.md) covers 49 P1 and ten P2 findings. Four specific defects are fixed. The other 55 retain their original acceptance criteria in the [CSV](review/findings.csv).

## E4 layout review

Compare the [copper overlay](review/Changes.pdf), [measurements](review/delta.csv) and [placement changes](evidence/assembly-changes.csv) against the E3 control. No pin connections, ordered parts or firmware changed. E2 inputs remain under prior. All seven connector bend candidates and 81 two-arm candidates from E2 remain cleared by the same classifier. The [41 remaining locations](review/bends.csv) have short legs, overlaps or tee connections. Verify clearances on the [plotted films](cam/factory/).

| Area | Improvement | Remaining risk and review |
|---|---|---|
| UV monitor | Moved U123 and seven passives to the rear. VIN went from 97.476 to 37.186 mm and release from 84.880 to 28.074 mm. | VIN still changes layer four times. C133 supply grew from 3.651 to 5.562 mm. R132 to OUTA grew from 2.820 to 10.254 mm with two transitions. Compare local ground and both VIN nodes on rising and falling ramps. |
| Switch and PG | SW copper fell from 17.278 to 13.988 mm. The 10.619 mm PG run has 0.406 mm separation from 3V3, previously 0.152 mm. | D121 still uses one SW via. Measure overshoot, emissions and heating. Independent rail fault isolation would need separate access before combining PG. |
| Bypass | C905 to U903 fell from 28.793 to 3.517 mm. C1406 to U1401 fell from 51.543 to 6.118 mm and from 44.985 to 3.332 mΩ in the branch estimate. | Both paths now have one transition. C1409 to U1401.8 remains 29.078 mm. Keep feedback clear of the inductors and verify effective local capacitance, mux settling and measured noise. |
| Clock return | Rerouted the BLE and oil indicators. Outer SD_CLK lacking projected adjacent ground fell from 3.124 to 1.352 mm. | Inner gaps remain. The LED routes grew 6.680 and 3.120 mm. Check [all transitions](review/transitions.csv) and return currents under card traffic. |
| CAN expansion | Both lines use the same two layers with one transition. Clamp branches fell from 12.415 and 6.256 to 4.392 and 3.292 mm. | The two routes differ by 1.545 mm, up from 0.490 mm. Protection still branches off. C1006 to pin 5 improved to 8.274 mm, while pin 3 grew to 6.449 mm. Measure with the intended GJP loom. |
| GNSS | CAN1_STB now skirts the patch. | Its inner length without nearby face ground grew from 12.951 to 16.929 mm. USB, 3V3 and enable remain under the patch. Verify [ground coverage](review/regions.csv), acquisition and PPS during concurrent USB, BLE and SD activity. |

[D501 behind J701](review/Oil-entry.pdf) retains two 3.215 mm clamp branches. Check residual voltage at R511 and all four ports. If discharge testing fails, pass each signal through the clamp land before continuing to the analog front end.

## USB entry

D1201 lies 3.675–5.500 mm from the USB contacts by the routed graph. The two data paths from A6/A7 to their series resistors are 75.421 and 75.405 mm, each with five transitions. The 134.486 mm total VBUS copper includes six vias. Move the comparator, bypass, reference and divider together to keep the high-impedance node local. Route the buffered valid output to the MCU. Reroute both USB lines through protection with the shell return and GNSS clearance in the same pass. Recheck impedance against the actual stack.

The [placement sweep](review/usb-layout.csv) tested the seven-part U1201 group on both sides in four rotations at 0.5 mm pitch within 15 mm of the VBUS contact midpoint. Of 22,576 placements, 9,138 had all courtyards on the board. Forty-six avoided same-side courtyards. All 46 [encountered copper](review/usb-copper.csv) using a 0.15 mm pad screen. The best candidate puts U1201 at (34, 0) on the back, rotated 270° in the drawing coordinate system relative to E4. Reposition C1203 or reroute 3V3_BUCK_ENABLE before routing the new group. The screen counts pad-to-object encounters, including same-net copper, and excludes old sense traces and fills. It cannot establish routability or rule out a different grouping.

A second [C1203 sweep](review/usb-bypass.csv) checked 6,724 variants of that rear placement, moving only the bypass in 0.25 mm increments. Twenty cleared the 0.10 mm courtyard and 0.15 mm existing copper screens. At (29.75, 1.75) with 90° additional rotation in the XY drawing frame, the nearest pad clearance was 0.330 mm. The [straight-line test](review/usb-trial.csv) then found existing obstacles on eight of nine direct rear connections at 0.20 mm width and 0.15 mm clearance. Even the 2.598 mm bypass run crosses +5V. These checks omit proposed trace-to-trace conflicts and the new group’s pads. This is a floorplan candidate only. Keep the existing circuit intact until its power routes and USB pair can be reviewed together. No trial geometry is in CAM.

The nominal crossing before hysteresis is 4.558 V for a 1.242 V reference. The 1 nF input gives about 73 µs nominal time constant. The [36 divider cases](review/usb-divider.csv) span 4.463–4.654 V under ±0.1% resistors, a trial ±17 mV threshold shift and ±100 nA sink current. These trial values exclude measured cable transients and actual hysteresis. Verify plug bounce, the unpowered board and USB-only operation.

## Interpretation

The [parallel trace screen](review/coupling.csv) flags nearly parallel, same-layer segments with at least 5 mm overlap and under 0.61 mm edge gap. These are review thresholds, including intentional pairs. Segment splits can understate coincident runs. Check the full [pair list](review/parallel.csv) and [ground projections](review/reference.csv) before interpreting a flag. Projection gaps use the trace centerline and one nearby layer. A via distance is a geometric proxy. Neither predicts return current or eye opening. Test fast edges, card writes and radio traffic simultaneously with the analog inputs quiet.

The graph measures track centers, lands and approximate vertical distances. It omits plane conduction and some pad-edge contacts. Of 1,691 pairs, 55 have no graph path. The independent [plotted copper check](evidence/ipc.json) found zero opens on 278 nets. The [E2](review/branch-E2.csv) and [E4](review/branch-E4.csv) estimates use the minimum-resistance single route at 100 °C, 70/35 µm outer/inner copper, assumed 20 µm barrel plating and ideal contacts. Return planes, ESR, parallel sharing and inductance are excluded. Resistivity uses 17.24 nΩ m at 20 °C and 0.00393/K. The copper.csv series sums are sensitivity examples at alternate thicknesses. Never sum a branched net as one load path.

| Segment | E2 mΩ | E4 mΩ |
|---|---:|---:|
| L121 to C131 | 23.725 | 16.565 |
| L121 to C136 | 28.802 | 20.141 |
| R507 to C507 | 63.113 | 46.847 |
| R507 to J704 | 104.288 | 103.650 |

Including each 33 mΩ resistor and the negative-side trace to that resistor gives 50.695 and 53.970 mΩ before the common return or capacitor ESR in this calculation. Shared copper and parallel routes matter. Scope each branch independently. The J704 positive leg alone drops an estimated 7.77 mV at 75 mA. Measure at the sensor pins and record harness and ground drops separately.

## Voltage and restart

Battery posts → H2 harness → F1.3 relative to F1.1/2 → F101 → D101 → Q101 → R109 → R110 → U121.2 → TP122 → R128 → TP121. TP122 is the local 5V_SOURCE. TP121 is the distributed +5V. Raw reset at U202.1, EN, combined rail good, firmware startup and a durable write are separate events.

| State | Required observation |
|---|---|
| Normal | Log continuously under the agreed harness and load. Check TP122 at 4.90–5.10 V including measurement uncertainty. Measure distribution loss to TP121 separately. |
| Crank | The 8.260 V battery shelf is a dip test. There is no continuous 7 V battery claim. Allow one interruption and clean reboot. Reject repeated enable or reset cycling. |
| Sustained low supply | Require a stable off state below cutoff. Log battery and converter VIN at shutdown and restart in both directions. |
| Key off | Check with USB, external pull-ups and sensors independently active. Measure battery current after rail decay. Check for phantom power and C206 residual charge. Its nominal stored energy at 3.3 V is 3.70 mJ. |
| Recovery | Record elapsed time from supply recovery to stable rails, boot, first confirmed write and sustained new records. Require automatic recovery with no phone, key cycle or card manipulation. |
| Failed recovery | Preserve media, flag loss and fail the trial. Distinguish a transient timeout from full, damaged or absent media. |

A maximum allowable gap and recovery time have not been agreed. Record both for every trial. A post-event witness alone cannot establish a product deadline. Follow [the physical protocol](First-article.md). Use the [locator](review/Locator.pdf), [probe directory](review/probes.csv) and [pin list](review/connector-pins.csv). Check actual access, pin 1, polarity and keying. The CAD view cannot establish harness wire orientation. Use a differential or low-capacitance local probe on SW and FB with the converter ground. Do not connect earth to OIL_EFUSE_RTN, bridge returns or use a long ground lead for ripple. Confirm probe loading with a second method.

## Power confidence

The E4 full replay matched [all baseline rows](results/fullFinal.csv) byte for byte. The switching model uses the fitted circuit parameters. Its repeatability cannot quantify changed layout parasitics.

The [additional 105 cases](review/convergence.csv) reproduced seven ripple misses at steps from 0.45 to 0.8 ns. All 60 finer cases passed. A second cycle counter observing the same simulated switch and FB nodes agreed on [cycle counts and minima](review/cycle-minima.csv) at all 16 tested steps for the 1 µs delay. At 0.8 and 0.625 ns, each run had 22 of 483 eligible [cycles](review/cycles.csv) below 13 mV. At 0.02 ns the minimum was 15.2975 mV across 550 eligible cycles. The failing cycles are present in the computed waveform. This is a timestep-sensitive result from one model. It provides no hardware failure rate. Keep the existing limits and measure SW, FB and current together.

The full 13,664-row rerun was byte-identical to [fullFinal](results/fullFinal.csv). The base suite includes 32 deliberately rejected controls. It uses the same component model. The new traces are not extracted into that solver.

[Additional edge studies](review/numeric.csv) anchor scoring to the delayed load. The first 360 rows included one guard violation at main 3534 hot with a 1 µs shift and 0.625 ns step. Ripple measured 12.787 mV in the model against a 13 mV guarded target. All nine local offsets at that step also failed. Four smaller steps passed all 36 local cases. The two smallest steps gave 15.2981 and 15.2972 mV minimum. All 180 finer broad samples passed. Extreme rail margins still move by several mV with timestep. The data support refinement of that ripple result. They do not establish numerical convergence of every rail extreme or guaranteed hardware operation.

[120 front-end trials](review/input.csv) passed with R101 at 11.374 and 12.100 kΩ, external model resistance 75 and 250.5 mΩ in addition to the behavioral FET, three control corners, two directions and five battery voltages. The article case uses 200 µF before scaling, 0.99 A load, 0.25 Ω harness and 1 ms ramp. 11.374 kΩ is a stress input outside the fitted 1% range. The [loss grid](review/load.csv) assumes 5 V conversion, 78 mΩ fuse and fixed 0.758 V diode drop. Its 100 ms square-pulse integral gives no fuse-clearing guarantee. Measure real input current and thermal rise before accepting the fuse.

## Sensors and interfaces

The [384 sensor trials](review/port.csv) gave 4.923514–5.087285 V at J704 under 0↔75 mA steps. The new NGSpice model uses the E4 single-path estimates, a 1 µs edge, fitted nominal divider center with an assumed ±25 mV shift, ceramic retention 35–100%, polymer 80–120%, two ESR additions, two eFuse resistances and two solver steps. Its PI gains are assigned at three frequencies and two damping ratios. It omits source interaction, real compensation, common return, harness, limiting, layout inductance and sensor dynamics. Confirm loop gain and load response with the actual converter. Do not transfer the archived phase margin to E4.

* **S08** [TPS26600 electrical characteristics](https://www.ti.com/lit/ds/symlink/tps2660.pdf) and [divider sweep](review/efuse.csv). With ±0.1% resistors and ±100 nA leakage, R503 at 36.5 kΩ gives 5.428–5.709 V OV trip and 5.034–5.243 V reset relative to RTN. The nominal 5.0197 V regulator setting leaves only 14 mV to the lowest reset threshold. A high regulator corner may require a further dip after a fault. A 37.4 kΩ trial lifts minimum reset to 5.131 V but maximum trip to 5.819 V. Keep the original BOM pending downstream absolute limits, RTN offset, temperature and recovery testing. At 120 kΩ the 85 mA minimum overload threshold at the specified 1 V differential leaves just 10 mA over 75 mA. Check inrush and full-load faults separately.
* **S09** [TLV3012B data](https://www.ti.com/lit/ds/symlink/tlv3012b.pdf) and [Hachi sensitivity](review/frequency.csv). The screen combines 1.223–1.260 V reference, ±0.1% resistors and a conservative ±17 mV trial shift from offset and hysteresis. The actual input common mode, clamp leakage and dynamic behavior need confirmation. With 4.7 kΩ source impedance the high crossing can reach 3.364 V. R1213 at 33.2 kΩ would reduce it to 2.889 V while reducing low-state immunity and increasing high-voltage pin drive. Confirm VOH, VOL, frequency, cable and powered-off limits first. R1218 provides no raw pull-up. Open-drain use needs a defined pull-up.
* [Analog sensitivity](review/analog.csv) uses only initial resistor limits and the nominal first pole. A 1 nA leakage current into the divider is about 1 mV input equivalent. Check contamination, settling across channel changes, offset, temperature and actual end-to-end calibration. [I²C rise time](review/rise.csv) uses 0.8473 RC with 2.222 kΩ. At 159 pF it consumes almost all 300 ns.
* [Firmware rebuild](review/rebuild.json) used profile 6 and harness 2. Service binaries were preserved. Test GPIO16 PPS, GPIO37 port fault, GPIO48 rail good and GPIO2 USB on hardware. Exercise listen-only startup and a transient SD timeout separately from irrecoverable errors. No firmware retry policy changed.

## Installation qualification

Agree mounting zone, enclosure, duty cycle, loom length and allowed interruption with the car integrator. Log temperature at the fuse, diode, converters and capacitors during cold startup and hot enclosure soak. Repeat restart, simultaneous SD and radio operation, all sensor channels and silent CAN during conducted disturbances. Define source impedance, pulse polarity, exposure, repetition and permitted performance with the tester before transient and contact-discharge work. Check USB both ways and GNSS acquisition with the enclosure closed. Verify harness retention, board strain, IMU bias and connector continuity before and after vibration. Stop for uncontrolled heating, data corruption, bus transmission, unexpected resets or failure to recover. Preserve raw evidence by serial, calibration, loom and PCB hash. No compliance or automotive qualification claim is made.

