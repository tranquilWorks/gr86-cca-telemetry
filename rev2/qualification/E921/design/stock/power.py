"""Independent fresh port model for the 7628 trial. Run as a separate process."""

import csv
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from native import E, Z, TRIAL, geometry, digest

A = E.parent / "E920" / "auxiliary"
sys.path.insert(0, str(A))
import rail_mesh as R

sys.path.insert(0, str(E / "power"))
import card_current as c
import b_sweep, report, pickup
from native import output

jobs = max(1, min(5, int(os.environ.get("GR86_THREADS", 4))))


def matrix(work, b):
    # Pin the 30 µm hot process and change the layer centres in this
    # disposable interpreter only. Probe every port used by switching.py.
    assert R.STACKS["7628B"] == (0, 0.253, 0.433, 1.087, 1.267, 1.520)
    R.STACKS["7628B"] = Z
    exe = work / "foil"
    subprocess.run(
        [
            "g++",
            "-std=c++17",
            "-ffp-contract=off",
            "-O3",
            E / "design/foil.cpp",
            "-o",
            exe,
        ],
        check=True,
    )
    groups = [
        ("+3V3", "R177.2", ["C201.1", "C204.1", "C801.1"], 0.05, True, None),
        ("3V3_SOURCE", "L151.2", R.SOURCES, 0.04, True, None),
        ("3V3_SOURCE", "L151.2", R.SOURCES, 0.05, True, None),
        ("3V3_SERIES", "R153.2", ["R177.1"], 0.04, True, None),
        (
            "3V3_VIN",
            "U152.9",
            "U151.1 U151.2 U151.16 C175.1 C151.1 C152.1 R415.1 C162.1".split(),
            0.04,
            False,
            None,
        ),
        ("GPS_VIN", "R415.2", ["U405.1", "C408.1", "C411.1"], 0.04, False, None),
        ("C175_RETURN", "C175.2", ["R176.1"], 0.04, False, None),
        ("SD_3V3", "U801.6", ["J801.4", "C803.1", "R816.1"], 0.05, True, None),
    ]

    def run(group):
        return R.matrices(exe, b, [group])

    with ThreadPoolExecutor(max_workers=jobs) as pool:
        rows = sum(pool.map(run, groups), [])

    def key(r):
        return (r["net"], r["source"], r["port1"], r["port2"], float(r["mesh_mm"]))

    orig = {key(x): x for x in csv.DictReader(open(A / "source-mesh-HOLD.csv"))}
    assert len({key(x) for x in rows}) == len(rows)
    for n in sorted({x["net"] for x in rows}):
        for f in ["mOhm", "sheet_nH"]:
            d = [
                (
                    abs(x[f] - float(orig[key(x)][f])),
                    key(x)[2],
                    key(x)[3],
                    float(orig[key(x)][f]),
                    x[f],
                )
                for x in rows
                if x["net"] == n and x[f] != ""
            ]
            if d:
                print(n, f, max(d))
    with (work / "source-mesh-HOLD.csv").open("w") as f:
        writer = csv.DictWriter(f, list(rows[0]), lineterminator=chr(10))
        writer.writeheader()
        writer.writerows(rows)
    return rows


