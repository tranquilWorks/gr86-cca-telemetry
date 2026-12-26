# Return paths, antennas and fast edges

**Engineering HOLD.** Use [the two plotted copper reconstructions](../checks/plated-HOLD.json), [native walks](../checks/si/paths-HOLD.csv) and [individual legs](../checks/si/legs-HOLD.csv) together. The paths include real component land centres and vertical travel between used layers. Unused plated length contributes capacitance even on a short flight. These checks bound selected geometric and linear models. Measure real drivers, loading and cable behavior before qualifying the assembly.

## Reference continuity

- [returns.py](returns.py) examines all 4,992 copper segments on 262 nets. [Every run](../checks/si/runs-HOLD.csv), [gap inventory](../checks/si/gaps-HOLD.csv), [field slices](../checks/si/fields-HOLD.csv), [summary](../checks/si/return-audit-HOLD.json). Of 1,817 gaps in the full inventory, 653 affect the 1,964 selected segments on 151 nets. Those comprise 638 local antipads and 15 on the isolated DISPLAY_EFUSE_RTN. Joining uninterrupted cuts along a path gives 4.271812 mm maximum and 0.450500 mm for CAN2_SCK. No unaccounted nonlocal cut on the selected signals. Across the wider inventory retain the four small extensions beyond the local clearance model on GPS_STORE, DISPLAY_LIMITED and DISPLAY_VIN_PROTECTED, maximum 0.084638 mm. No credit for bridging isolated returns with ground stitching.
- The 653 selected transverse field slices and ten refinements compare each actual section with the reference restored. The smallest ratio is .282546. The largest refinement change is .013708. Charge residual ≤3.42 × 10⁻⁶ and the parallel-plate check validate the numerical reduction. A low ratio near an antipad still describes a real discontinuity. A transverse quasi-static solution alone does not bound radiation or the 3D current loop.
- All 356 ground barrels have annular coverage and continuous 0.23 mm radius rings on the two plotted shields. [Nearest stitches](../checks/si/return-stitches-HOLD.csv) cover 547 other vias. The USB data maximum is 1.817412 mm, SD prefix 3.501363 mm and CAN2_SCK 1.150703 mm. These are centre distances. DISPLAY_LINE_GOOD is a much slower control with a 9.0642 mm separation. Inspect harness immunity and local ground potential on actual transitions.
- [USB overlap](../checks/si/usb-return-HOLD.csv) gives 0 mm uncovered away from launches on both reference checks. [radio.py](radio.py) checks the entire width of [five In3 traces](../checks/si/antenna-paths-HOLD.csv) in the patch projection against both In1 and In4. The smaller remaining shield clearance is 0.78859 mm. Retain the 0.019635 mm² STATUS_LED exception on the additional In2 copper at the box edge. The two continuous shields are independent of that fill. No signal via is added under the patch.
- The [module alignment and copper exclusions](../checks/si/antenna-HOLD.json) apply to the actual edge and locator bores. Nearest metal at the ESP antenna exclusion is the zone at +0.254766 mm. Keep the enclosure, heat spreader, cable, mounts and external environment out of the antenna regions. U401 is owner-fitted. First operating configuration uses the onboard patch with J401 empty. The optional external feed, exposed connector, ESD, module RF bias and enclosure require separate RF and transient qualification before external use.

## Expansion CAN controller

The longer lines are on the controller side of U1001. CAN2_H and CAN2_L run 10.249 and 11.794 mm on board and require an actual terminated harness. The corresponding SPI routes are 50.33–67.99 mm. Place R1008 on SCK 2.085 mm from U201, R1007 on MOSI 4.454 mm from U201, R1010 on CS 3.428 mm from U201 and R1009 on MISO 4.011 mm from U1001. **MISO is driven from the other end.** The [native graph and source locations](pathways.py) are checked before the electrical test.

[Line solver](line_steps.py) · [Field inputs](../checks/si/termination-fields-HOLD.csv) · [1,920 steps](../checks/si/spi-steps-HOLD.csv) · [69 refinements](../checks/si/spi-fine-HOLD.csv) · [Peak, pulse and timing gates](../checks/si/spi-gates-HOLD.json)

Use independent 1/3/6 ns linear full edges, 15/30/45/60 Ω drivers, 2/5/15/50 pF ends, two field profiles, the actual source and sink flights, 7.1 ps/mm vertical delay and .5 pF per via. A unit step scaled to 3.46 V covers the complementary fall by superposition in the linear network. Clamp diodes and data-dependent drive are outside this approximation. Maximum absolute far-end overshoot in the retained controls is 1.77045 V bypassed and .55200 V at 22 Ω. The 54.6/56/57.4 Ω fitted range has one crossing per step and ≤1.214 mV excursion. The spare to 3.60 V is ≥138.78 mV at either end. Repeating the extrema from 5 to 1.25 ps steps changes the far peak by at most .154 mV and settling by .00438 ns.

