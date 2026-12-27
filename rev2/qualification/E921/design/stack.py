"""Fresh differential coupon and routed L4 screening on JLC061621-7628.

Never replace selected copper or infer a supplier tolerance from this screen.
"""

import argparse
import csv
import hashlib
import io
import math
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

E = Path(__file__).resolve().parents[1]
HIST = E.parent / "E912/checks/lines/process.csv"
KERNEL = E.parent / "modes.cpp"
GPU = E / "design/stack.cu"
WIDTHS = (0.15, 0.175, 0.18)
MODES = ("nominal", "precision", "request", "adverse")


def rows(path):
    with path.open() as src:
        return list(csv.DictReader(src))


def samples():
    assert (
        hashlib.sha256(HIST.read_bytes()).hexdigest()
        == "3d842e20e52d145c8c16c82537829e775c12b1a22a0e773898695d91908c0c64"
    )
    # Preserve both traces, the coupon and both plane and side boundaries.
    ref = [r for r in rows(HIST) if r["section"] == "7628B"]
    assert len(ref) == 420
    result = []
    for w in WIDTHS:
        for n, r in enumerate(ref):
            assert r["track"] in {"coupon", "parallel-1", "parallel-2"}
            assert r["variant"] in MODES
            width = round(float(r["width"]) + w - 0.15, 8)
            gap = round(float(r["pitch_mm"]) - width, 8)
            h = round(float(r["core"]) * 0.25 / 0.15, 8)
            d = 0.406 if float(r["opposite"]) == 0.624 else 1.2
            assert float(r["opposite"]) in {0.624, 1.2}
            dims = (
                1,
                2,
                width,
                gap,
                h,
                float(r["t"]),
                float(r["Dk"]),
                float(r["side"]),
                d,
            )
            result.append((w, r["variant"], n, r["track"], dims))
    return result


def field(path, keys, cuda):
    dims = list(dict.fromkeys(keys))
    inputs = "".join(" ".join(map(str, (i, *d))) + "\n" for i, d in enumerate(dims))
    p = subprocess.run(
        [path],
        input=inputs,
        check=True,
        text=True,
        stdout=subprocess.PIPE,
        env=dict(
            os.environ,
            OMP_NUM_THREADS=str(min(4, int(os.environ.get("GR86_THREADS", "3")))),
        ),
    )
    result = {}
    for r in csv.DictReader(io.StringIO(p.stdout)):
        i = int(r["id"])
        assert 0 <= i < len(dims) and dims[i] not in result
        z = float(r["Zdiff"]) if cuda else 2 * float(r["odd_ohm"])
        assert math.isfinite(z) and 50 < z < 150
        if cuda:
            assert (
                0 <= float(r["residual"]) < 1e-10
                and 0 <= float(r["relative_net_charge"]) < 2e-6
            )
        result[dims[i]] = z
    assert set(dims) == set(result)
    return result


