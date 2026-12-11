# Voltage trials before selecting the pilot board

**The E4.30 auxiliary switch exceeds its 60 V rating in simulation.** Nine of ten native startup cases passed the switch voltage and current checks. At −40 °C and a 3.8 V protected input, the fully discharged supply briefly drove the switch to 71.18 V. It enabled once and completed the 8.05 ms simulation. This is a startup stress case. Normal operation uses the loaded-MAIN supply requirement. The 44 forced-switching passes and the two high-input startup passes are retained. [Per-case measurements](switch-stress.csv) · [Circuit files, logs and input identities](switch-stress-replay.zip)

At 20.173 V input the frequency-dependent RF winding model gave 59.25 V cold and 56.51 V hot. A separate dual-diode clamp and revised damping network gave 50.17 V cold and 52.12 V hot there. Those two measurements apply only to the alternate circuit at high input. The E4.30 CAD still contains the original network. Four joined main/auxiliary cold-start simulations stopped before 0.7 ms, short of the 6 ms startup check. The released native design review also identifies the 26 open connections. [Native E4.30 review](../reset-monitor/floating-driver/e4-30/README.md)

## Lower-cost E3 circuit

A 16.8 kΩ timing resistor, a lower-drop freewheel diode model, and a separate undervoltage detector preserve the other project interfaces in this trial. Nine selected operating cases passed at an assumed 0.65 V diode drop. At 0.75 V, two of those nine exceeded the 1 MHz limit. The assumed diode drop, detector thresholds, delay, and sink resistance still need to correspond to actual components over temperature.

The short-capacitor, 50 ns detector trial kept every falling pulse within 1 µs at the first 60 sag settings. Moving the same voltage drop through 21 switching phases then produced two failures in 126 tests. The longest programmed pulse was 1,125.0 ns. Holding the event at the same wall time while refining the timestep changed its switching phase. A fine repeat at that instant alone cannot clear the failure.

Sensing ahead of R110 and adding 22 µF **effective** input capacitance reduced the worst pulse in the 8 V starting group from 1,074.2 to 1,002.2 ns. One of 96 phases/load-floor combinations in that group still exceeded 1 µs. The matched 16 V groups passed. This tests a component sensitivity and does not establish the added capacitance at bias, an actual detector delay or a hardware remedy. E3 remains an engineering comparison. [Complete sweeps, original inputs and code changes](compact-power-trials.zip) · [Cost comparison](README.md)

To replay the compact trial, extract its archive in an empty directory and run the commands below. The first script also retains the earlier slow detector and original-capacitor failures. Native switch-stress cases can be replayed with ngspice 45.2 by running `ngspice -b test.cir` inside the selected case directory with its saved startup options.

```sh
c++ -O3 -std=c++17 controller.cpp -o controller
python3 screen.py ASC-R2D-U121 e3.xml .
python3 phases.py ASC-R2D-U121 e3.xml .
python3 upstream.py ASC-R2D-U121 e3.xml .
```
