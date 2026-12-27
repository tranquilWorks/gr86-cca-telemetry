"""10 kOhm trials on the eight E9.21 sites. No KiCad edits or allocation."""

from pathlib import Path
import csv, sys
import json
import io
from decimal import Decimal as D

E = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(E / "design"))
sys.path.insert(0, str(E / "order"))
from pilot import read, breaks, best, CAPTURE
from contact import authority, objects, flash, budget, aff, sh, sweep, LIMITS


def candidate(work):
    board, _ = authority(work)
    parts = json.loads((E / "parts.json").read_bytes())
    refs = sorted(
        ref
        for ref, part in parts.items()
        if part.get("MPN") == "RNCF0603TKW10K0" and not part["dnp"]
    )
    assert refs == ["R123", "R132", "R185", "R813", "R815", "R817", "R819", "R820"]
    plots = {
        l: tuple(objects(work / "readback/films", e + s) for s in "sp")
        for l, e in ((0, "t"), (5, "b"))
    }
    proto = "R812"
    assert parts[proto]["MPN"] == "PLTU0805U1003LST5"
    fps = board["fp"]
    pads = {
        ref: sorted(
            (p for p in board["p"] if p["ref"] == ref and p["num"]),
            key=lambda p: p["num"],
        )
        for ref in [proto, *refs]
    }

    def norm(ref, polygon):
        x, y = fps[ref]["xy"]
        return aff.rotate(
            aff.translate(polygon, -x, -y), fps[ref]["angle"], origin=(0, 0)
        )

    def place(ref, polygon):
        return aff.translate(
            aff.rotate(polygon, -fps[ref]["angle"], origin=(0, 0)), *fps[ref]["xy"]
        )

    def records(l):
        for tr in board["t"]:
            if tr["l"] == l:
                yield (
                    "track",
                    tr["n"],
                    sh.LineString([tr["a"], tr["b"]]).buffer(tr["w"] / 2, quad_segs=64),
                )
        for v in board["v"]:
            yield "via", v["n"], sh.Point(v["xy"]).buffer(v["w"] / 2, quad_segs=64)
        for p in board["p"]:
            if l in p["l"]:
                for poly in p["poly"]:
                    yield p["ref"] + "." + p["num"], p["n"], sh.Polygon(poly)

    rec = {l: list(records(l)) for l in plots}
    tree = {l: sh.STRtree([s for _, _, s in entries]) for l, entries in rec.items()}
    for ref in refs:
        layer = fps[ref]["l"]
        for package, sample, dim in [
            ("0603", ref, tuple(25.4 * a for a in (0.058, 0.070, 0.027, 0.007))),
            ("0805", proto, LIMITS["PLTU0805"]),
        ]:
            neighbors = []
            worst = (1.0e9,)
            ct = 1.0e9
            axial = 1.0e9
            sample_layer = fps[sample]["l"]
            courts = [
                place(ref, norm(sample, sh.Polygon(c))) for c in fps[sample]["court"]
            ]
            for footprint, f in fps.items():
                if footprint == ref or f["l"] != layer:
                    continue
                for c in courts:
                    for polygon in f["court"]:
                        if c.intersection(sh.Polygon(polygon)).area > 1.0e-8:
                            neighbors.append(footprint)
            # Carry the actual copper, mask, paste and courtyard at
            # R812 to each target. The 0603 option keeps its existing
            # site. Opposing fixed conductors alone can veto an option.
            # This does not refill zones or certify net-class clearances.
            for i, p in enumerate(pads[sample]):
                region = sh.Polygon(p["poly"][0])
                trial = place(ref, norm(sample, region))
                dest = sh.Point(pads[ref][i]["xy"])
                assert trial.covers(dest)
                net = pads[ref][i]["n"]
                for index in tree[layer].query(trial.buffer(3.2)):
                    feature, other, shape = rec[layer][index]
                    if other == net or feature.startswith(ref + "."):
                        continue
                    worst = min(
                        worst,
                        (
                            trial.distance(shape),
                            feature,
                            other,
                            p["num"],
                            trial.intersection(shape).area,
                        ),
                    )
                for plot in plots[sample_layer]:
                    region = region.intersection(flash(plot, p["xy"]))
                land = norm(sample, region)
                if not i:
                    land = aff.rotate(land, 180, origin=(0, 0))
                x0, y0, x1, y1 = land.bounds
                assert x0 > 0
                ct = min(ct, budget(land, (x0 + x1) / 2, (x1 - x0, y1 - y0), dim)[0])
                axial = min(axial, sweep(land, dim, 0.175)[1])
            clearance, feature, other, pin, area = worst
            yield dict(
                ref=ref,
                package=package,
                sample=sample,
                terminal_spare_um=round(1000 * ct - 175, 3),
                minimum_chord_extent_um=round(1000 * axial, 3),
                courtyards=" ".join(sorted(set(neighbors))),
                other_at_pin=pin,
                feature=feature,
                other_net=other,
                overlap_mm2=round(area, 7),
                apart_um=round(1000 * clearance, 3),
                floor_spare_um=round(1000 * clearance - 150, 3),
                outer_spare_um=round(1000 * clearance - 160, 3),
                status="HOLD",
            )


