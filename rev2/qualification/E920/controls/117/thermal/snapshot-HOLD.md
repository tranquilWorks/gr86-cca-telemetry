# Native thermal snapshot · engineering HOLD

The [CAD fingerprint](geometry-HOLD.csv) covers 4707 traces, 876 vias and 98 zones. See the [model and external requirements](README.md).

## Input and branch margins

* [Hot DC path](supply-HOLD.csv) from Q1103.3 to U1101.1 reaches 24.477 mΩ.
* [Cold pickup](main-HOLD.csv) needs up to 11.939102 V at the harness boundary. Minimum local trip is 8.2396 V. The 12 V worst-drop model leaves 10.69627 V.
* [Display turn-on](display-HOLD.csv) needs up to 11.555714 V. Remote floor 8.0554 V, minimum rising UV gap 1.2725 V, OV gap 0.1502 V.
* [F101 RMS margin](loaded-HOLD.csv) at 12 V, 0.72 V rectifier, 80% conversion, 50 mA ripple and concurrent peak drops is +23.198 mA at sustained 930 mA, +3.554 mA including an 800 mA input interval of 150 ms per two seconds, and +35.786 mA for the same pulse with 869.026 mA fitted demand. This calculation cannot qualify repetition or clearing.

## Heat-flow sensitivities

At 60 °C ambient, 7.193 W simultaneous fitted stress, 0.5 mm grid and 7628B strip conduction. All temperatures are °C. U121 and U151 include typical junction-to-bottom paths. U201 is a pad probe and requires a separate air measurement. C162 includes 100 K/W additional local heating, up to 80 mΩ and the worst modeled write.

| Film W/m²K | F101 | F1101 | D1111 lead | U121 | U121 spare to 43.4 K/W | U151 | U201 pad | C162 | C407 pad |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 5 | 150.60 | 163.16 | 184.43 | 179.42 | -59.92 | 167.43 | 160.00 | 146.59 | 146.44 |
| 10 | 108.32 | 119.70 | 140.96 | 137.57 | -23.71 | 124.91 | 118.85 | 104.16 | 104.02 |
| 20 | 85.76 | 95.47 | 116.64 | 115.29 | -4.44 | 102.12 | 97.43 | 81.93 | 81.78 |
| 35 | 75.28 | 83.41 | 104.33 | 104.70 | 4.73 | 91.37 | 87.68 | 72.13 | 71.97 |
| 60 | 69.04 | 75.59 | 96.04 | 97.90 | 10.61 | 84.66 | 81.83 | 66.73 | 66.56 |

At h = 20 the [D1111 model](sinks-HOLD.csv) permits 0.709 V under equal terminal heat and the existing 100 °C lead gate, or 1.017 V at h = 35. The lower-duty h = 20 lead proxy is 91.54 °C. At full duty the alternate area interpolation gives 106.17 °C. The 0.1 W/K per-region supplemental path gives 97.55 °C at equal split. A 75% cathode share under that path gives 109.11 °C. Check the actual heat split and package.

Connected top copper occupies 24.22 and 30.02 mm² in the D1111 8 × 8 mm regions and 20.50 mm² in total on R165. The C162 event-peak-as-steady stress reaches 84.18 °C at h = 20 and 106.41 °C at h = 10 against 105 °C. Plated-barrel sensitivity at F1.3 is 90.37 °C around the rim versus 90.51 °C with all vertical wall conductance at one mesh site. The single-point control can strand heat on the far side of the hole. Check connector body, mating contacts and temperatures under simultaneous load.

Do not approve an enclosure or duty profile from this screen. Test the actual hot circuit, harness and cooling path with uncertainty included.
