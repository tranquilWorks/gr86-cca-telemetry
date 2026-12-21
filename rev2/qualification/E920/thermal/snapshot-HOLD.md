# Native thermal snapshot · engineering HOLD

The [CAD fingerprint](geometry-HOLD.csv) covers 4702 traces, 869 vias and 99 zones. See the [model and external requirements](README.md).

## Input and branch margins

* [Hot DC path](supply-HOLD.csv) from Q1103.3 to U1101.1 reaches 25.065 mΩ.
* [Cold pickup](main-HOLD.csv) needs up to 11.941710 V at the harness boundary. Minimum local trip is 8.2375 V. The 12 V worst-drop model leaves 10.68880 V.
* [Display turn-on](display-HOLD.csv) needs up to 11.561445 V. Remote floor 8.0515 V, minimum rising UV gap 1.2714 V, OV gap 0.1502 V.
* [F101 RMS margin](loaded-HOLD.csv) at 12 V, 0.72 V rectifier, 80% conversion, 50 mA ripple and concurrent peak drops is +22.805 mA at sustained 930 mA, +3.203 mA including an 800 mA input interval of 150 ms per two seconds, and +35.461 mA for the same pulse with 869.026 mA fitted demand. This calculation cannot qualify repetition or clearing.

## Heat-flow sensitivities

At 60 °C ambient, 7.202 W simultaneous fitted stress, 0.5 mm grid and 7628B strip conduction. All temperatures are °C. U121 and U151 include typical junction-to-bottom paths. U201 is a pad probe and requires a separate air measurement. C162 includes 100 K/W additional local heating, up to 80 mΩ and the worst modeled write.

| Film W/m²K | F101 | F1101 | D1111 lead | U121 | U121 spare to 43.4 K/W | U151 | U201 pad | C162 | C407 pad |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 5 | 150.95 | 163.51 | 184.81 | 178.40 | -60.79 | 181.69 | 159.85 | 146.77 | 146.66 |
| 10 | 108.57 | 119.92 | 141.22 | 136.58 | -23.99 | 139.16 | 118.71 | 104.31 | 104.20 |
| 20 | 85.91 | 95.60 | 116.79 | 114.37 | -4.44 | 116.40 | 97.34 | 82.06 | 81.94 |
| 35 | 75.38 | 83.47 | 104.42 | 103.85 | 4.81 | 105.71 | 87.63 | 72.23 | 72.10 |
| 60 | 69.10 | 75.62 | 96.10 | 97.12 | 10.74 | 99.09 | 81.80 | 66.81 | 66.66 |

At h = 20 the [D1111 model](sinks-HOLD.csv) permits 0.706 V under equal terminal heat and the existing 100 °C lead gate, or 1.015 V at h = 35. The lower-duty h = 20 lead proxy is 91.61 °C. At full duty the alternate area interpolation gives 106.73 °C. The 0.1 W/K per-region supplemental path gives 97.70 °C at equal split. A 75% cathode share under that path gives 109.29 °C. Check the actual heat split and package.

Connected top copper occupies 24.22 and 30.02 mm² in the D1111 8 × 8 mm regions and 44.83 mm² in total on R165. The C162 event-peak-as-steady stress reaches 84.03 °C at h = 20 and 106.28 °C at h = 10 against 105 °C. Plated-barrel sensitivity at F1.3 is 92.37 °C around the rim versus 92.52 °C with all vertical wall conductance at one mesh site. The single-point control can strand heat on the far side of the hole. Check connector body, mating contacts and temperatures under simultaneous load.

Do not approve an enclosure or duty profile from this screen. Test the actual hot circuit, harness and cooling path with uncertainty included.

## Trigger-current sensitivity

Keep 12 V at the harness boundary, 0.72 V D101, 80% efficiency, 1.65× copper stress, 50 mA ripple and a hypothetical 150 ms at 800 mA every two seconds. The [additional check](additional-HOLD.csv) stacks explicit 16 V pickup loads and control dissipation. A negative value forbids that combination. The inferred maximum duration observes RMS alone.

| Terms | Converter mA | Extra input mA | Converter allowance W | F101 spare mA | Allowed ms per 2 s | Minimum F1 V |
|---|---:|---:|---:|---:|---:|---:|
| monitor | 869.026 | 11.218 | 0.10 | +35.268 | 386.69 | 11.2514 |
| monitor | 870.696 | 11.218 | 0.10 | +34.389 | 381.68 | 11.2701 |
| monitor | 930.000 | 11.218 | 0.10 | +3.008 | 173.49 | 11.9364 |
| gate | 869.026 | 17.234 | 0.10 | +29.954 | 355.80 | 11.3579 |
| gate | 870.696 | 17.234 | 0.10 | +29.073 | 350.54 | 11.3769 |
| gate | 930.000 | 17.234 | 0.10 | -2.358 | 131.08 | 12.0503 |
| full burden | 869.026 | 17.234 | 0.20 | +21.671 | 304.62 | 11.5360 |
| full burden | 870.696 | 17.234 | 0.20 | +20.788 | 298.93 | 11.5550 |
| full burden | 930.000 | 17.234 | 0.20 | -10.718 | 60.10 | 12.2284 |

