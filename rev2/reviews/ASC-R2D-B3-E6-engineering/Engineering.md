# GR86 R2D B3-E6 engineering notes

**Engineering hold.** [P02 and P05 pass the issued numerical checks](Power.md). The [register](Findings.md) covers 49 P1 and ten P2 findings.

## Changes from E5

The [regulator detail](review/Changes.pdf), [contact measurements](review/delta.csv) and [parts delta](evidence/assembly-changes.csv) compare the current candidate with E5. R123 pad 2 moved electrically from ground to the output and R137 now biases U122. The 12 existing parts that changed value retained their coordinates. Only R137 was added. The separately changed R1214 shifts the frequency comparator threshold. The USB, bypass and sensor layout changes described below are retained from earlier revisions.

* **USB entry** moved U1201 and six passives to the front by J1201. Total VBUS length fell from 134.486 mm with six vias to 12.011 mm with two. The J1201.A4 pickup fell from 130.454 to 5.498 mm. R1206 to U1201 fell from 8.919 to 2.273 mm and the C1203 feed from 14.217 to 1.897 mm. The cost is a 139.016 mm buffered valid path with six transitions, previously 17.829 mm with one. Added ground stitches keep the nearest return barrel within 2.374 mm at those transitions. Inspect [projections](review/cam-totals.csv) and test bounce, coupling to shutdown and unpowered leakage.
* **USB data** retains both 5.1 kΩ CC pulls and the existing data paths. A6/A7 to their series resistors measure 75.421/75.405 mm. [Layer lengths and delay sensitivity](review/pair.csv) match E5 on both sides of each resistor. The propagation factors are hypothetical. Land length uses the outer factor. The calculation omits packages, branch reflections and return discontinuities. Verify 90 Ω differential on the supplier stack, coupon and assembled board, both orientations.
* **Sensor feedback** now takes its own connection at the C1406 land. C1409 to U1401.8 fell from 29.078 to 11.845 mm. The load trace bypasses R1401. U1401 to U501 rises from 123.126 to 124.177 mΩ in the path model. Verify startup and the loop with load steps.
* **Copper cleanup** removed redundant R153 paths and centered the C125 landing. The graph accounts for off-center endpoints inside via bores. [All 1,706 paths](review/paths.csv) resolve. The original seven connector bends and 81 two-arm flags remain cleared. [39 residual locations](review/Corners.pdf) are short legs or junctions. The artwork shows several inside corners near the 3V3 source and 5V input. Check etch and annular margin with the fabricator. See [unioned film changes](review/film-delta.csv).

## Carried layout work

The following changes predate E5. Use the current [contact paths](review/paths.csv) for inspection.

| Area | Improvement | Remaining risk and review |
|---|---|---|
| UV monitor | Moved U123 and seven passives to the rear. VIN went from 97.476 to 37.186 mm and release from 84.880 to 28.074 mm. | VIN still changes layer four times. C133 supply grew from 3.651 to 5.562 mm. R132 to OUTA grew from 2.820 to 10.254 mm with two transitions. Compare local ground and both VIN nodes on rising and falling ramps. |
| Switch and PG | SW copper fell from 17.278 to 13.988 mm. The 10.619 mm PG run has 0.406 mm separation from 3V3, previously 0.152 mm. | D121 still uses one SW via. Measure overshoot, emissions and heating. Independent rail fault isolation would need separate access before combining PG. |
| Bypass | C905 to U903 fell from 28.793 to 3.517 mm. C1406 to U1401 fell from 51.543 to 6.118 mm and from 44.985 to 3.332 mΩ in the branch estimate. | Both paths now have one transition. E5 revises C1409 as described above. Keep feedback clear of the inductors and verify effective local capacitance, mux settling and measured noise. |
| Clock return | Rerouted the BLE and oil indicators. Outer SD_CLK lacking projected adjacent ground fell from 3.124 to 1.352 mm. | Inner gaps remain. The LED routes grew 6.680 and 3.120 mm. Check [all transitions](review/transitions.csv) and return currents under card traffic. |
| CAN expansion | Both lines use the same two layers with one transition. Clamp branches fell from 12.415 and 6.256 to 4.392 and 3.292 mm. | The two routes differ by 1.545 mm, up from 0.490 mm. Protection still branches off. C1006 to pin 5 improved to 8.274 mm, while pin 3 grew to 6.449 mm. Measure with the intended GJP loom. |
| GNSS | CAN1_STB now skirts the patch. | Its inner length without nearby face ground grew from 12.951 to 16.929 mm. USB, 3V3 and enable remain under the patch. Verify [ground coverage](review/regions.csv), acquisition and PPS during concurrent USB, BLE and SD activity. |

