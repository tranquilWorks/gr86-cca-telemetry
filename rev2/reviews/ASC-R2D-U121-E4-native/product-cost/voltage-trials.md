# Voltage trials before selecting the pilot board

**The E4.30 auxiliary switch exceeds its 60 V rating in simulation.** Nine of ten native startup cases passed the switch voltage and current checks. At −40 °C and a 3.8 V protected input, the fully discharged supply briefly drove the switch to 71.18 V. It enabled once and completed the 8.05 ms simulation. This is a startup stress case. Normal operation uses the loaded-MAIN supply requirement. The 44 forced-switching passes and the two high-input startup passes are retained. [Per-case measurements](switch-stress.csv) · [Circuit files, logs and input identities](switch-stress-replay.zip)

At 20.173 V input the frequency-dependent RF winding model gave 59.25 V cold and 56.51 V hot. A separate dual-diode clamp and revised damping network gave 50.17 V cold and 52.12 V hot there. Those two measurements apply only to the alternate circuit at high input. The E4.30 CAD still contains the original network. Four joined main/auxiliary cold-start simulations stopped before 0.7 ms, short of the 6 ms startup check. The released native design review also identifies the 26 open connections. [Native E4.30 review](../reset-monitor/floating-driver/e4-30/README.md)

In 24 separately powered main-regulator simulations, all 456 measured switching cycles had more than 7 V between BST and SW. The minimum was 7.021 V and TP122 ranged from 4.922 to 4.999 V. The 7 V is a gate-driver timing condition inside the circuit. The logger output target is 5 V. These tests start with stored charge. They do not establish a discharged board startup. Each case includes its exact schematic-bound input, vendor model, solver settings and log. [Cycle-window results](warm-main.csv) · [Replay fixtures](warm-main-replay.zip)

### Attempts to reduce the switch stress

A 150 pF / 15 Ω series snubber lowered the 3.8 V cold peak from 72.83 V to 57.73 V in a matched 3 ns simulation. At 20.173 V and 125 °C it raised switch current from 3.58 A to 3.91 A, over the 3.60 A limit. The 330 pF / 15 Ω alternative reached 3.81 A hot. The alternate two-diode clamp also failed at 3.8 V cold, reaching 64.91 V and 0.665 A in its more heavily loaded diode. Neither change clears the tested envelope. [Paired measurements](clamp-stress.csv) · [Decks and solver logs](switch-stress-replay.zip)

A reroute brought the missing connections down to 24 but left 35 dangling tracks and two copper-rule violations in prohibited areas. The design of record still has 26 opens. The archive includes the native KiCad DRC for the rejected routing trial. [DRC and switch fixtures](switch-stress-replay.zip)

## Lower-cost E3 circuit

A 16.8 kΩ timing resistor, a lower-drop freewheel diode model, and a separate undervoltage detector preserve the other project interfaces in this trial. Nine selected operating cases passed at an assumed 0.65 V diode drop. At 0.75 V, two of those nine exceeded the 1 MHz limit. The assumed diode drop, detector thresholds, delay, and sink resistance still need to correspond to actual components over temperature.

The short-capacitor, 50 ns detector trial kept every falling pulse within 1 µs at the first 60 sag settings. Moving the same voltage drop through 21 switching phases then produced two failures in 126 tests. The longest programmed pulse was 1,125.0 ns. Holding the event at the same wall time while refining the timestep changed its switching phase. A fine repeat at that instant alone cannot clear the failure.

Sensing ahead of R110 and adding 22 µF **effective** input capacitance reduced the worst pulse in the 8 V starting group from 1,074.2 to 1,002.2 ns. One of 96 phases/load-floor combinations in that group still exceeded 1 µs. The matched 16 V groups passed. This tests a component sensitivity and does not establish the added capacitance at bias, an actual detector delay or a hardware remedy. E3 remains an engineering comparison. [Complete sweeps, original inputs and code changes](compact-power-trials.zip) · [Cost comparison](README.md)

At 16.9 kΩ and 0.75 V forward drop, the 47 µF effective hold-up trial passed 320 sampled sag phases across the two initial voltages, sag depths, loads and time steps. Its longest programmed pulse was 985.71 ns. Adding capacitor parasitics reproduced the timing violation. At 30 mΩ and 2 nH, 2 of 144 samples exceeded 1 µs, reaching 1,054.02 ns. At 4 mΩ and 0.5 nH, 1 of 144 exceeded the limit at 1,033.54 ns. A separate 73-case test of steady regulation and load changes passed with 30 mΩ / 2 nH, with TP122 between 4.911 and 5.098 V. These results assume 7.89 V falling and 7.96 V rising thresholds, a 20 ns detector and a 40 Ω pull-down. Each sampled brownout is a simulation, and the 73 cases cover selected boundaries in the issued regression. [Per-case CSVs and replay code](compact-power-trials.zip)

