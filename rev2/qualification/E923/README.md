# GR86 telemetry logger · Rev 2 · E9.23

**Ready for a private two-board quote. Hold the order.** Check the actual assembly selections and drill, placement and impedance commitments first. This package authorizes no purchase, production or vehicle use.

[Electrical drawings](Schematic.pdf) · [Assembly drawings](Assembly.pdf) · [Probe maps](Service.pdf) · [Editable KiCad project](cad/GR86_Rev1.kicad_pro) · [PCB](cad/GR86_Rev1.kicad_pcb)

[Download the pilot package](E923-Pilot.zip) · [Archive checksum](E923-Pilot.zip.sha256) · [File hashes](SHA256SUMS) · [Quote settings and cost](order/README.md) · [Verification](checks/README.md)

| [Front](Front.jpg) | [Rear](Rear.jpg) |
|---|---|
| ![Front with side-entry plugs and GPS fitted](Front.jpg) | ![Rear showing Eaton pack and USB-C](Rear.jpg) |

These are local renders of the populated design, including the owner module. Board outline, films and positions come from CAD. Bodies, finishes and device markings are illustrative. Use the keyed assembly drawings and manufacturer drawings to check the actual supplier preview.

## What changed

- Ten interconnected KiCad sheets including the H2 and passive CAN root. Use the PDF bookmarks for components and the live sheet links for navigation. Print the electrical and placement views on A2. Print the probe maps on A3 at 100% and check the scale before use.
- Front and rear white legends with the supplied TranquilWorks artwork, Grind2Grid LLC credit, distinct port and indicator names and all 42 probes labeled by function on the usable face. TP509 is EF RTN. Use the marked offsets for TP401 and TP501.
- Revised [USB pair](checks/USB.md) escape widths, tuning and layer returns. The MCU-side ground distances fell from 2.80/3.27 to 0.80/0.80 mm. The 283 nets, every component and location, connector orientations, mask, paste, outline and firmware match the [quoted E922 baseline](../E922/README.md). CAD checks and host regression passed.
- [C407 remains the Eaton pack](checks/Backup.md). The proposed CDA straight-lead candidate misses the worst-case hole and height allowances. Its wired alternative cannot be installed on these lands. The 30-minute backup model has 52.5 mV lower margin within budget. Hot leakage and short recharges require measurement.

## Owner decision

The previous two-board quote was **$616.36** excluding C407, **$672.18** with owner parts. No authenticated JLCPCB session was available for a fresh match or total. Holding all other charges fixed gives **$673.90 estimated** with Eaton installed by JLCPCB and only PA1616D fitted by hand. That is about **$1.72 more per pair**. If the factory declines Eaton, two owner-installed packs add four solder joints across the pair and bring the same estimate back to **$672.18**. Confirm the [actual price and process](order/README.md#usd-for-two) before choosing. The loom and accessories are separate.

1. Verify the [archive checksum](E923-Pilot.zip.sha256) before extraction. Run `sha256sum -c SHA256SUMS` inside the extracted E923 directory. Use only [E923-CAM.zip](order/E923-CAM.zip), [BOM.csv](order/BOM.csv) and [CPL.csv](order/CPL.csv) for a private quote. Keep the outer archive local. Five bare boards, two Standard double-sided assemblies, automatic placement confirmation disabled.
2. Require all 374 placements, both actual previews, correct mouths, cutter and plug clearance, all secondary joints including C407 and the four J1201 tabs, impedance agreement, stock including setup, delivery eligibility and the full payable price. If necessary decide explicitly on the [C407 exception](order/README.md#availability-and-contingency). No other hand work on factory sites.
3. For built prototypes follow [H2](H2.md) and [inspection and acceptance](BENCH.md). Inspect and power-screen the rails before fitting U401. Isolate and discharge first. Fit PA1616D, repeat the checks, use the unchanged [E922 logger and BOX instructions](../E922/firmware/README.md), calibrate each serial and test. Repository links to earlier firmware and qualification material require the pilot checkout or GitHub access.

## Limits carried forward

This is a bench pilot. The [existing power evidence](../E922/power/README.md) still has adverse cases. BOX peak reserve reaches just 2.02 mA in the switching challenge. Eight crank returns exceed the F101 800 mA budget, reaching 891.6 mA including allowance. Isolation during dump reaches 1.22 A briefly. Low-capacitance startup fails both local slew checks. Large supply edges can exceed both branch budgets. The 3.35 V transient model reaches 29.352 mV against 30 mV through 3 µs lag and fails at 46.777 mV for 5 µs. USB escapes also exceed the nominal impedance range locally.

Qualify the fused source and fault clearing on protected equipment, thermal and rail margins, recovery with timestamped gaps, SD cutoff and file integrity, GNSS at temperature, CAN silence, pressure accuracy, RaceChrono, auxiliary inputs and BOX operation before vehicle use. Neither production lot is released.
