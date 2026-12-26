# R1401 feedback and copper continuity

**Issue 254 fixes an open under the existing narrow-line model.** The 253 design relied on the edge of a diagonal trace for the connection to R1401.1, the first resistor in the sensor output divider. KiCad and the nominal plotted copper considered the net connected. The earlier resistance matrix drove the other output terminals and could solve without ever probing that land. The current model also includes R1401.1. Ask for a bare-board test all the way from U1401.8 to R1401.1 and inspect the joint and regulation on the first article.

The two [routing segments](routes.json) are both 0.38 mm wide on F.Cu. From the via at (36.788736, 70.177864) mm they pass (37.1666, 69.8) and end at the land center (37.925, 69.8). They leave the original main feed intact. [Rebuild](rebuild.py) limits changes to these two segments and checks the filled copper against the [253 extraction](controls/253.json.xz). F.Cu ground changes by about 0.03768 mm² near the new branch. The pad stack, footprint placement, drills and stack do not change.

| Challenge | 253 pad to trace gap, µm | 253 overlap, mm² | 254 overlap, mm² | 254 split nets |
|---|---:|---:|---:|---:|
| Issued geometry | −31.65 | 0.00447 | 0.28909 | 0 |
| 90% trace width, 15 µm land and 50 µm pour setback | +25.93 | 0 | 0.24593 | 0 |
| 80%, same setbacks | +68.43 | 0 | 0.21407 | 0 |
| 75%, 25 µm land and 75 µm pour setback | +99.73 | 0 | 0.19572 | 0 |
| 70 µm loss around combined copper | connected | — | — | 0 |

A positive gap means an open. The signed distance is the distance from the recessed pad to the nearest line center less its modeled radius. Once a trace enters the pad this is only a local intersection check. Area includes the rounded line ends. A common edge loss acts on already combined copper, so it has no separate pad and trace areas. Both boards pass that profile. The additive feature setbacks are deliberately independent. No test assigns a failure rate or specifies the fabricator's tolerances.

[Continuity replay](continuity.py) uses the same pad polygons, via setback and joined pour boundaries as the [foil model](foil.py). It keeps separate physical pads with identical pin names distinct, splits copper per layer and connects layers only at a plated landing or through via. It checks all 1,408 netted pad sites, 4,994 track midpoints and 903 vias, including the terminal of every single-pad net. The 4,860 [per-net results](../checks/etch-HOLD.csv) include all 324 nets on five profiles on each board. On 253 only R1401.1 loses contact. From 254 through 255 neither a terminal split nor an isolated track or via is allowed. Deleting one or both segments produces eight opens in nine challenges. With just the horizontal stub left at 90% width, the stub reaches the original feed. Either single deletion fails at 80% and 75%.

This check assumes conductive barrels and treats each via or plated hole as a contact. It does not measure annular rings or current density. Use the [separate plated film checks](../checks/plated-HOLD.json), [drill review](../checks/geometry-HOLD.json) and [manufacturing request](../factory/RFQ.md) for those decisions. Both production lots remain on HOLD.