def costs(sites):
    parts = [x for x in read(CAPTURE) if x["code"] == "C2482678"] + read(
        E / "sourcing/ten-sites-20261227.csv"
    )
    assert [x["listed_mpn"] for x in parts] == [
        "RNCF0603TKW10K0",
        "PLTU0603U1002LST5",
        "PLTU0805U1002LST5",
    ]
    assert [x["process"] for x in parts] == ["smtWeld", "manualWeld", "smtWeld"]
    assert all(
        x["canPresaleNumber"] == "0" and x["leastPatchNumber"] == x["lossNumber"] == "0"
        for x in parts
    )
    assert all(r["terminal_spare_um"] > 0 for r in sites)
    fit = [
        r["ref"]
        for r in sites
        if r["package"] == "0805" and not r["courtyards"] and r["outer_spare_um"] > 0
    ]
    assert fit == ["R132", "R817"]
    assert sum(r["overlap_mm2"] > 0 for r in sites) == 3
    for case, qty, starts, reserve in [
        ("pilot2", 2, 1, 0),
        ("pilot5", 5, 1, 0),
        ("lot25", 25, 1, 0),
        ("separate", 25, 2, 0),
        ("pooled", 50, 1, 0),
        ("stored", 50, 1, 1),
    ]:
        ref = None
        for name, assignment in [
            ("fitted", (8, 0, 0)),
            ("manual", (0, 8, 0)),
            ("collision", (0, 0, 8)),
            ("two_sites", (8 - len(fit), 0, len(fit))),
        ]:
            total = D(0)
            buy = []
            for p, count in zip(parts, assignment, strict=True):
                units = 0
                if count:
                    needed = max(count * qty + reserve, int(p["preMinPurchaseNum"]))
                    _, cost, units = best(breaks(p), needed)
                    total += cost * starts
                buy.append(units * starts)
            if ref is None:
                ref = total
            yield dict(
                case=case,
                option=name,
                existing=buy[0],
                manual0603=buy[1],
                trial0805=buy[2],
                list_USD=total,
                incremental_USD=total - ref,
                per_board_USD=(total / (qty * starts)).quantize(D(".00001")),
                status="HOLD",
            )


def save(prefix, rows):
    path = E / "sourcing" / ("ten-" + prefix + "-HOLD.csv")
    buf = io.StringIO()
    w = csv.DictWriter(buf, list(rows[0]), lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    if sys.argv[2:] == ["--write"]:
        path.write_text(buf.getvalue())
    assert path.read_text() == buf.getvalue()


if __name__ == "__main__":
    if not __debug__ or sys.argv[2:] not in ([], ["--write"]):
        raise SystemExit("enable assertions")
    sites = list(candidate(Path(sys.argv[1])))
    save("fit", sites)
    save("split", list(costs(sites)))
    print(
        "E9.21 PLTU challenge, 8 sites, 3 overlaps, 6 layout conflicts, 24 price comparisons. HOLD."
    )
