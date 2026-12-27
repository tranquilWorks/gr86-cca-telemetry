"""Film equivalence, pressure return and enclosure comparisons on the unissued board."""

from native import geometry, E, Z, TRIAL, output, digest
from pathlib import Path
from tempfile import TemporaryDirectory
import os
import sys
import subprocess
import csv
from concurrent.futures import ThreadPoolExecutor


def films(work, b, write):
    sys.path.insert(0, str(E / "design"))
    import plotted as p, returns as r

    export = (
        E.parents[1]
        / "reviews/ASC-R2D-B3-E6-engineering/tools/export_electrical_test.py"
    )
    board = work / "cad/GR86_Rev1.kicad_pcb"
    layers = "F.Cu,In1.Cu,In2.Cu,In3.Cu,In4.Cu,B.Cu,F.Mask,B.Mask,F.Silkscreen,B.Silkscreen,Edge.Cuts"
    runs = []
    for v, name in ((9, "readback"), (10, "read10")):
        cli = os.environ["K" + str(v)]
        folder = work / name
        target = folder / "films"
        target.mkdir(parents=True)
        args = ["-o", str(target) + "/", board]
        subprocess.run(
            [
                cli,
                "pcb",
                "export",
                "gerbers",
                "--layers",
                layers,
                "--precision",
                "6",
                "--subtract-soldermask",
                *args,
            ],
            check=True,
        )
        subprocess.run(
            [
                cli,
                "pcb",
                "export",
                "drill",
                "--format",
                "excellon",
                "--drill-origin",
                "absolute",
                "--excellon-separate-th",
                "--excellon-units",
                "mm",
                *args,
            ],
            check=True,
        )
        subprocess.run(
            ["python3", "-I", "-B", export, board, folder / "test.d356", "--kicad-cli", cli],
            check=True,
        )
        (folder / "geometry.json").write_bytes(
            (work / "evidence/board.json").read_bytes()
        )
        runs.append(p.plated(folder, v, b))
    (a, g), (z, h) = runs
    for k in ("test_sha256", "nets", "records", "plated_barrels"):
        assert a[k] == z[k]
    assert all(m.equals(n) for m, n in zip(g, h, strict=True))
    g = r.copper(work / "readback")
    data = r.study(b, g)
    links = r.stitches(b, g)
    audit = r.scrutiny(b, *data)
    assert len(links) == len(b["v"]) - 356
    nearest = {}
    for prefix in ("USB_D", "SD_", "CAN2_SCK"):
        subset = [v for v in links if v["net"].startswith(prefix)]
        nearest[prefix] = dict(
            count=len(subset), max_mm=round(max(v["centers_mm"] for v in subset), 9)
        )
    output(
        "films",
        dict(
            artwork_sha256=TRIAL,
            status="UNSELECTED HOLD",
            k9=a,
            k10=z,
            ground_stitches=356,
            nearest=nearest,
            returns=audit,
        ),
        write,
    )


def oil(work, b, write):
    sys.path.insert(0, str(E / "interfaces"))
    import returns, foil

    foil.STACKS["7628B"] = Z
    with TemporaryDirectory() as d:
        destination = returns.P = Path(d).resolve()
        data = (work / "evidence/board.json").read_bytes()
        subprocess.run(
            [
                "g++",
                "-std=c++17",
                "-O3",
                "-ffp-contract=off",
                E / "design/foil.cpp",
                "-o",
                destination / "foil",
            ],
            check=True,
        )
        with ThreadPoolExecutor(
            max_workers=min(3, int(os.environ.get("GR86_THREADS", 3)))
        ) as pool:
            list(
                pool.map(
                    lambda h: returns.compute(data, h, destination),
                    (0.1, 0.135, 0.115, 0.125),
                )
            )
        returns.summary(destination, True)
        with (destination / "four-reserve-HOLD.csv").open() as f:
            rows = [
                r
                for r in csv.DictReader(f)
                if r["TCR"] == "2222"
                and r["start"] == "floating"
                and r["n_sigma"] == "3"
                and r["primary"] == "True"
            ]
        assert len(rows) == 4 and [float(r["spare_ppm"]) > 0 for r in rows] == [
            True,
            True,
            False,
            False,
        ]
        output(
            "oil",
            dict(
                artwork_sha256=TRIAL,
                status="UNSELECTED HOLD",
                projection=rows,
                tables={p.name: digest(p) for p in sorted(destination.glob("*.csv"))},
            ),
            write,
        )


def heat(work, b, write):
    sys.path.insert(0, str(E / "case"))
    from wall import grid, coupled, spread, press

    pcb = (work / "cad/GR86_Rev1.kicad_pcb").read_text()
    assert grid.stackup().equals(grid.outline(pcb))
    # Retain the hot, thin process and use new layer centres.
    grid.foil.STACKS["7628B"] = Z
    m = grid.foil_map(b, 0.5)
    void = dict(coupled.solid(b, work / "readback/films"))
    layout = list(coupled.panels(m, void, "guaranteed", press.COLUMNS))
    rooms = list(spread.rooms(b))
    assert len(rooms) == 237 and all(x["clear"] for x in rooms)
    orig = spread.profiles

    def stress():
        for key, watts in orig():
            for ref in ("R203", "R1407"):
                watts[ref] = watts.get(ref, 0) + 0.014
            yield key, watts

    spread.profiles = stress
    out = []
    with TemporaryDirectory() as d:
        solver = grid.compile_solver(Path(d).resolve())
        for spec in [
            s for s in spread.SURFACES if s[0] in ("first", "local", "local_duct")
        ]:
            data = spread.solve(solver, b, m, layout, spec)
            print(spec[0], data[-1])
            for r in spread.summarize(spec, data, []):
                if (
                    r["U_K_W"] != 35
                    or r["D_K_W"] not in (50, 65, 75)
                    or r["wall_K_W"] not in (0.50, 0.75, 1.0)
                ):
                    continue
                out.append(r)
    assert len(out) == 27
    output("wall", out, write)


if __name__ == "__main__":
    assert __debug__ and sys.argv[3:] in ([], ["--write"])
    task = {"films": films, "heat": heat, "oil": oil}[sys.argv[1]]
    work = Path(sys.argv[2]).resolve()
    assert not work.is_relative_to(E.parents[2])
    task(work, geometry(work), len(sys.argv) > 3)
