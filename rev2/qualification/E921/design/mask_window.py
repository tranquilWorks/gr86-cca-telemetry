"""2 oz mask process decisions on the actual E921 lands and plots. Units in mm."""

from pathlib import Path
import sys
from reflow import objects, authority, sh, aff, flash, GerberFile, object_shape
from plotted import E, check

sys.path.insert(0, str(E / "factory"))
from land_process import copper


def um(x):
    return round(x * 1000, 3)


def widths(g):
    a, b, c, d = g.bounds
    return (c - a, d - b)


def series(work, board, ref, ids, suffix, axis, foil):
    # Axis across the TI trio after placement on its actual board face.
    pins = {p["num"]: p for p in board["p"] if p["ref"] == ref and p["num"] in ids}
    assert len(pins) == 3
    pos = board["fp"][ref]["xy"][axis]
    pad = {k: sh.Polygon(p["poly"][0]) for k, p in pins.items()}
    prints = objects(work / "readback/films", suffix + "p")
    rows = []
    for folder in ("readback", "read10"):
        films = work / folder / "films"
        ink = objects(films, suffix + "s")
        opening = {k: flash(ink, p["xy"]) for k, p in pins.items()}
        metal = copper(next(films.glob("*.g" + suffix + "l")), object_shape, GerberFile)
        # Use actual X2 conductor names, including tracks and poured copper.
        tree = sh.STRtree([aff.scale(g, yfact=-1, origin=(0, 0)) for _, g in metal])
        middle = ids[1]
        output = []
        for k, p in pins.items():
            land = pad[k]
            mask = opening[k]
            assert (um(widths(land)[axis]), um(widths(mask)[axis])) == (350, 250)
            assert land.covers(mask) and um(land.boundary.distance(mask)) == 50
            cuts = [
                prints.geometries[j] for j in prints.query(mask, predicate="intersects")
            ]
            assert len(cuts) == (1 if suffix == "b" else 2)
            assert all(
                um(widths(c)[axis]) == 250 and mask.covers(c.centroid) for c in cuts
            )
            current = p["xy"][axis] - pos
            assert um(abs(current)) == (
                0 if k == middle else 510 if suffix == "t" else 515
            )
            if k == middle:
                continue
            # Hold the middle fixed. A 200 um copper gap with TI's 250 um
            # opening and 50 um inset on both lands requires 550 um pitch.
            direction = 1 if current > 0 else -1
            for mode, pitch, width in [
                ("issued", abs(current), 0.25),
                ("spread", 0.55, 0.25),
                ("narrow", 0.5, 0.2),
            ]:
                delta = direction * pitch - current
                # Radially eroded copper and mask represent one unissued
                # narrow alternative, not a supplier or TI modification.
                erosion = (0.25 - width) / 2
                shift = {"xy"[axis] + "off": delta}
                trial = aff.translate(land.buffer(-erosion), **shift)
                other = pad[middle].buffer(-erosion)
                trial_mask = aff.translate(mask.buffer(-erosion), **shift)
                gap = trial.distance(other)
                web = trial_mask.distance(opening[middle].buffer(-erosion))
                assert um(gap) == um(pitch - width - 0.1)
                assert um(web) == um(gap) + 100
                # Compare a move of this outer pad to *fixed* foreign metal.
                # In narrow mode also remove the old middle pad flash from
                # the search, retaining its traces and surrounding metal.
                foreign = []
                center_flashes = 0
                for j in tree.query(trial, predicate="dwithin", distance=0.65):
                    n = metal[j][0]
                    g = tree.geometries[j]
                    if n == p["n"]:
                        continue
                    if n == pins[middle]["n"] and all(
                        abs(a - b) < 0.00001
                        for a, b in zip(g.bounds, pad[middle].bounds)
                    ):
                        center_flashes += 1
                        continue
                    foreign.append((trial.distance(g), n))
                assert center_flashes == 1
                clearance, net = min(foreign)
                ratio = min(
                    (a := c.buffer(-erosion - 0.003)).area / (a.length * foil)
                    for c in cuts
                )
                # At the straight transverse section, the minimum 0.20
                # terminal and TI centerline displace by 0.100 more, in
                # the unfavorable direction. No registration credit.
                chord = 0.1 + width / 2 - abs(pitch - 0.5) - 0.1
                output.append(
                    dict(
                        land=ref + "." + k,
                        center=middle,
                        trial=mode,
                        pitch_um=um(pitch),
                        width_um=um(width),
                        inset_um=um(land.boundary.distance(mask)),
                        gap_um=um(gap),
                        bridge_um=um(web),
                        copper_vs_200_um=um(gap - 0.2),
                        transverse_overlap_um=um(chord),
                        other_net=net,
                        other_gap_um=um(clearance),
                        other_vs_160_um=um(clearance - 0.16),
                        foil_um=um(foil),
                        cut_ratio_inset3=round(ratio, 6),
                        status="HOLD",
                    )
                )
        rows.append(output)
    assert rows[0] == rows[1], rows
    return rows[0]


if __name__ == "__main__":
    if not __debug__ or sys.argv[2:] not in ([], ["--write"]):
        raise SystemExit("assertions required")
    work = Path(sys.argv[1])
    board, _ = authority(work)
    rows = series(work, board, "U1401", ("9", "10", "11"), "t", 1, 0.115) + series(
        work, board, "U202", ("1", "2", "3"), "b", 0, 0.120
    )
    assert len(rows) == 12
    issued = [r for r in rows if r["trial"] == "issued"]
    spread = [r for r in rows if r["trial"] == "spread"]
    narrow = [r for r in rows if r["trial"] == "narrow"]
    assert len(issued) == len(spread) == len(narrow) == 4
    assert all(
        r["gap_um"] >= 160
        and r["bridge_um"] >= 260
        and r["other_vs_160_um"] >= 0
        and r["cut_ratio_inset3"] > 0.66
        and r["transverse_overlap_um"] >= 110
        for r in issued
    )
    assert all(r["gap_um"] == 200 for r in spread + narrow)
    assert {r["land"] for r in spread if r["other_vs_160_um"] < 0} == {
        "U1401.9",
        "U1401.11",
        "U202.3",
    }
    assert all(r["cut_ratio_inset3"] < 0.66 for r in narrow)
    check("mask-window-HOLD.csv", rows, bool(sys.argv[2:]))
    print("Two plotters, four boundary pairs, twelve mask process comparisons. HOLD.")