## Candidate thermal paths

This [joint lid sensitivity](lid-HOLD.csv) holds 60 °C air and display demand of 0.750 A at 1.15 V. Use both power profiles and all seven heat splits from 0 to 100% cathode. The rear pads see the indicated effective contact coefficient and a single shared plate. Top path figures include each package, dielectric, fit and local spreading. Device spare is the lowest temperature headroom among the screened devices. The separate U121 entry checks its 43.4 K/W screening value. These paths are unmeasured.

| Film W/m²K | Rear W/m²K | Plate K/W | U201 K/W | D1111 K/W | Conditional | Limiting device | Device spare K | U121 spare K/W |
|---:|---:|---:|---:|---:|---:|---|---:|---:|
| 10 | 3000 | 2 | 35 | 35 | 0/14 | C407 | -3.715 | -5.371 |
| 20 | 3000 | 2 | 35 | 35 | 14/14 | U201 | +4.368 | +2.636 |
| 20 | 3000 | 2 | 35 | 50 | 14/14 | U201 | +4.416 | +2.623 |
| 20 | 3000 | 2 | 35 | 75 | 12/14 | D1111 | -0.805 | +2.607 |
| 20 | 3000 | 2 | 100 | 100 | 0/14 | D1111 | -5.681 | +2.307 |
| 20 | 5000 | 1 | 35 | 75 | 14/14 | D1111 | +0.831 | +3.920 |
| 35 | 3000 | 2 | 100 | 75 | 14/14 | U201 | +3.190 | +7.763 |
| 35 | 3000 | 2 | 100 | 100 | 12/14 | D1111 | -1.084 | +7.767 |
| 60 | 3000 | 2 | 100 | 100 | 14/14 | D1111 | +2.682 | +11.993 |

## Optional extra contacts

Each [configuration](extra-path-HOLD.csv) adds the first N [insulated bosses](extra-contact-HOLD.csv) in order. All share the same plate. The device paths from the module can and diode to the plate are 35 and 50 K/W. The same 14 upper-load cases apply. Area is the ideal outside surface coupled directly to 60 °C ambient if the external film equals the internal one and there are no other heat sources or path losses. Allow for fin efficiency, other loads, air temperature rise, isolation, compression and enclosure spreading in a build. All options remain conditional on mechanical, electrical and thermal qualification.

| Added | Film W/m²K | Pad W/m²K | Plate K/W | Ideal cm² | Conditional | Limiting device | Device spare K | U121 spare K/W |
|---:|---:|---:|---:|---:|---:|---|---:|---:|
| 2 | 5 | 3000 | 2 | 1000 | 0/14 | C407 | -12.400 | -8.067 |
| 2 | 5 | 5000 | 1 | 2000 | 0/14 | C407 | -6.849 | -2.763 |
| 2 | 10 | 3000 | 2 | 500 | 0/14 | C407 | -1.800 | -1.412 |
| 2 | 10 | 5000 | 1 | 1000 | 14/14 | C407 | +1.243 | +1.982 |
| 2 | 20 | 3000 | 2 | 250 | 14/14 | U201 | +4.341 | +4.803 |
| 2 | 20 | 5000 | 1 | 500 | 14/14 | U201 | +5.933 | +6.752 |
| 3 | 5 | 3000 | 2 | 1000 | 0/14 | U201 | -7.547 | -7.116 |
| 3 | 5 | 5000 | 1 | 2000 | 0/14 | U201 | -3.027 | -1.816 |
| 3 | 10 | 3000 | 2 | 500 | 0/14 | U201 | -1.269 | -0.954 |
| 3 | 10 | 5000 | 1 | 1000 | 14/14 | U201 | +1.594 | +2.496 |
| 3 | 20 | 3000 | 2 | 250 | 14/14 | U201 | +4.319 | +4.948 |
| 3 | 20 | 5000 | 1 | 500 | 14/14 | U201 | +5.965 | +6.949 |
| 4 | 5 | 3000 | 2 | 1000 | 0/14 | U201 | -6.711 | -2.294 |
| 4 | 5 | 5000 | 1 | 2000 | 0/14 | U201 | -2.146 | +3.106 |
| 4 | 10 | 3000 | 2 | 500 | 0/14 | U201 | -0.890 | +2.543 |
| 4 | 10 | 5000 | 1 | 1000 | 14/14 | U201 | +2.075 | +6.274 |
| 4 | 20 | 3000 | 2 | 250 | 14/14 | U201 | +4.420 | +7.326 |
| 4 | 20 | 5000 | 1 | 500 | 14/14 | U201 | +6.159 | +9.665 |
| 6 | 5 | 3000 | 2 | 1000 | 0/14 | U201 | -6.163 | -1.165 |
| 6 | 5 | 5000 | 1 | 2000 | 0/14 | U201 | -1.533 | +4.234 |
| 6 | 10 | 3000 | 2 | 500 | 7/14 | U201 | -0.665 | +3.221 |
| 6 | 10 | 5000 | 1 | 1000 | 14/14 | U201 | +2.400 | +7.029 |
| 6 | 20 | 3000 | 2 | 250 | 14/14 | U201 | +4.441 | +7.643 |
| 6 | 20 | 5000 | 1 | 500 | 14/14 | U201 | +6.264 | +10.075 |
| 6 | 5 | 1500 | 3 | 667 | 0/14 | U201 | -10.725 | -7.667 |
| 6 | 10 | 1500 | 3 | 333 | 0/14 | U201 | -3.344 | -1.006 |
| 6 | 20 | 1500 | 3 | 167 | 14/14 | U201 | +3.044 | +5.149 |

