# Manufacturing review | HOLD

The [routed candidate](cad/GR86_Rev1.kicad_pcb) retains the E1 schematic and fitted population. GR86_Rev1 is the inherited project name. The review board hash starts with c0e5a642e852. Use the complete hash in [control-identity.json](service/control-identity.json). Existing E1 legends alone cannot identify this copper. Give a future release its own physical mark, replot and rebind all records.

## A01  /  Solderable openings

I removed the exposed switch via and its redundant branches, kept the adjacent switch connection and moved six other problem vias. I also moved the near miss at J201. The table uses native PCB coordinates in mm, Y down. Each gap is the minimum across both plotted faces from nominal bore edge to the nearest opening, rounded to 1 µm.

| Original location | Review via X, Y | Mask gap | Paste gap |
| --- | --- | ---: | ---: |
| U121.8 | 50.950, 24.880 retained | 0.145 | 0.144 |
| C125.2 | 51.025, 31.525 | 0.200 | 0.200 |
| R153.2 | 42.450, 19.950 | 0.419 | 0.419 |
| R161.2 | 30.580, −7.430 | 0.270 | 0.270 |
| R163.2 | 32.250, −4.000 | 0.200 | 0.200 |
| C155.2 | 26.550, 20.900 | 0.200 | 0.200 |
| C157.1 | 35.550, 23.350 | 0.160 | 0.159 |
| J201.4 | 71.000, 4.550 | 0.275 | 4.173 |

[All 1,496 measurements](evidence/webs.csv) cover 748 vias. The tightest nominal gap is 0.100 mm at bottom GND (46.0, 0.8). The geometric screen uses the native drill diameter. Obtain the fabricator's maximum finished radius increase, drill location tolerance, mask expansion and registration, stencil registration and minimum retained web. Subtract the joint worst case from each corresponding nominal gap. Require positive residual and the agreed web across both faces, or reroute. Do not approve by assuming generic tenting. Inspect paste deposition and the first joints for wicking and voids, with sectioning or X-ray as appropriate.

One 0.30 mm bore with a 0.60 mm land now connects the switch branch to the rear diode. This removes a parallel current path. Check minimum barrel plating, pulsed current and temperature rise, loop inductance, SW overshoot and EMI on the instrumented article. The converter model does not extract these parasitics. Recheck the R161 return near USB and confirm the USB waveform on hardware. Retain the thermal and signal-integrity holds.

The [KiCad DRC](evidence/drc.json) includes schematic parity and refill. [ERC](evidence/erc.json) uses the project settings. Review the ignored-check lists. The [independent film check](evidence/ipc.json) reconstructed 276 nets and 798 plated barrels with zero opens, shorts, unmatched records or unprobed conductive groups. The combined review films in cam/factory use factory-only paste. Every native hole matched the [Excellon readback](evidence/drills.json) within the 0.501 µm coordinate budget. The [schematic plot](cam/drawings/schematic.pdf) belongs to this layout. The alternate power schematic has no associated PCB.

## A02 and A04  /  Placement and orientation

Use the [top](cam/drawings/assembly-top.pdf) and [bottom](cam/drawings/assembly-bottom.pdf) sheets. Page 1 is a 5× locator with leader labels on A1. Page 2 is a 1:1 check on A4. Print at actual size and measure the 20 mm bar. The bottom sheet already looks at the board from below. Never apply a second reflection. All 363 site labels and their bounds are in [labels.csv](evidence/labels.csv). Raster checks are in evidence/top-1.png, top-2.png, bottom-1.png and bottom-2.png. The orange dots correspond to the [contact table](evidence/placement-datums.csv), including A1 on J1201. Check physical stripe, key, tab and antenna against actual packages. The dots and courtyards alone cannot establish body clearance or nozzle placement.

* The [307 machine positions](forms/SMT-with-J1201.csv) retain native coordinates, sides and rotations. Include J1201 in the placement job and inspect its through-hole shell joints separately.
* The [eight hand-fit positions](forms/manual.csv) cover F1, J202, J203, J701–J704 and J706. Verify insertion side, latch, orientation, mechanical retention and solder access.
* U401 is owner fit after factory acceptance. Omit the 47 DNP sites. The [full CPL](evidence/CPL.csv) is a reconciliation file. Never load it alongside the split files.
* Return the [orientation worksheet](forms/orientation.csv) with actual machine library, angle zero, nozzle pick, face and transformed **contact** in original CPL axes, mm, +Y up. The electronic overlay check allows 0.001 mm for interchange rounding only. Physical tolerance needs a separate CM decision. Review U201 overhang toward +X, Q101 tab and gate, J1201 A1, the polarized cans and diode stripes. Get a first-piece preview on both sides.

## A03  /  Material request

The [134-line request](forms/material.csv) reconciles the [BOM](evidence/BOM.csv) against all 315 factory refs. Net quantities for 1, 5, 25 and 50 exclude feeder loss. Quote each lot separately and return feeder loss, MOQ, exact suffix, lot traceability, allocation, price, lead time, expiry and written evidence. Store exact MPNs as text to preserve leading zeroes. Obtain supplier confirmation of aliases in [the historical worksheet](reference/quote-material.csv). The [ten special lines](forms/exceptions.csv) include seven without a factory code and three more needing explicit confirmation. Never treat distributor listings or cached quantities as allocated stock.

Direct leads include [U101, H-grade TRPBF](https://www.digikey.com/en/products/detail/analog-devices-inc/LTC4367HMS8-TRPBF/5699886), [R1404, 14.3 Ω](https://www.lcsc.com/product-detail/C860123.html) and [R125, 1206](https://www.digikey.com/en/products/detail/yageo/RT1206BRD0710KL/1079472). Confirm 10 ppm/K for R1404. Confirm both 0.01% 5 ppm/K feedback values with [Stackpole](https://www.seielect.com/catalog/sei-rncf.pdf) including reel suffix and minimum buy. This family reference does not establish availability. The worksheet includes exact-part leads for the other uncoded lines. No quote request was sent. No parts were reserved or purchased.

## D01  /  Return packet

Copy forms to a separate directory for each article. Retain reference documents as historical criteria. Carry their checks into the candidate review and correct revision references before testing. Record each measurement, operator and date, independent witness, instrument identification, board serial, loom revision, application binary SHA-256 and relative raw capture path with its SHA-256. Use the same serial and loom throughout. A file can be an archive of multiple captures. Keep evidence under the returned directory.

Run python3 tools/gate.py RETURN_DIRECTORY from the package root. Exit 2 means hold. Populate approvals only after corresponding evidence is reviewed. The validator screens a single article and checks identity and packet completeness. It cannot authenticate a signature, determine physical acceptance, confirm procurement or authorize any build. Production quantities need their own allocation and lot qualification. Never populate the article form from host or simulated data.