def simulate(work, matrix):
    s = c.p.s
    exe = s.build(work, c.cpp())
    fields = (
        c.p.tr.FIELDS
        + "net_uC stored_uC err_uC slew_mV_us crossing244_us crossing50_us peakQ_uC peakU_uC first_us".split()
    )
    control = [(line, h) for line, h in c.commands() if h["model"] == "fitted"]
    s.pickup.HERE = matrix
    s.pickup.mesh.cache_clear()
    s.matrices.cache_clear()
    stock = []
    for i, r in enumerate(c.p.read(c.p.mesh / "transfer-service8-HOLD.csv")):
        if r["clears_cap_floors"] != "True":
            continue
        line, meta = c.p.command(
            i,
            int(r["path_C"]),
            float(r["source_V"]),
            float(r["RON_mOhm"]) / 1000,
            r["panel"].split("-")[0],
        )
        assert meta["stimulus"] != r["stimulus"]
        old, record = control[len(stock)]
        assert record["reference"] == r["id"]
        a, o = line.split(), old.split()
        a[0] = o[0]
        assert (
            len(a) == len(o) == 251
            and a[:52] == o[:52]
            and a[180:182] == o[180:182]
            and a[246:] == o[246:]
        )
        assert a[52:180] != o[52:180] and a[182:246] != o[182:246]
        stock.append((" ".join(a), record))
    assert len(stock) == len(control) == 24
    out = []

    def batch(tag, which, split):
        items = which[split::jobs]
        data = work / f"{tag}-{split}.in"
        dest = data.with_suffix(".csv")
        data.write_text("".join(k + "\n" for k, _ in items))
        subprocess.run([exe, data, dest], check=True)
        with dest.open() as f:
            rows = list(csv.DictReader(f, fieldnames=fields))
        assert len(items) == len(rows)
        return [
            dict(
                trial=tag,
                ref=m["reference"],
                **{
                    k: float(row[k])
                    for k in [
                        "peak_feed_mA",
                        "peak_drop_mV",
                        "trough_mA",
                        "max_abs_mV",
                        "host_min_V",
                        "card_min_V",
                        "err_uC",
                    ]
                },
            )
            for (line, m), row in zip(items, rows, strict=True)
            if line.split()[0] == row["id"]
        ]

    with ThreadPoolExecutor(max_workers=jobs) as pool:
        for tag, items in (("issued", control), ("stock", stock)):
            raw = sum(pool.map(lambda i: batch(tag, items, i), range(jobs)), [])
            assert len(raw) == 24 and max(r["err_uC"] for r in raw) < 0.001
            out += raw
            if tag == "issued":
                old = {
                    r["reference"]: r
                    for r in csv.DictReader(open(E / "power/socket-HOLD.csv"))
                    if r["model"] == "fitted"
                }
                assert all(
                    abs(r[k] - float(old[r["ref"]][k])) < 0.0001
                    for k in ("peak_feed_mA", "peak_drop_mV")
                    for r in raw
                )
            print(
                tag,
                max(r["peak_feed_mA"] for r in raw),
                max(r["peak_drop_mV"] for r in raw),
                sum(r["peak_feed_mA"] > 244 for r in raw),
                sum(r["peak_drop_mV"] > 50 for r in raw),
            )
    return out


def extended(work, write):
    # Redirect all table I/O to the new private matrix. No historical files change.
    assert work.is_absolute() and not work.is_relative_to(E.parents[2])
    assert c.p.s is b_sweep.s and c.p.s.pickup is pickup
    b_sweep.HERE = report.HERE = pickup.HERE = work
    pickup.mesh.cache_clear()
    b_sweep.s.matrices.cache_clear()
    sys.argv = ["b_sweep.py", "--extended", "--write", "--jobs", str(jobs)]
    b_sweep.main()

    def read(k):
        with (work / f"extended-{k}-HOLD.csv").open() as f:
            return list(csv.DictReader(f))

    summary = dict(
        artwork_sha256=TRIAL,
        scope="U151 port substitution only",
        status="UNSELECTED HOLD",
    )
    for kind, count, keys in [
        ("ac", 4264, ("phase_margin_deg", "gain_margin_dB")),
        ("step", 8688, ("low_mV", "high_mV", "lower_guard_mV", "upper_guard_mV")),
    ]:
        groups = read(kind)
        fine = read(kind + "-fine")
        extremes = read(kind + "-extrema")
        rows = extremes + fine
        assert sum(int(x["count"]) for x in groups) == count
        assert all(x["required"] == "True" and x["misses"] == "0" for x in groups)
        summary[kind] = dict(
            rows=count,
            refined=len(fine),
            minima={k: min(float(r[k]) for r in rows) for k in keys},
            groups=groups,
        )
    inputs = [work / "source-mesh-HOLD.csv", *sorted(work.glob("extended-*-HOLD.csv"))]
    assert len(inputs) == 7
    summary["inputs"] = {p.name: digest(p) for p in inputs}
    output("control", summary, write)


if __name__ == "__main__":
    assert __debug__ and sys.argv[2:] in ([], ["--write"])
    board = geometry(Path(sys.argv[1]))
    write = len(sys.argv) > 2
    with TemporaryDirectory() as temp:
        work = Path(temp).resolve()
        raw = matrix(work, board)
        output("mesh", raw, write)
        sd = simulate(work, work)
        assert all(
            sum(x["trial"] == tag and x["peak_feed_mA"] > 244 for x in sd) == 24
            for tag in ("issued", "stock")
        )
        assert all(
            sum(x["trial"] == tag and x["peak_drop_mV"] > 50 for x in sd) == 6
            for tag in ("issued", "stock")
        )
        output("socket", sd, write)
        extended(work, write)