def evaluate(tmp, nvcc):
    assert (
        hashlib.sha256(KERNEL.read_bytes()).hexdigest()
        == "89df8d2d8772a5db6904abed12fc39a64163869d6d382f0ceb77d3923ad1e732"
    )
    subprocess.run(
        [
            "g++",
            "-O3",
            "-std=c++17",
            "-fopenmp",
            "-ffp-contract=off",
            KERNEL,
            "-o",
            tmp / "cpu",
        ],
        check=True,
    )
    exe = tmp / "cpu"
    if nvcc:
        exe = tmp / "gpu"
        subprocess.run(
            [nvcc, "-O3", "-std=c++17", "-arch=sm_80", "--fmad=false", GPU, "-o", exe],
            check=True,
        )
    data = samples()
    base = field(exe, [r[-1] for r in data], bool(nvcc))

    def group(w, mode):
        return [r for r in data if r[:2] == (w, mode)]

    extreme = []
    for w in WIDTHS:
        for v in MODES:
            for tag in ("coupon", "parallel"):
                part = [r for r in group(w, v) if r[3].startswith(tag)]
                extreme.extend(fn(part, key=lambda x: base[x[-1]]) for fn in (min, max))

    def fine(d):
        return (1, 3, *d[2:])

    refined = field(exe, [fine(d) for *_, d in extreme], bool(nvcc))
    print(
        len(data),
        "sections,",
        len(base),
        "unique coarse and",
        len(refined),
        "refined",
        flush=True,
    )
    if nvcc:
        cpu = field(tmp / "cpu", [k for *_, d in extreme for k in (d, fine(d))], False)
        diff = max(abs(z - (base | refined)[k]) for k, z in cpu.items())
        print(len(cpu), "independent CPU comparisons. Maximum difference", diff, "ohm")
        assert diff < 0.0001
    summary = []
    edge = []
    for w in WIDTHS:
        for v in MODES:
            g = group(w, v)
            values = [base[d] for *_, d in g]
            changes = []
            for a, b, n, track, d in extreme:
                if (a, b) != (w, v):
                    continue
                z = refined[fine(d)]
                values.append(z)
                changes.append(abs(z - base[d]))
                edge.append(
                    dict(
                        width_mm=w,
                        mode=v,
                        track=track,
                        row=n,
                        etch_mm=d[2],
                        gap_mm=d[3],
                        core_mm=d[4],
                        copper_mm=d[5],
                        Dk=d[6],
                        side_mm=d[7],
                        opposite_mm=d[8],
                        coarse=round(base[d], 6),
                        fine=round(z, 6),
                    )
                )
            margin = min(min(values) - 81, 99 - max(values))
            assert len(changes) == 4
            summary.append(
                dict(
                    width_mm=w,
                    mode=v,
                    sections=len(g),
                    refined=len(changes),
                    outside=sum(not 81 <= z <= 99 for z in values),
                    min_ohm=round(min(values), 6),
                    max_ohm=round(max(values), 6),
                    min_spare=round(margin, 6),
                    mesh_change=round(max(changes), 6),
                    extra_mesh_stress=round(margin - max(changes), 6),
                    status="HOLD",
                )
            )
    return (summary, edge)


def run():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--cpu", action="store_true")
    args = parser.parse_args()
    if not __debug__:
        raise SystemExit("Enable assertions")
    nvcc = os.getenv("NVCC") or shutil.which("nvcc") or "/usr/local/cuda-12.4/bin/nvcc"
    if args.cpu or not Path(nvcc).is_file():
        nvcc = None
    with tempfile.TemporaryDirectory() as scratch:
        tables = evaluate(Path(scratch), nvcc)
    for name, table in zip(("stack", "stack-extrema"), tables, strict=True):
        p = E / "checks/si" / (name + "-HOLD.csv")
        if args.write:
            assert nvcc, "Publish the GPU screen after CPU confirmation"
            with p.open("w") as out:
                w = csv.DictWriter(out, fieldnames=table[0], lineterminator="\n")
                w.writeheader()
                w.writerows(table)
        earlier = rows(p)
        for r, old in zip(table, earlier, strict=True):
            assert r.keys() == old.keys()
            for k, x in r.items():
                if k in {
                    "min_ohm",
                    "max_ohm",
                    "min_spare",
                    "mesh_change",
                    "extra_mesh_stress",
                    "coarse",
                    "fine",
                }:
                    assert abs(float(old[k]) - x) < (0.000001 if nvcc else 0.0003), (
                        name,
                        k,
                        x,
                        old[k],
                    )
                    assert (x < 0) == (float(old[k]) < 0)
                else:
                    assert str(x) == old[k], (name, k, x, old[k])
    for r in tables[0]:
        print(
            r["width_mm"],
            r["mode"],
            r["outside"],
            r["min_ohm"],
            r["max_ohm"],
            r["extra_mesh_stress"],
        )


if __name__ == "__main__":
    run()
