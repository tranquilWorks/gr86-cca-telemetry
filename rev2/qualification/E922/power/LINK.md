# Socket edges and timing

The two clock spans use [SN74LVC1G08](https://www.ti.com/lit/ds/symlink/sn74lvc1g08.pdf) U806 at the socket, powered by the socket itself. The second input forces LOW when U803 clears. Each launch now has a 56 Ω series resistor. The bidirectional [TMUX1511](https://www.ti.com/lit/ds/symlink/tmux1511.pdf) paths have 120 Ω each side, R823–826. Keep R801–805 on the card side and the clock pull-down on each span. No MCU pin change.

- [Clock](clock.csv) uses 2.25/2.08 mm launches lumped with pad inductance, then 20.06/16.96 mm total F.Cu including stubs. At 22 Ω, 26/336 trials exceed the 300 mV receiving guard. At 56 Ω, 0/336 exceed, worst 158 mV. Latest fall to 0.30 V after the card driver midpoint is 5.27 ns. Low and high pulses in this 45% source-duty model exceed 21 ns, slew ≤1.93 ns. Keep the asynchronous cut separate.
- [CMD and DAT0](command.csv) use full routed copper lengths including branches, 6.3 ps/mm, 51–78 Ω and a distributed loss model. Without damping 136/256 fail by excursion or recrossing. At 56 Ω both ends the model still sees 32.9 mA transient through a switch terminal. The 25 mA rating is continuous. The pilot also targets it on edges. At 120 Ω ±3.3%, peak ≤23.66 mA and RMS <6.1 mA over the 44 ns experiment. [Doubling section density](doubled.csv) retains the result. A [65 mV differential](droop.csv) with 3.25 or 3.46 V logic still gives no recrossing, <64 mV excursion and <5.54 ns slew. After adding R827, [2,048 transfers](drop130.csv) at 3.23 and 3.46 V host with host minus card at −25 or +130 mV bound the modeled −22.7 to +127.7 mV spread. The endpoints are deliberate independent stresses. No recrossing, peak ≤23.66 mA, excursion <127 mV and slew <5.54 ns. The 12 pF load is an adverse control beyond the 10 pF card limit. At 10 pF, summing 5.35 pF host, 6 pF switch, 1.6 pF vias, 1.35 pF socket/ESD, 0.75 pF lands and ≤5.85 pF trace gives ≤30.90 pF against 40 pF. Confirm installed values including instrumentation.
- Timing budget in ns for the [retained phase settings](../../E921/recorder/README.md#sd-clock-controls). Use 1.672 + 3.600 + 2.508 = 7.780 late rising clock, zero earliest. Reserve 2 ns for combined aperture, skew and uncertainty. At 20.1 MHz, take 45% of the 49.751 ns period to each adjacent launch. TX setup and hold after the reserve are ≥22.387 − 9.303 − 2 and ≥22.387 − 7.78 − 2. At 10.05 MHz use a drive delay of 25/1.005 ns. At 321.6 kHz, the earliest 15.625/1.005 ns delayed launch leaves 5.76 ns hold without crediting data flight. Check ≥5 ns both sides. At 20.1 MHz the RX residual is ≥49.751 − 7.780 − 14 − 6.189 − 19.48 − 2 = **0.302 ns**. This stacks a full second launch path on the gate specification. For 80 MHz APB ±0.5%, duty 45–55%, maximum synchronizer delay is 1.55 × 12.5 / 0.995 ns. Even zero card delay and zero flight leave ≥5.59 − 2 ns hold. The lower speeds have longer receive windows including 50 ns identification response. Verify the actual MCU aperture, jitter and card on both ends under temperature. A larger aperture, later edge or different phase can use up the entire reserve.

## Supply interruption while recording

A fixed cutoff allowed the host to rise while the card fell. U804B now compares J801.4 × 12/13 on pin 5 to host × 33/37.64 on pin 6. R816/R817 are 1 and 12 kΩ. R828/R814/R815 are 4.64, 18 and 15 kΩ. This trips near **94.98% of host**. C812 is 100 pF C0G on SD_TRACK. Its nominal 4.07 kΩ source gives 407 ns. Measure the host at R828.1, the card between J801.4 and J801.6 and the switch input across C801. The old R814.1 and U804.6 probe meanings have changed.

U804A still checks logic independently against [U805](https://www.ti.com/lit/ds/symlink/tlv431.pdf) on pin 2. Nominal threshold is 1.24 × 37.64/15 = 3.112 V. Use 1.224–1.259 V, ±4 mV dynamic and ±5 mV differential allowance. Opposing resistor extremes at ±0.52% give 3.030–3.202 V, at ±1.0125% give 3.012–3.221 V. Check reference current, tracking on both slopes, transients and actual comparator bias. The lowest host voltage in the powered step replay is 3.233 V including the 5 µs lag stress.

The [cut replay](cut.cpp) uses the [A08 interruption conditions](../../E921/inspection/CARD_SAG.md). It models a conducting 183.67 mA load, ideal switch opening, 88/183.67/244/248 mA afterwards, two stationary host loads and 25 release offsets. The host falls from 473.93 × 1.01 to 16 mA in 90 or 110 ns. Cross 8 and 8.16 µF fixtures with separate 12 and 40 µF installed cases, 0.1/0.5/3/5 µs source lag, 0.365–0.99 µs tracking filters and 0.022–0.300 µs card sensing. Oppose divider errors at ±1.0125% in both directions and include nominal. Keep 800 ns after the first downward −5 mV crossing plus 20 ns timing uncertainty. Reserve 1 mV on each supply measurement.

- [Results](cut.csv) at 4 and 2 ns each covered 331,776 combinations with zero early trips, recrossings or voltage-window failures. The smallest armed differential after allowance was 35.30 mV. Maximum delivery drop was 42.164 mV, peak current 296.70 mA. Maximum absolute separation through isolation was 239.452 mV, with ≥1.426 µs to the 298 mV guard and socket ≥3.052 V. These bounds are conditional on the stated timing.
- The prior fixed 1.24 V and 14.7/10 kΩ control exceeded the guard in 174,741 cases at each resolution, up to 432.48 mV. Removing C812 gave 61 recrossings in the 110,592 late-corner cases at 2 ns. The filtered circuit still exceeds the old 244 mA screen in 3,792 cases and the independent 206.5 mΩ × current screen in 4,320 per resolution. The [revised delivery calculation](README.md#conversion) uses the routed, specified path.
- This is a reduced supply model. It excludes opening avalanche and device propagation dynamics. The [TLV9022-Q1](https://www.ti.com/lit/ds/symlink/tlv9022-q1.pdf) typical timing at larger overdrive cannot prove the full latch, switch and clock path. Instrument the actual thresholds and verify the 800 ns limit through U807, U803, TMUX and U806 with uncertainty. Include card loading, both temperatures, probe capacitance, first crossing, last edge and both actual bus speeds. The 8 µF fixture cannot qualify the installed bank.

These are engineering sensitivities. The current-limited driver models, distributed lines, diode-free receiver, 15 pF gate timing and numerical margins cannot qualify a device or substitute for mounted card measurements. Check clock, CMD and DAT0 before vehicle use. During withdrawal trigger on SD_SAFE_N, U803.4, U806.2, J801 supply and the gate output. Capture the last bit, verify isolation before either rail leaves range and no busy restart. Include lost interrupts, retained alarm, remount and an actual readback of prior files. Reject ambiguous decisions, repeated crossings and invalid IO. The historical U806 pin numbers and RC limits belong to the former device.

Reproduce with Python 3 and ngspice in an empty scratch directory. Set `src` to this power directory and `NGSPICE` to the absolute executable.

```sh
g++ -std=c++17 -fopenmp -ffp-contract=off -O3 "$src/cut.cpp" -o cut
./cut > cut.csv
./cut .002 > fine.csv
./cut .002 control > unfiltered.csv
tail -n +2 fine.csv >> cut.csv
tail -n +2 unfiltered.csv >> cut.csv
python3 "$src/clock.py" 22 33 47 56 > clock.raw
python3 "$src/clread" clock.raw
python3 "$src/bidir.py" 0 54.152 57.848 116.04 120 123.96 > matrix.raw
python3 "$src/biread" matrix.raw
CELLS=10 python3 "$src/bidir.py" 116.04 123.96 > fine.raw
python3 "$src/biread" fine.raw
for v in 3.25 3.46
do
    VLOGIC=$v DROP=.065 python3 "$src/bidir.py" 116.04 123.96 > "$v.raw"
done
python3 "$src/biread" 3.25.raw 3.46.raw
for v in 3.23 3.46
do
    for d in .130 -.025
    do
        VLOGIC=$v DROP=$d python3 -B "$src/bidir.py" 116.04 123.96 > "$v.$d.raw"
    done
done
python3 -B "$src/biread" 3.23.*.raw 3.46.*.raw > drop130.csv
```
