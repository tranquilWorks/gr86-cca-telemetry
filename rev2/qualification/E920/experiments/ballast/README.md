# Can a brief shunt protect U801 during host load release?

**Keep the card supply on hold.** The [issued port replay](../ten-mesh/TRANSFER.md) saw an excessive host-to-card recharge pulse when 457.93 mA of host demand ended in 100 ns with 183.67 mA still flowing to the card. The current maximum comes several microseconds later. The 244 mA feed limit, 50 mV host-to-card loss and 300 mV interruption limit are separate requirements.

[Study](study.py) preserves the eight- and seventeen-branch controller models and adds a one-way, current-limited sink. It compares direct feed sensing with a high-pass response to the terminal voltage at the host. The model integrates the sensor and actuator states, sink current through the chosen capacitor branch, inductive drop and accumulated charge. [Verification](verify.py) matches the unmodified waveforms against all 144 earlier service rows before comparing any remedy.

| Test | Worst spare to 244 mA | Worst spare to 50 mV | Largest added host peak |
|---|---:|---:|---:|
| [Eight branches](survey8-HOLD.csv), original service histories | −35.235 mA | −4.263 mV | 0 |
| Same histories, ideal local sink | +23.547 mA | +7.061 mV | 29.763 mA |
| [Seventeen branches](survey17-HOLD.csv), original service histories | −18.641 mA | −0.869 mV | 0 |
| Same histories, ideal local sink | +27.825 mA | +8.551 mV | 22.366 mA |

The ideal local sink assumes 95 S incremental transconductance, a 2 mV dead band, a 10 µs high-pass time constant, 120 ns sensing, 60 ns actuation and a 430 mA clamp. Its worst extra host load across the 101% pressure cases reaches 32.129 mA. The shifted sink misses by 1.679 mA on the seventeen-branch network. Simply sensing excessive feed leaves up to 120.169 mA excess there. [Eight-branch tuning](balance8-HOLD.csv) and [seventeen-branch tuning](balance17-HOLD.csv) compare 72 settings on two distinct histories per network. Respectively 33 and 47 of 144 observations still exceed 244 mA.

These results describe the response a physical circuit would need. Startup inhibition, voltage error, switching noise, delay, stability, additional rail draw and pulse energy must all be included. The ideal sink must not be used to remove a failed observation or to alter the fitted production list.

[Finite-drive check](../current-sink/README.md) replaces the ideal response with amplifier and transistor dynamics. All 44 finite-drive trials exceed the feed limit, including the low-storage condition with the card drawing 183.67 mA. Retain the failure and keep this circuit off the factory list.

From E920 use `"$CAM" -B experiments/ballast/verify.py` for the stored control match. Add `--full` to regenerate all 1,008 response rows with the C++ integrator.
