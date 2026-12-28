# USB-C path and return current

**Keep the revised exits and require supplier review of 81–99 Ω.** The [ESP32-S3 target](https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32s3/pcb-layout-design.html) is 90 Ω differential ±10%. Main sections meet it in the nominal model. Connector escapes, launches, field coupling across bends and process extremes preclude a blanket impedance claim. Confirm actual stack, etch compensation, side pours and measurement scope before ordering.

## Copper

Follow [sheet 4](../Schematic.pdf#page=4). Both J1201 A6/B6 contacts reach D1201.1 and R1204.2, continuing from R1204.1 to U201.14. A7/B7 use D1201.2 and R1203.2, then R1203.1 to U201.13. The [before](USB-E922-paths.csv) and [after](USB-E923-paths.csv) graph walks use actual line ends, contact centers and via spans between copper midplanes. They include the MCU nets and exclude resistor bodies. A path crossing an ESD land need not pass through its center. Use route_mm for the complete walk.

| Plug | E922 D+ / D− mm | E923 D+ / D− mm | Absolute skew before → after | Unused contact branch D+ / D− mm |
|---|---|---|---|---|
| A | 79.78126 / 79.77110 | 79.30373 / 79.29947 | 10.16 → 4.26 µm | 1.48355 / 5.38359 |
| B | 80.28126 / 80.27962 | 79.80373 / 79.80800 | 1.64 → 4.27 µm | 0.98355 / 4.87506 |

B skew grew slightly as worst skew fell. These are geometric lengths. Different layer fractions, pad and package delays remain. Each active path uses six transitions totaling 7.597 mm, including one L6–L4 and one L4–L1 transition with 0.8687 and 0.6507 mm unused through-barrel respectively. There are seven physical D− vias across the two alternative paths. See [old](USB-E922-vias.csv) and [new](USB-E923-vias.csv) tables.

Moved the last D+ / D− vias from (70.374766, 12.930) / (71.644766, 12.930) to (70.230, 13.030) / (71.820, 12.965), KiCad mm with Y down. Added a shared 0.30 mm ground via at (71.025, 12.970). Distance to nearest ground center fell from **2.804 / 3.268 to 0.797 / 0.795 mm**. The new via joins both reference pours. On L2 and L5 each plotted plane extends at least 0.344 mm from its center before drilling. Other signal transitions have ground centers 0.805–1.538 mm away. This is one close common return in a constrained fanout. Espressif prefers paired ground stitching.

[Segment data](USB-E923-segments.csv) and [E922 comparison](USB-E922-segments.csv) use native Y down, edge distance to the opposite traces and side ground fill, sampled at ≤0.05 mm. At the longest rear run the 0.25 mm tracks have typical 0.19 mm gap, closing to 0.172 mm. The L4 run holds 0.18/0.20 except at the turns and transitions. Front close runs use 0.25/0.188 and 0.28/0.236. Wider 0.29–0.35 mm sections compensate where the pair opens. Ground is typically 0.15 mm away. Sampled missing primary reference totaled 5.15 mm on L1 over L2, 1.75 on L4 over L5 and 5.39 on L6 over L5, summed across all branches. **None extended beyond 0.55 mm from a same-net via center**. L3 additionally carries ground under 45.56 of the 47.30 mm aggregate L4 routing. No L3 3V3 crossing under the L4 segment samples. Check land launches and via inductance separately.

## Impedance

The public [JLCPCB calculator](https://jlcpcb.com/pcb-impedance-calculator) was run for [JLC06161H-7628](https://jlcpcb.com/impedance), coplanar differential, 0.1501 mm side spacing. Its output is a recommended width for an input gap. The separate local calculation uses the routed geometry. Values in mm and differential Ω.

| Representative section | E922 width/gap → E923 | JLC width at gap for 90 Ω | Local E922 → E923 | E923 coupled low–high |
|---|---|---|---|---|
| L6 over L5 | .24/.20 → .25/.19 | .2489 at .1900 | 92.89 → 90.43 | 86.00–95.08 |
| L4 between L3 and L5 | .18/.20 unchanged | .1920 at .1999 | 91.28 → 91.28 | 87.79–94.89 |
| L1 over L2 | .22/.2962 → .28/.2362 | .2774 at .2380 | 103.40 → 90.14 | 85.91–94.53 |
| L1 close | .22/.2184 → .25/.1884 | — | 97.79 → 90.27 | see CSV |
| Wide MCU fanout | .20/1.07 → .35/1.07 | .3630 at .7201, different gap | 119.87 → 93.56 | 89.42–97.85 |

The two methods differ on L4 by 12 µm of target width. Keep the existing inner route pending controlled impedance feedback. Do not apply a global width edit. With the same local approximation, spreading the rear pair reaches 98.74 Ω and reduced side fill at the MCU reaches 99.14 Ω. Short connector, front escape and flare sections estimate **112.52, 111.23 and 113.30 Ω**. These are local discontinuities beside lands, vias and branched contacts. Uniform widening there would sacrifice clearances or alter the pad launch. Preserve the real launches in inspection and measurement.

[Solver](cpw.cpp) and [cases](sections.py) compute odd-mode capacitance in dielectric and vacuum, then twice odd-mode impedance. The fine mesh (6.67 vs 10 µm maximum cell) changes the three main results by ≤0.46 Ω. The model assumes rectangular mean width, symmetric grounds and frequency-independent material properties. It cannot evaluate the full 3D launch or eye.

- Supplier geometry uses 0.2104 mm outer dielectric and 0.4000 / 0.2028 mm to the L4 references. Dk 4.3. Nominal foils are 0.0350 / 0.0152. The local process case uses 0.04064 / 0.01524 copper, mean width 0.00635 smaller at fixed pitch for a 0.0127 trapezoid difference, mask 0.01524 over metal and 0.0254 on substrate, Dk 3.8. The CAD case uses project values separately.
- Low/high combine ±5 µm mean width, ±3% dielectric thickness, ±5% metal thickness, ±0.10 laminate Dk, ±5 µm mask and ±0.2 mask Dk. Stress expands width to ±20 µm, dielectric and copper to ±10%, laminate Dk to ±0.25 and mask to ±10/12 µm. These are sensitivity assumptions. The [general width tolerance](https://jlcpcb.com/capabilities/pcb-capabilities) is also checked at ±20% separately. Both broader checks break 81–99 Ω. See [every case](sections.csv).
- The public five-board fabrication selection rose from [USD 58.80](base5.json) to [USD 91.88](specified5.json) when selecting the stack. **USD 33.08 buys the stack selection.** Confirm whether impedance control, coupon and TDR are included, exact tolerances and any additional cost. Do not add this fee again to a quote already specifying that stack.

Reproduce in this directory with a C++17 compiler and Python 3.

```sh
g++ -O3 -std=c++17 -fopenmp cpw.cpp -o /tmp/e923-sections
OMP_NUM_THREADS=12 python3 sections.py /tmp/e923-sections > /tmp/e923-results.csv
diff -u sections.csv /tmp/e923-results.csv
```

Before accepting either assembly, check line continuity through both contact sets, return paths, actual impedance and receive eye, enumeration, sustained transfers, retrieval during recording, removal within 3 ms, no backfeed and repeated reconnect in both orientations per [bench procedure](../BENCH.md).
