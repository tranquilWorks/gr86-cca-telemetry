# Direct protected-input sensor supply · issue 256

**Decision — keep this an unfitted experiment.** A dedicated buck on 5V_VIN can move the sensor surge off R128. The LM5165-Q1 is promising for launch current and positive input transients. Its reference spread exceeds the remaining outlet window on the existing hot route under the 250 mΩ eFuse screen. Changing only the divider cannot establish compliance. The precision tracking regulator has more voltage margin, but its input withstand, thermal and shutdown constraints remain open.

The reported 644 mA vendor-model startup observation on the existing converter motivates this study. A peak on its own cannot establish a failure of the cycle-average or sliding-window current limit. The [A01 acquisition](../../inspection/LAUNCH.md) subtracts the two local bypass currents, integrates every complete cycle and every sliding 1 µs window, and includes uncertainty. Keep that 480 mA comparison on any replacement branch, the independent 930 mA R128 check and the F1/fuse limits. The changes below would require a new measurement map. No hardware, loads, inspection rules or firmware change here.

## Decision margins

The [native outlet model](../../buck/PORTS.md) protects **4.905–5.095 V** after a 5 mV guard. The thin 100 °C J704 path loses 46.162 mV with just the 75 mA shared load concentrated at that port. This includes U501 at 250 mΩ, R507 at 20.7 mΩ, 181.54 mΩ on SENSOR_REG, 15.60 mΩ on OIL_EFUSE_OUT, 146.59 mΩ to the outlet and 1.06 mΩ return. The 216 selected 256 step cases separately consume up to 53.173 mV on connection and 10.479 mV on release. Applying those costs to a different source is a sensitivity. Its transient response must be measured again.

The [TPS2660 table](https://www.ti.com/lit/ds/symlink/tps2660.pdf#page=8) lists 80–250 mΩ at **100 mA to 2 A**. The actual 75 mA case needs measured switch resistance over temperature and life. The J704 thin-copper loss is 38.662 mV at 150 mΩ, 43.162 mV at 210 mΩ and 46.162 mV at the existing 250 mΩ guard. Giving the full route both 0.85 mA and another 2 mA even at no load still leaves −2.036 mV in the ideal COT comparison. At ±850 ppm per arm and ±100 nA, COT can fund only 23.403 mV on the low side. **The thin path alone costs 27.412 mV even with an ideal switch.**

| Candidate | Signed outlet spare | Consequence |
|---|---:|---|
| LM5165 adjustable PFM, perfect divider, hot DC | −12.106 mV | Even zero U501 resistance leaves too much route loss |
| LM5165 adjustable COT, zero ripple, perfect divider, hot DC | −2.010 mV | Requires U501 below 197.17 mΩ before any other errors |
| Same COT with the whole incoming SENSOR_REG drop eliminated | +4.847 mV | Becomes −4.701 mV at ±850 ppm per arm and ±100 nA |
| LM5165 with TI's series-ripple approach, perfect divider, hot DC | −42.149 mV | The 20 mV FB design target costs about 82 mV p-p at the output |
| TPS7B8250, fixed 5 V, 256 step costs | −33.173 mV | Simple linear path lacks accuracy |
| TPS7B4254 plus REF3425, 256 step costs | +34.440 mV | Conditional extrapolation to gain 2.01. No divider tracking guarantee |

[DC paths](path-HOLD.csv) · [divider intervals](gain-HOLD.csv) · [fixed and tracking options](linear-HOLD.csv)

For the adjustable LM5165 the ideal gain must exceed (4.905 + loss)/1.205 and stay below 5.095/1.246 in PFM or 5.095/1.241 in COT. Those bounds allow just 22.348 or 42.200 mV loss. Each negative signed spare above is the remaining error **after** centering the divider to maximize the smaller margin. The two reference endpoints belong to independent corners. No individual part needs to span both to defeat a common resistor selection. The fixed LM5165X's 4.90–5.10 V table already consumes the whole unguarded window. See [TI LM5165-Q1 §§6.3–6.6 and 8.2.1](https://www.ti.com/lit/ds/symlink/lm5165-q1.pdf#page=6).

## What could justify another pass

* Seek a directly qualified reference and controlled ramp. The borrowed step costs require 4.958173–5.084521 V at the source, centered at 5.021347 V with only ±1.2581% for **all** source errors. [LM5168-Q1 p. 5](https://www.ti.com/lit/ds/symlink/lm5168-q1.pdf#page=5) misses by 14.271 mV even with ideal resistors. The [LMR36503MSCQRPERQ1 in FPWM](https://www.ti.com/lit/ds/symlink/lmr36503-q1.pdf#page=7) leaves just +0.250 mV ideally, then −11.027 mV with the signed ±110 nA stress and ±850 ppm arms. Its 1.95 ms fast 90% rise asks about 406 mA before load at 172.802 µF. Its 10 µF design example and tenfold guidance call for a separate large-bank stability study. [Other reference comparisons](alternative-HOLD.csv)
* The tracker is worth revisiting only with new surge protection, verified tracking at gain, an enabled ramp and a way to remove ADJ bias promptly. Power and area are material. The [circuit checks](CIRCUITS.md) give exact parts, feasible conditional numbers and the failed controls.
* Measure the existing launch and the [retained diode pressures](../../launch_study/README.md) first. If substitution is necessary, the [integration checks](INTEGRATION.md) identify the new source, fit, monitoring and fault evidence.

## Reproduce offline

From E920 run `python3 -B experiments/direct/verify.py` or `python3 -B experiments/direct/verify.py --full`. Both check the 15 input digests and reconstruct all 24 local tables byte for byte. Full mode also recomputes the current equilibrium by fixed-point iteration, crosses resistor signs, integrates the discharge independently, checks pulse charge and verifies the candidate placement offsets. Both use Python's standard library and a single process. `--root` selects an exact 256 input tree for a detached copy. Only an explicit `--write` regenerates these local CSVs. Every option remains on engineering HOLD.
