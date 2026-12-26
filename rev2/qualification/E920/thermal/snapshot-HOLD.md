# Native thermal snapshot · engineering HOLD

The [CAD fingerprint](geometry-HOLD.csv) covers 4994 traces, 903 vias and 99 zones. See the [model and external requirements](README.md).

## Input and branch margins

* [Hot DC path](supply-HOLD.csv) from Q1103.3 to U1101.1 reaches 25.065 mΩ.
* [Cold pickup](main-HOLD.csv) needs up to 11.941710 V at the harness boundary. Minimum local trip is 8.2375 V. The 12 V worst-drop model leaves 10.68880 V.
* [Display turn-on](display-HOLD.csv) needs up to 11.561445 V. Remote floor 8.0515 V, minimum rising UV gap 1.2714 V, OV gap 0.1502 V.
* [F101 RMS margin](loaded-HOLD.csv) at 12 V, 0.72 V rectifier, 80% conversion, 50 mA ripple and concurrent peak drops is +22.805 mA at sustained 930 mA, +3.203 mA including an 800 mA input interval of 150 ms per two seconds, and +35.206 mA for the same pulse with 869.511 mA fitted demand. This calculation cannot qualify repetition or clearing.

## Heat-flow sensitivities

At 60 °C ambient, 7.256 W simultaneous fitted stress, 0.5 mm grid and 7628B strip conduction. All temperatures are °C. U121 and U151 include typical junction-to-bottom paths. U201 is a pad probe and requires a separate air measurement. C162 includes 100 K/W additional local heating, up to 80 mΩ and the worst modeled write.

| Film W/m²K | F101 | F1101 | D1111 lead | U121 | U121 spare to 43.4 K/W | U151 | U201 pad | C162 | C407 pad |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 5 | 151.51 | 164.01 | 185.31 | 179.79 | -61.95 | 182.80 | 162.23 | 148.06 | 146.80 |
| 10 | 108.81 | 120.11 | 141.41 | 137.52 | -24.78 | 139.81 | 120.52 | 105.09 | 103.86 |
| 20 | 86.00 | 95.66 | 116.85 | 115.01 | -4.98 | 116.77 | 98.74 | 82.55 | 81.37 |
| 35 | 75.41 | 83.49 | 104.44 | 104.32 | 4.42 | 105.94 | 88.78 | 72.60 | 71.51 |
| 60 | 69.11 | 75.62 | 96.10 | 97.47 | 10.44 | 99.22 | 82.76 | 67.10 | 66.12 |

At h = 20 the [D1111 model](sinks-HOLD.csv) permits 0.704 V under equal terminal heat and the existing 100 °C lead gate, or 1.014 V at h = 35. The lower-duty h = 20 lead proxy is 91.62 °C. At full duty the alternate area interpolation gives 106.81 °C. The 0.1 W/K per-region supplemental path gives 97.71 °C at equal split. A 75% cathode share under that path gives 109.30 °C. Check the actual heat split and package.

Connected top copper occupies 24.22 and 30.02 mm² in the D1111 8 × 8 mm regions and 44.83 mm² in total on R165. The C162 event-peak-as-steady stress reaches 84.25 °C at h = 20 and 106.79 °C at h = 10 against 105 °C. Plated-barrel sensitivity at F1.3 is 92.53 °C around the rim versus 92.69 °C with all vertical wall conductance at one mesh site. The single-point control can strand heat on the far side of the hole. Check connector body, mating contacts and temperatures under simultaneous load.

Do not approve an enclosure or duty profile from this screen. Test the actual hot circuit, harness and cooling path with uncertainty included.

## Trigger-current sensitivity

Keep 12 V at the harness boundary, 0.72 V D101, 80% efficiency, 1.65× copper stress, 50 mA ripple and a hypothetical 150 ms at 800 mA every two seconds. The [additional check](additional-HOLD.csv) stacks explicit 16 V pickup loads and control dissipation. A negative value forbids that combination. The inferred maximum duration observes RMS alone.

| Terms | Converter mA | Extra input mA | Converter allowance W | F101 spare mA | Allowed ms per 2 s | Minimum F1 V |
|---|---:|---:|---:|---:|---:|---:|
| monitor | 869.511 | 11.218 | 0.10 | +35.013 | 385.24 | 11.2568 |
| monitor | 871.181 | 11.218 | 0.10 | +34.134 | 380.21 | 11.2756 |
| monitor | 930.000 | 11.218 | 0.10 | +3.008 | 173.49 | 11.9364 |
| gate | 869.511 | 17.234 | 0.10 | +29.698 | 354.28 | 11.3634 |
| gate | 871.181 | 17.234 | 0.10 | +28.817 | 349.01 | 11.3824 |
| gate | 930.000 | 17.234 | 0.10 | -2.358 | 131.08 | 12.0503 |
| full burden | 869.511 | 17.234 | 0.20 | +21.415 | 302.97 | 11.5415 |
| full burden | 871.181 | 17.234 | 0.20 | +20.532 | 297.26 | 11.5605 |
| full burden | 930.000 | 17.234 | 0.20 | -10.718 | 60.10 | 12.2284 |