## Finite plate at h = 10 W/m²K

These [case boundaries](transfer-HOLD.csv) include coupled thermal interfaces. The module path is 35 K/W. Compare [pad impedance, travel and cooling area](CASE.md).

| Added | Pad W/m²K | Plate K/W | D1111 K/W | Conditional | Sink W | Limiting device | Device spare K | U121 spare K/W |
|---:|---:|---:|---:|---:|---:|---|---:|---:|
| 2 | 2500 | 1 | 50 | 0/14 | 3.691 | C407 | -0.976 | -0.442 |
| 2 | 2500 | 1 | 75 | 0/14 | 3.650 | D1111 | -2.955 | -0.486 |
| 2 | 2500 | 1.5 | 50 | 0/14 | 3.568 | C407 | -1.694 | -1.268 |
| 2 | 3000 | 1 | 50 | 7/14 | 3.775 | C407 | -0.333 | +0.271 |
| 2 | 3000 | 1 | 75 | 4/14 | 3.736 | D1111 | -2.705 | +0.234 |
| 2 | 3000 | 1.5 | 50 | 0/14 | 3.646 | C407 | -1.092 | -0.599 |
| 3 | 2500 | 1 | 50 | 14/14 | 3.830 | U201 | +0.871 | +0.139 |
| 3 | 2500 | 1 | 75 | 8/14 | 3.791 | D1111 | -2.959 | +0.099 |
| 3 | 2500 | 1.5 | 50 | 0/14 | 3.697 | U201 | -0.316 | -0.743 |
| 3 | 3000 | 1 | 50 | 14/14 | 3.914 | U201 | +1.089 | +0.836 |
| 3 | 3000 | 1 | 75 | 8/14 | 3.876 | D1111 | -2.717 | +0.803 |
| 3 | 3000 | 1.5 | 50 | 0/14 | 3.774 | U201 | -0.132 | -0.091 |
| 4 | 2500 | 1 | 50 | 14/14 | 4.044 | U201 | +1.426 | +3.983 |
| 4 | 2500 | 1 | 75 | 8/14 | 4.006 | D1111 | -2.954 | +3.960 |
| 4 | 2500 | 1.5 | 50 | 14/14 | 3.897 | U201 | +0.155 | +2.926 |
| 4 | 3000 | 1 | 50 | 14/14 | 4.123 | U201 | +1.624 | +4.676 |
| 4 | 3000 | 1 | 75 | 8/14 | 4.086 | D1111 | -2.723 | +4.658 |
| 4 | 3000 | 1.5 | 50 | 14/14 | 3.969 | U201 | +0.321 | +3.571 |
| 6 | 2500 | 1 | 50 | 14/14 | 4.207 | U201 | +1.779 | +4.825 |
| 6 | 2500 | 1 | 75 | 8/14 | 4.170 | D1111 | -2.912 | +4.807 |
| 6 | 2500 | 1.5 | 50 | 14/14 | 4.048 | U201 | +0.443 | +3.692 |
| 6 | 3000 | 1 | 50 | 14/14 | 4.283 | U201 | +1.971 | +5.496 |
| 6 | 3000 | 1 | 75 | 8/14 | 4.247 | D1111 | -2.692 | +5.482 |
| 6 | 3000 | 1.5 | 50 | 14/14 | 4.118 | U201 | +0.603 | +4.315 |
| 2 | 1500 | 1 | 50 | 0/14 | 3.419 | C407 | -2.977 | -2.720 |
| 2 | 1500 | 1 | 75 | 0/14 | 3.371 | D1111 | -3.811 | -2.789 |
| 2 | 1500 | 1.5 | 50 | 0/14 | 3.315 | C407 | -3.573 | -3.409 |
| 6 | 1500 | 1 | 50 | 14/14 | 3.947 | U201 | +1.118 | +2.554 |
| 6 | 1500 | 1 | 75 | 8/14 | 3.903 | D1111 | -3.673 | +2.517 |
| 6 | 1500 | 1.5 | 50 | 7/14 | 3.809 | U201 | -0.112 | +1.573 |

Retain [rejected orientation trials](orientation-HOLD.csv). Their mesh and cooling conditions differ from this table. Verify the actual assembly under the most adverse credible source, current, enclosure and vibration conditions. Both lots stay on HOLD.