[D501 behind J701](review/Oil-entry.pdf) retains two 3.215 mm clamp branches. Check residual voltage at R511 and all four ports. If discharge testing fails, pass each signal through the clamp land before continuing to the analog front end.

## Interpretation

The [parallel trace screen](review/coupling.csv) flags nearly parallel, same-layer segments with at least 5 mm overlap and under 0.61 mm edge gap. These are review thresholds, including intentional pairs. Segment splits can understate coincident runs. Check the full [pair list](review/parallel.csv) and [ground projections](review/reference.csv) before interpreting a flag. Projection gaps use the trace centerline and one nearby layer. A via distance is a geometric proxy. Neither predicts return current or eye opening. Test fast edges, card writes and radio traffic simultaneously with the analog inputs quiet.

The graph measures track centers, lands and approximate vertical distances. It omits plane conduction and some pad-edge contacts. All 1,706 selected pairs are connected in the graph. The independent [plotted copper check](evidence/ipc.json) found zero opens on 278 nets. The [E2](review/branch-E2.csv) and [E6](review/branch-E6.csv) estimates use the minimum-resistance single route at 100 °C, 70/35 µm outer/inner copper, assumed 20 µm barrel plating and ideal contacts. Return planes, ESR, parallel sharing and inductance are excluded. Resistivity uses 17.24 nΩ m at 20 °C and 0.00393/K. The copper.csv series sums are sensitivity examples at alternate thicknesses. Never sum a branched net as one load path.

| Segment | E2 mΩ | E6 mΩ |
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

## Additional screens

* [Net classes](review/net-rules.csv) preserve the native minimum clearance separately from signal class. [33 parallel sections](review/exceptions.csv) include intentional pair members. [62 switch proximity records](review/switch-clearance.csv) use projected edge distance ≤0.61 mm on the same or one adjacent layer. These include pads, plane shapes, reciprocal switch entries and intentional neighbors. Ground and same-net islands are excluded. Inspect 5V_RIPPLE at 0.290 mm from 5V_SW. Treat projected overlap on a different layer as a coupling question. The [597 selected segments](review/cam-returns.csv) use actual IPC-labelled Gerber islands with drill openings, checked against the adjacent layer or nearest face for inner tracks. A centerline over a hole counts as uncovered. [Maps](review/Returns.pdf) show the gaps.
* [Hot path estimates](review/distribution.csv) include 8.974 mΩ from L151 plus 10 mΩ at R153 for each +3V3 endpoint. Each row assumes only its own load. The U801 output and R507 branches start at their own contacts. Add actual shared currents, contacts, switch loss and returns before predicting remote voltage.
* [Local monitor](review/monitor.csv) solves the static divider with 405.5/400 mV thresholds, ±5 mV shift, ±10 nA input bias and 20/200 mV asserted output. Rising assumes a saturated output and falling includes the R125/R126 load. These are assumed sensitivities at U123. [C206 decay](review/bleed.csv) uses ±20% capacitance and ±1% R168. Additional loads and switch states can change every time.
* [Flex-fuel timing](review/frequency-edges.csv) uses the periodic two-capacitor RC solution with a resistive 3.3 or 5 V source, 100 Ω through 10 kΩ, 100 to 2,000 pF cable, 50 and 150 Hz, and 10, 50 and 90% duty. The previous 100 kΩ R1214 and 27.4 kΩ R1213 missed 36 of 288 cases. The 33.2 kΩ R1213 study passed but raised the comparator input voltage during positive faults. E6 preserves the raw divider and uses 169 kΩ at R1214. It passed all 288 cases with ±0.4125% resistor spread. The model omits clamp conduction, comparator delays and harness interference.