## Candidate thermal paths

This [joint lid sensitivity](lid-HOLD.csv) holds 60 °C air and display demand of 0.750 A at 1.15 V. Use both power profiles and all seven heat splits from 0 to 100% cathode. The rear pads see the indicated effective contact coefficient and a single shared plate. Top path figures include each package, dielectric, fit and local spreading. Device spare is the lowest temperature headroom among the screened devices. The separate U121 entry checks its 43.4 K/W screening value. These paths are unmeasured.

| Film W/m²K | Rear W/m²K | Plate K/W | U201 K/W | D1111 K/W | Conditional | Limiting device | Device spare K | U121 spare K/W |
|---:|---:|---:|---:|---:|---:|---|---:|---:|
| 10 | 3000 | 2 | 35 | 35 | 0/14 | C407 | -3.818 | -5.819 |
| 20 | 3000 | 2 | 35 | 35 | 14/14 | U201 | +4.055 | +2.263 |
| 20 | 3000 | 2 | 35 | 50 | 14/14 | U201 | +4.104 | +2.249 |
| 20 | 3000 | 2 | 35 | 75 | 12/14 | D1111 | -0.834 | +2.232 |
| 20 | 3000 | 2 | 100 | 100 | 0/14 | D1111 | -5.709 | +1.943 |
| 20 | 5000 | 1 | 35 | 75 | 14/14 | D1111 | +0.812 | +3.563 |
| 35 | 3000 | 2 | 100 | 75 | 14/14 | U201 | +2.500 | +7.456 |
| 35 | 3000 | 2 | 100 | 100 | 12/14 | D1111 | -1.097 | +7.460 |
| 60 | 3000 | 2 | 100 | 100 | 14/14 | D1111 | +2.676 | +11.743 |

## Optional extra contacts

Each [configuration](extra-path-HOLD.csv) adds the first N [insulated bosses](extra-contact-HOLD.csv) in order. All share the same plate. The device paths from the module can and diode to the plate are 35 and 50 K/W. The same 14 upper-load cases apply. Area is the ideal outside surface coupled directly to 60 °C ambient if the external film equals the internal one and there are no other heat sources or path losses. Allow for fin efficiency, other loads, air temperature rise, isolation, compression and enclosure spreading in a build. All options remain conditional on mechanical, electrical and thermal qualification.

| Added | Film W/m²K | Pad W/m²K | Plate K/W | Ideal cm² | Conditional | Limiting device | Device spare K | U121 spare K/W |
|---:|---:|---:|---:|---:|---:|---|---:|---:|
| 2 | 5 | 3000 | 2 | 1000 | 0/14 | C407 | -13.058 | -8.423 |
| 2 | 5 | 5000 | 1 | 2000 | 0/14 | C407 | -7.582 | -3.068 |
| 2 | 10 | 3000 | 2 | 500 | 0/14 | C407 | -1.979 | -1.739 |
| 2 | 10 | 5000 | 1 | 1000 | 14/14 | C407 | +0.964 | +1.698 |
| 2 | 20 | 3000 | 2 | 250 | 14/14 | U201 | +4.001 | +4.505 |
| 2 | 20 | 5000 | 1 | 500 | 14/14 | U201 | +5.613 | +6.488 |
| 3 | 5 | 3000 | 2 | 1000 | 0/14 | C407 | -9.036 | -8.067 |
| 3 | 5 | 5000 | 1 | 2000 | 0/14 | U201 | -3.495 | -2.706 |
| 3 | 10 | 3000 | 2 | 500 | 0/14 | U201 | -1.620 | -1.574 |
| 3 | 10 | 5000 | 1 | 1000 | 14/14 | U201 | +1.211 | +1.886 |
| 3 | 20 | 3000 | 2 | 250 | 14/14 | U201 | +3.989 | +4.554 |
| 3 | 20 | 5000 | 1 | 500 | 14/14 | U201 | +5.620 | +6.556 |
| 4 | 5 | 3000 | 2 | 1000 | 0/14 | C407 | -7.705 | -2.998 |
| 4 | 5 | 5000 | 1 | 2000 | 0/14 | U201 | -2.639 | +2.447 |
| 4 | 10 | 3000 | 2 | 500 | 0/14 | U201 | -1.269 | +2.078 |
| 4 | 10 | 5000 | 1 | 1000 | 14/14 | U201 | +1.665 | +5.817 |
| 4 | 20 | 3000 | 2 | 250 | 14/14 | U201 | +4.066 | +7.023 |
| 4 | 20 | 5000 | 1 | 500 | 14/14 | U201 | +5.797 | +9.365 |
| 6 | 5 | 3000 | 2 | 1000 | 0/14 | U201 | -6.741 | -2.102 |
| 6 | 5 | 5000 | 1 | 2000 | 0/14 | U201 | -2.146 | +3.334 |
| 6 | 10 | 3000 | 2 | 500 | 0/14 | U201 | -1.123 | +2.560 |
| 6 | 10 | 5000 | 1 | 1000 | 14/14 | U201 | +1.899 | +6.357 |
| 6 | 20 | 3000 | 2 | 250 | 14/14 | U201 | +4.059 | +7.209 |
| 6 | 20 | 5000 | 1 | 500 | 14/14 | U201 | +5.855 | +9.617 |
| 6 | 5 | 1500 | 3 | 667 | 0/14 | U201 | -11.248 | -8.705 |
| 6 | 10 | 1500 | 3 | 333 | 0/14 | U201 | -3.756 | -1.697 |
| 6 | 20 | 1500 | 3 | 167 | 14/14 | U201 | +2.686 | +4.708 |