The 56 Ω [CRCW0402 grade](https://www.vishay.com/docs/20035/dcrcwe3.pdf) sees up to 109.66 mW instantaneous, .28434 nJ per edge and 2.2861 mW averaged at 4.02 MHz. Preserve these independently. The [pulse application guide](https://www.vishay.com/docs/28810/pulseloadhandling.pdf) does not establish a nanosecond repetitive guarantee. Confirm the repetitive rating and actual edge at the terminations.

The test reads 4 MHz mode 0, drive check and three 1 µs delays from the actual exchange routine. With the [MCP2518FD timing table](https://ww1.microchip.com/downloads/en/DeviceDoc/External-CAN-FD-Controller-with-SPI-Interface-DS20006027B.pdf#page=80), full 5% settling of each leg and a 3.98–4.02 MHz clock screen, the longest settle is 25.053 ns. SDI setup and hold retain +94.586 and +94.326 ns. The SDO return leaves 54.963 ns for MCU sampling and skew after charging clock flight, controller delay and MISO flight. Verify actual GPIO, oscillator and interrupt behavior against the [module specification](https://www.espressif.com/sites/default/files/documentation/esp32-s3-wroom-1_wroom-1u_datasheet_en.pdf) and captures.

[Parallel runs](../checks/si/parallel-HOLD.csv) · [1,440 coupled cases](../checks/si/coupled-HOLD.csv) · [13 refinements](../checks/si/coupled-fine-HOLD.csv) · [Coupled extrema](../checks/si/coupled-gates-HOLD.json)

The modal screen collapses each same-layer overlap to a contiguous section. It exercises SCK against MOSI and INT with active and weak victim terminations and mirrored matched controls. Check the modal transformer against independent odd and even solutions, residual 3.47 pV or less. Maximum coupled victim excursion is 123.581 mV at the receiver and 125.366 mV at the other end. The smaller spare is **+14.615 mV** against 3.60 V. The finer run changes the selected peaks by ≤.020 mV. Verify simultaneously switching outputs, actual pull-up, nonlinear clamps and ground bounce. Do not count this margin twice.

## USB, both plug orientations

[Skew and ESD distances](../checks/si/skew-HOLD.csv) · [Cross section solver](channel.py) · [Process summary](../checks/si/channel-HOLD.csv) · [New sections](../checks/si/channel-new-HOLD.csv) · [Grid controls](../checks/si/channel-mesh-HOLD.csv)

Pad-centre lengths A are 79.582887/79.583048 mm and B are 80.082887/80.082801 mm for D+/D−. The geometric mismatch is ≤.000162 mm. The longest path from a plug pin to D1201 is 5.499085 mm. Those distances include the launches. Propagation still depends on layer and surroundings. The odd-mode calculation binds identical cross sections to hashed [E9.12 controls](../../E912/checks/lines/process.csv), adds 105 new sections, reruns four anchors and adds two fine solves. Test 90 Ω differential ±10% separately from the finished minimum trace/space rules.

| Section | Requested width / dielectric / copper in µm | Dk | Request Ω | Spare after a further mesh change |
|---|---|---|---|---:|
| Top | 220 / 203 / 70 | 4.3–4.5 | 82.437–94.203 | +1.222 Ω |
| Bottom | 210 / 203 / 70 | 4.3–4.5 | 82.347–95.726 | +1.124 Ω |
| Inner design | 150 / 160 / 35 | 4.5–4.7 | 85.331–93.024 | +4.031 Ω |
| Alternative 7628B | 150 / 150 / 30 | 4.5–4.7 | 85.465–93.024 | +4.131 Ω |
| Alternative 203, unchanged | 150 / 203 / 30 | 4.3–4.5 | 92.670–101.085 | **−2.433 Ω** |

The request uses ±5 µm line width, ±3% dielectric thickness and ±5% foil. Wider process stresses fail on top, bottom and inner sections. A 175 µm inner rework on 203 µm dielectric is only a cross-section proposal. A different stack requires route, clearance, electrical, thermal and coupon checks with actual artwork. Require the supplier's finished stack, etched sections and impedance readback. No blanket width substitutions.

[1,056 plug trials](../checks/si/usb-steps-HOLD.csv) · [18 refinements](../checks/si/usb-fine-HOLD.csv) · [Geometry and extrema](../checks/si/usb-step-gates-HOLD.json)

Walk the exact tee and both arms, including the unused open pad, six via transitions, 22 Ω ±2.5% resistors, 2/8 pF terminations, 4/10 ns edges, alternate adjacent copper and [.7 pF typical D1201](https://www.ti.com/lit/ds/symlink/tpd2eusb30a.pdf). Use [USB 2.0 §7.1.1.1](https://www.alsa-project.org/files/pub/manuals/usb/usb_20.pdf#page=152) for the source impedance comparison. Include 28–44 Ω and the high-speed-capable source endpoints 40.5/49.5 Ω in the receive screen. Peak receive excursion ≤116.446 mV and spare **+23.553 mV** at 3.46 V including the fine-grid change. Maximum half-crossing mismatch is 52 ps. The extra 15 Ω receive challenge misses by 158.353 mV. The 45 Ω transmit termination represents the first flight only. Test both plug orientations, common mode, full cable and host, ESD path, actual receiver clamps, USB activity during logging and radiated and conducted emissions.

## Card receive path and processor clock

The [logger divider and readback](../firmware-source/firmware/rev1/cca_telemetry/src/recording/sd_dividers.h) controls two different clocks. Keep the SDMMC input phase at zero. Set only the matrix receive path on GPIO38 CMD and GPIO41 DAT0 to falling then rising APB edges. Verify both input selections, mux state, APB frequency, clock state and register pattern again at use. GPIO39 is still the clock. No pulse filter is credited. The [ESP32-S3 TRM v1.8 §6.4](https://documentation.espressif.com/esp32-s3_technical_reference_manual_en.pdf#page=474) shows synchronization on the matrix path. The [GPIO_PINn register](https://documentation.espressif.com/esp32-s3_technical_reference_manual_en.pdf#page=507) defines the two edge selections. Neither guarantees the internal SDMMC aperture or the resolution of metastability. Check the actual silicon and SDK against [the slot and clock rules](https://docs.espressif.com/projects/esp-idf/en/stable/esp32s3/api-reference/storage/sdmmc.html).

| Bus kHz | Host divider | Card field | DOUT field | DIN field |
|---:|---:|---:|---:|---:|
| 320 | 10 | 25 | 1 | 0 |
| 10,000 | 16 | 0 | 1 | 0 |
| 20,000 | 8 | 0 | 4 | 0 |

[Seven routes](../interlock/din-routes-HOLD.csv) · [256 line decks](../interlock/din-decks-HOLD.csv) · [Arrival reconstruction](receive.py) · [1,224 inputs](../checks/si/receive-inputs-HOLD.csv) · [13 timing hypotheses](../checks/si/receive-HOLD.csv) · [Limiting records](../checks/si/receive-HOLD.json)

Rebuild the launch and response at J801 independently for CMD and DAT0. Retain all 648 line combinations and the 576 RC cases, both skew challenges and every capture index. For each line observation debit three times the largest timing difference in the refinement study, 7.86 ps total. Compare the earliest arrival using the fastest APB and latest arrival using the slowest, with independent ±0.5% clock signs. The opposite-edge assumption adds 0.5 to 1.5 APB periods for arbitrary input phase at 50% duty. It does not include a skipped capture.

| Next-edge line test | Setup margin, ns | Hold margin, ns | Nonpositive |
|---|---:|---:|---:|
| Bypassed synchronizers, 2 ns skew | +19.4143 | −4.2808 | 36/36 |
| Same edge twice | −5.7113 | +8.1570 | 12/36 |
| Opposite edges, 80 MHz, 2 ns | +0.5701 | +1.9381 | 0/36 |
| Above with 48–52% duty and another 250 ps | +0.0688 | +1.4393 | 0/36 |
| 45–55% duty without extra 250 ps | −0.0580 | +1.3162 | 1/36 |
| Opposite edges, loaded group, 2 ns | +0.5701 | +2.0737 | 0/36 |
| Opposite edges, widest group, 2 ns | −0.5022 | +0.8653 | 3/36 |
| Opposite edges, nominal group, 5 ns | −2.4299 | −1.0619 | 16/36 |

For the nominal group and 2 ns skew the shortest half must exceed 0.454621 of the period with no additional debit. A further nanosecond, 40 MHz APB, missed sample, altered capture index and wider load set remain adverse evidence. The register checks can refuse an incorrect source or mode. They cannot prove pad-to-register delay, internal duty or card response over temperature. Correlate the actual launch, both directions of the bus, capture index, turnaround, asynchronous phase, removable card population and worst bus activity with the trip and shutdown traces. Establish a positive residual after instrument, interconnect and silicon uncertainty. Exercise read, write, CRC, busy and reinitialization before accepting this setting.

## Supply path at the socket

The [independent mesh](bridge.py) drives the entire 718.3 mA into one C801 land from R177.2. At 125 °C, 80% line width and 50 µm cells the earlier path was 28.54737 mΩ and the split-plane trial reached 58.69190 mΩ. The second +3V3 stitch and rerouted GPS_EN restore the bridge. [Two mesh origins](../checks/bridge-HOLD.json) give 23.08265 and 22.99615 mΩ. This is a one-port stress, with no return path, switch or duty credit. Keep [the complete supply analysis](../auxiliary/README.md) and [the clock and shutdown study](../interlock/README.md) separate. For the programming lead, use the [RUN_DIV pickup, edge and retrigger results](SEQUENCING.md).