[120 front-end trials](review/input.csv) passed with R101 at 11.374 and 12.100 kΩ, external model resistance 75 and 250.5 mΩ in addition to the behavioral FET, three control corners, two directions and five battery voltages. The article case uses 680 µF before scaling, 0.99 A load, 0.25 Ω harness and 1 ms ramp. 11.374 kΩ is a stress input outside the fitted 1% range. The [loss grid](review/load.csv) assumes 5 V conversion, 78 mΩ fuse and fixed 0.758 V diode drop. Its 100 ms square-pulse integral gives no fuse-clearing guarantee. Measure real input current and thermal rise before accepting the fuse.

## Sensors and interfaces

The [384 sensor trials](review/port.csv) gave 4.923475–5.087244 V at J704 under 0↔75 mA steps. The new NGSpice model uses the E6 single-path estimates, a 1 µs edge, fitted nominal divider center with an assumed ±25 mV shift, ceramic retention 35–100%, polymer 80–120%, two ESR additions, two eFuse resistances and two solver steps. Its PI gains are assigned at three frequencies and two damping ratios. It omits source interaction, real compensation, common return, harness, limiting, layout inductance and sensor dynamics. Confirm loop gain and load response with the actual converter. Do not transfer the archived phase margin to E5.

* **S08** [TPS26600 electrical characteristics](https://www.ti.com/lit/ds/symlink/tps2660.pdf) and [divider sweep](review/efuse.csv). With ±0.1% resistors and ±100 nA leakage, R503 at 36.5 kΩ gives 5.428–5.709 V OV trip and 5.034–5.243 V reset relative to RTN. The nominal 5.0197 V regulator setting leaves only 14 mV to the lowest reset threshold. A high regulator corner may require a further dip after a fault. A 37.4 kΩ trial lifts minimum reset to 5.131 V but maximum trip to 5.819 V. Keep the original BOM pending downstream absolute limits, RTN offset, temperature and recovery testing. At 120 kΩ the 85 mA minimum overload threshold at the specified 1 V differential leaves just 10 mA over 75 mA. Check inrush and full-load faults separately.
* **S09** uses the [TLV3012B reference](https://www.ti.com/product/TLV3012B), 1.223–1.260 V and ±17 mV of trial threshold shift. At 10 kΩ source resistance the [input crossing](review/frequency.csv) is 2.327–2.641 V. [Additional DC checks](review/flex-levels.csv) include opposing leakage at both comparator inputs. The worst modeled high and low margins are 23.68 and 232.44 mV at the comparator, including up to 500 nA per input. This exercise cannot identify the Hachi output driver or prove absolute maximum ratings in a fault. Measure the source first. R1218 bleeds OIL_5V. It does not pull up J706.3.
* [Analog sensitivity](review/analog.csv) uses only initial resistor limits and the nominal first pole. A 1 nA leakage current into the divider is about 1 mV input equivalent. Check contamination, settling across channel changes, offset, temperature and actual end-to-end calibration. [I²C rise time](review/rise.csv) uses 0.8473 RC with 2.222 kΩ. At 159 pF it consumes almost all 300 ns.
* [Firmware rebuild](review/rebuild.json) used profile 6 and harness 2. Service binaries were preserved. Test GPIO16 PPS, GPIO37 port fault, GPIO48 rail good and GPIO2 USB on hardware. Exercise listen-only startup and a transient SD timeout separately from irrecoverable errors. No firmware retry policy changed.

## Installation qualification

Agree mounting zone, enclosure, duty cycle, loom length and allowed interruption with the car integrator. Log temperature at the fuse, diode, converters and capacitors during cold startup and hot enclosure soak. Repeat restart, simultaneous SD and radio operation, all sensor channels and silent CAN during conducted disturbances. Define source impedance, pulse polarity, exposure, repetition and permitted performance with the tester before transient and contact-discharge work. Check USB both ways and GNSS acquisition with the enclosure closed. Verify harness retention, board strain, IMU bias and connector continuity before and after vibration. Stop for uncontrolled heating, data corruption, bus transmission, unexpected resets or failure to recover. Preserve raw evidence by serial, calibration, loom and PCB hash. No compliance or automotive qualification claim is made.


## Switch protection and sensor validity

U501 pins 6, 8 and 17 share OIL_EFUSE_RTN. Pin 9 uses board ground. MODE is tied to RTN. The [TPS26600 specifications](https://www.ti.com/lit/ds/symlink/tps2660.pdf) give active limiting with automatic retry, 85–115 mA with 120 kΩ at the stated 1 V differential, 4–5.5 µA dV/dt drive and 23.75–25.5 V/V gain. The 512 ms retry interval follows thermal recovery. A repeat fault can last longer. The [charge calculation](review/efuse-charge.csv) varies C501 retention, output ceramics, C507 and 0 or 100 µF external load. At 75 mA total, the smallest margin to 85 mA was 5.79 mA. This omits leakage, cable inductance, dynamic loads and hot plug. The limit is specified at one voltage drop. Do not extrapolate it to a guaranteed short-circuit waveform.

The existing OV divider can require a drop below 5.034 V to reset, below the high end of the normal voltage window. The trial value would also increase the maximum trip voltage. Preserve the fitted protection threshold pending the downstream sensor voltage rating. Include a controlled power cycle in FA33. The [ADC driver](firmware-source/firmware/rev1/cca_telemetry/src/ads112c04.cpp) checks both rail inputs before acquisition and again during sample processing. Confirm fault propagation to all reported and recorded channels with a real short and recovery.

## Layout checks and drawings

The [class table](qualification/classes.csv) covers all 278 nets. [104 parallel records](qualification/parallel-review.csv) include segmented runs, with intentional differential neighbors classified separately. The [switch review](qualification/switch-review.csv) includes 3V3_BOOT and shows the nearest projected features and resulting tests. The nominal [39 corner windows](qualification/nominal-corners.csv) use the actual film unions on a 1 µm grid with an additional 25 µm radius opening sensitivity. This is a digital inspection, with no claim about the supplier's etched profile or impedance. See the [copper difference](review/film-delta.csv), [corner sheets](review/Corners.pdf) and [pair delays](review/pair.csv).

The [service views](qualification/Service.pdf) use the [Molex housing](https://www.molex.com/content/dam/molex/molex-dot-com/products/automated/en-us/salesdrawingpdf/430/43025/430250800_sd.pdf) and [header](https://www.molex.com/content/dam/molex/molex-dot-com/products/automated/en-us/salesdrawingpdf/430/43045/430451000_sd.pdf) drawings. Check actual keying before connection. The [placement index](qualification/cross-check.csv) includes hidden references. The [drawing check](qualification/displayed-values.csv) compares supplementary printed labels against native values and their PDF pages.

### Drawing spot checks

J706 cavity 3 carries the raw frequency signal to R1211. R1212 reaches the comparator noninverting input. The 169 kΩ and 100 kΩ reference pair terminates on the inverting input. C131 and C136 positive pads tie to 5V_SOURCE. Their negative pads return separately through R131 and R136. C507 has pad 1 on OIL_5V and pad 2 on ground. U122 pin 4 is the cathode.

The eight [Kingbright APT1608SGC](https://www.digikey.com/en/products/detail/kingbright/APT1608SGC/1747519) indicators are green. Check the cathode at pad 1. D401 and D601 have grounded cathodes. Read the legend and blink state to identify a channel. Check actual assembled polarity, visibility and markings at FA31.