## Finite plate at h = 10 W/m²K

These [case boundaries](transfer-HOLD.csv) include coupled thermal interfaces. The module path is 35 K/W. Compare [pad impedance, travel and cooling area](CASE.md).

| Added | Pad W/m²K | Plate K/W | D1111 K/W | Conditional | Sink W | Limiting device | Device spare K | U121 spare K/W |
|---:|---:|---:|---:|---:|---:|---|---:|---:|
| 2 | 2500 | 1 | 50 | 0/14 | 3.707 | C407 | -1.188 | -0.763 |
| 2 | 2500 | 1 | 75 | 0/14 | 3.666 | D1111 | -2.989 | -0.807 |
| 2 | 2500 | 1.5 | 50 | 0/14 | 3.585 | C407 | -1.880 | -1.597 |
| 2 | 3000 | 1 | 50 | 1/14 | 3.791 | C407 | -0.565 | -0.039 |
| 2 | 3000 | 1 | 75 | 0/14 | 3.752 | D1111 | -2.738 | -0.076 |
| 2 | 3000 | 1.5 | 50 | 0/14 | 3.662 | C407 | -1.296 | -0.918 |
| 3 | 2500 | 1 | 50 | 0/14 | 3.759 | U201 | +0.509 | -0.554 |
| 3 | 2500 | 1 | 75 | 0/14 | 3.718 | D1111 | -2.990 | -0.597 |
| 3 | 2500 | 1.5 | 50 | 0/14 | 3.633 | U201 | -0.667 | -1.409 |
| 3 | 3000 | 1 | 50 | 14/14 | 3.843 | U201 | +0.720 | +0.165 |
| 3 | 3000 | 1 | 75 | 8/14 | 3.804 | D1111 | -2.742 | +0.129 |
| 3 | 3000 | 1.5 | 50 | 0/14 | 3.710 | U201 | -0.489 | -0.735 |
| 4 | 2500 | 1 | 50 | 14/14 | 3.981 | U201 | +1.038 | +3.455 |
| 4 | 2500 | 1 | 75 | 8/14 | 3.942 | D1111 | -2.981 | +3.430 |
| 4 | 2500 | 1.5 | 50 | 7/14 | 3.841 | U201 | -0.223 | +2.421 |
| 4 | 3000 | 1 | 50 | 14/14 | 4.060 | U201 | +1.230 | +4.167 |
| 4 | 3000 | 1 | 75 | 8/14 | 4.022 | D1111 | -2.744 | +4.148 |
| 4 | 3000 | 1.5 | 50 | 7/14 | 3.914 | U201 | -0.063 | +3.087 |
| 6 | 2500 | 1 | 50 | 14/14 | 4.128 | U201 | +1.299 | +4.080 |
| 6 | 2500 | 1 | 75 | 8/14 | 4.090 | D1111 | -2.939 | +4.059 |
| 6 | 2500 | 1.5 | 50 | 7/14 | 3.977 | U201 | -0.020 | +2.982 |
| 6 | 3000 | 1 | 50 | 14/14 | 4.205 | U201 | +1.484 | +4.771 |
| 6 | 3000 | 1 | 75 | 8/14 | 4.168 | D1111 | -2.712 | +4.755 |
| 6 | 3000 | 1.5 | 50 | 14/14 | 4.047 | U201 | +0.133 | +3.625 |
| 2 | 1500 | 1 | 50 | 0/14 | 3.435 | C407 | -3.128 | -3.080 |
| 2 | 1500 | 1 | 75 | 0/14 | 3.387 | D1111 | -3.851 | -3.150 |
| 2 | 1500 | 1.5 | 50 | 0/14 | 3.331 | C407 | -3.702 | -3.777 |
| 6 | 1500 | 1 | 50 | 14/14 | 3.867 | U201 | +0.666 | +1.752 |
| 6 | 1500 | 1 | 75 | 8/14 | 3.822 | D1111 | -3.721 | +1.711 |
| 6 | 1500 | 1.5 | 50 | 7/14 | 3.735 | U201 | -0.547 | +0.804 |

Retain [rejected orientation trials](orientation-HOLD.csv). Their mesh and cooling conditions differ from this table. Verify the actual assembly under the most adverse credible source, current, enclosure and vibration conditions. Both lots stay on HOLD.