### Input filter and enable trials

With an additional 68 mΩ in the protected feed, 4.7 µF effective and a 20 ns supervisory response, a coarse screen passed. Stepping the start of the voltage drop through a whole switching cycle at 1.25 ns intervals found 5 failures in 1,440 phases. Refining the timestep and phase spacing to 0.625 ns found 11 in 2,880, with a worst pulse of 1,009.14 ns. Increasing the capacitance to 47 µF also failed. The saved program runs each incident from the same settled circuit state and preserves the input voltage, feed current and worst pulse during the first 100 µs. [Phase counts and worst cases](phase-grid-summary.csv) · [Individual phases and executable sources](compact-power-trials.zip)

Adding a 330 nH series inductor with 9 mΩ winding and conductor resistance held all 40 selected pulses within 979 ns with a 100 ns detector. In the severe local short-to-ground test, the linear model then predicted −1.98 V at the regulator and 60.76 A reverse winding current with 47 µF of hold-up. At 264 nH with only the native capacitors it predicted −5.59 V. Those currents exceed the range where the candidate winding retains its inductance. The 12 harness-level protection events with a steady load proxy all recovered within 0.25 V, and the highest predicted protected input was 20.26 V. The harness tests and the local pin-short tests impose different source impedances. The filter needs a credible nonlinear-current and negative-clamp result before adoption. [Candidate winding ratings](https://www.coilcraft.com/en-us/products/power/shielded-inductors/molded-inductor/xgl/xgl4020/xgl4020-331/) · [Regulator pin ratings](https://www.ti.com/lit/ds/symlink/lm5013-q1.pdf#page=4) · [Filter and protection replay](compact-power-trials.zip)

A 24 pF capacitor from the protected feed ahead of R110 to EN, with 100 pF from EN to ground, improved the immediate response. All 4,320 phases of the 8 V to 0, 6.5 and 7.5 V drops passed with an instantaneous IC response. Allowing 20 ns between the EN threshold crossing and inhibited switching produced 17 failures in 1,440 phases of the 8 V to zero drop, peaking at 1,058.74 ns. With the 4.7 µF / 68 mΩ input change, six phases still exceeded the limit, reaching 1,009.15 ns. TI specifies the enable thresholds. This screen has no guaranteed maximum for the internal delay, and the 20 ns value is a sensitivity assumption. The assembled part would need a measured or manufacturer-bounded response across the specified corners. Neither capacitor change qualifies E3. [Phase counts, including the nonzero floors](phase-grid-summary.csv) · [TI LM5013-Q1](https://www.ti.com/lit/ds/symlink/lm5013-q1.pdf)

To replay the compact trial, extract its archive in an empty directory and run the commands below. The first script also retains the earlier slow detector and original-capacitor failures. Native switch-stress cases can be replayed with ngspice 45.2 by running `ngspice -b test.cir` inside the selected case directory with its saved startup options.

```sh
c++ -O3 -std=c++17 controller.cpp -o controller
python3 screen.py ASC-R2D-U121 e3.xml .
python3 phases.py ASC-R2D-U121 e3.xml .
python3 upstream.py ASC-R2D-U121 e3.xml .
python3 hold_up.py ASC-R2D-U121 e3.xml .
c++ -O3 -std=c++17 filter/controller.cpp -o filter/controller
python3 filter/series.py ASC-R2D-U121 e3.xml filter 1.25 30 2
python3 filter/series.py ASC-R2D-U121 e3.xml filter 1.25 4 .5
python3 filter/regulation.py ASC-R2D-U121 e3.xml filter
python3 filter/feed.py ASC-R2D-U121 e3.xml filter 330 9 100 47
python3 filter/protection/screen_inputs.py 330 9 filter/protection "$(command -v ngspice)"
c++ -O3 -std=c++17 filter/dense-controller.cpp -o filter/dense-controller
python3 filter/dense_phases.py ASC-R2D-U121 e3.xml filter 1.25 0 .99 68 4.7 20
python3 filter/dense_phases.py ASC-R2D-U121 e3.xml filter .625 0 .99 68 4.7 20
c++ -O3 -std=c++17 filter/compensation/controller.cpp -o filter/compensation/dense-controller
python3 filter/compensation/dense_phases.py ASC-R2D-U121 e3.xml filter/compensation 1.25 0 .99 0 0 100 8 24 20
python3 filter/check_sweeps.py filter
```
