# CAN2 series resistors

**HOLD both lots.** The [SPI contact report](spi-HOLD.csv) covers R1007 through R1010. Check the electrical results separately. The land review cannot determine line impedance, source drive, crosstalk, edge rate or receiver timing.

| Part | Driver | Driver pad on resistor | Receiver | Receiver net |
|---|---|---|---|---|
| R1007 | U201.19 | 1 | U1001.11 | CAN2_MOSI |
| R1008 | U201.20 | 1 | U1001.10 | CAN2_SCK |
| R1009 | U1001.12 | 2 | U201.21 | CAN2_MISO |
| R1010 | U201.33 | 1 | U1001.13 | CAN2_CS_N, with R1003.2 |

## Population and verification

Fit four [Vishay CRCW040256R0FKED, C482209](https://www.lcsc.com/product-detail/C482209.html), 56 Ω, ±1%, 100 ppm/K, 0402. Check the [D10/CRCW0402 e3 data](https://www.vishay.com/docs/20035/dcrcwe3.pdf#page=2) and confirm AEC-Q200, finish, lifecycle, lot availability, tolerance after reflow, temperature and installed drift. Request JLCPCB sourcing and assembly approval for 100 per date and 200 total before pack, loss and setup allowances. A catalog match carries no approved allocation. Keep [47 Ω 0402](https://www.lcsc.com/product-detail/C482185.html), [56 Ω 0603](https://www.lcsc.com/product-detail/C844179.html) and [47 Ω 0603](https://www.lcsc.com/product-detail/C511383.html) out of the fitted population. A resistance change needs a new SI assessment. A 0603 also requires new pads and placement.

The [driver](../firmware-source/firmware/rev1/cca_telemetry/src/can2.cpp) sets 4 MHz. For an illustrative 40 pF load swinging 3.46 V each cycle, a lumped capacitive estimate gives C × V² × f ≈ 1.9155 mW before allocating energy between driver and termination. The standard 0402 power rating at 70 °C is 63 mW. An ideal 3.46 V step into 55.44 Ω can initially draw 62.4 mA, or 216 mW, before accounting for driver resistance or interconnect. This comparison omits ringing, parasitics, coupled edges, short circuits, fault and clamp currents, temperature and tolerances beyond the initial 1%. Validate measured peak, duration, energy, duty, repetitive pulse stress and thermal derating. The [continuous pulse curves](https://www.vishay.com/docs/20035/dcrcwe3.pdf#page=5) start at 1 µs. Obtain evidence for the actual edge waveforms.

## Land and print

The [dedicated land](../cad/libraries/RevB.pretty/E920_CRCW0402.kicad_mod) uses a 0.45 mm inner gap, 0.60 × 0.60 mm pads, 1.05 mm pitch and 1.65 mm outer span per [Vishay p.11](https://www.vishay.com/docs/20035/dcrcwe3.pdf#page=11). Check the local 0.075 mm corner radius, zero paste and mask adjustment and front-only placement. The maximum body is 1.05 × 0.55 × 0.40 mm. The closest new body pair R1008/L121 retains 0.216502 mm lower clearance in the ±100 µm and ±2° [continuous sweep](MODELS.md). Confirm actual body, nozzle approach and seating against the inductor. [Standard PCBA](https://jlcpcb.com/capabilities/pcb-assembly-capabilities) lists smaller packages. Obtain explicit approval for this board, pad finish and copper weight.

The [checker](spi0402.py) binds the reusable footprint and each installed pair. Intersect both exporters’ contact, mask and copper films with worst-position rectangles enclosing a strip of terminal metallization at each end. Use the smaller 0.10 mm termination minimum and 0.45 mm minimum width. Include body length from 0.95 to 1.05 mm, rotation, independent X and Y translation, 1 µm extra projection allowance and the [registration budgets](registration.py). These are conditional geometric results. Actual wetting, solder height and transfer efficiency require measurement.

| Per terminal | Placement | Print / mask / copper radial error | Covered end strip | Minimum edge clearance |
|---|---|---|---|---|
| Registered | ±50 µm, ±1° | 29 / 25 / 6 µm | 0.10 × 0.40 mm | +10.837 µm |
| Wider error | ±100 µm, ±2° | 56 / 56 / 51 µm | 0.06 × 0.22 mm | +14.678 µm |

The wider-error row tests a smaller strip. The [stencil report](stencil-HOLD.csv) independently retains common printed-area fractions of at least 82.19% and 66.91%, respectively. After insetting each cut edge by 3 µm at 115 µm foil thickness, the area ratio is 1.344992. The two equal 0.355170 mm² cuts per resistor give equal theoretical paste volumes. Within 1 mm of each cut center, the largest same-net copper area ratio is 1.155411 at R1009. This local comparison excludes the other layers and thermal paths through vias. Check solder wetting on both ends with actual profiles, solder paste inspection, optical inspection, continuity and sample cross-sections. Reject cracks, bridging, lift or tombstones.

Run the [factory replay](README.md#reproduction-and-external-gates). The station also checks source and load nets, source pad, fitted MPN, catalog identity, site count, 0402 pattern, two cut witnesses and one copper ratio per resistor. Retain tolerance and pulse qualification, physical inspection and supplier response as external gates.
