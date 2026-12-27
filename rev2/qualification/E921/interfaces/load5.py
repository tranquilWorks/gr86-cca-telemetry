"""Load the retained switched regulator at X, in addition to the injected error.
Engineering counterfactual only. Keep adverse and zero-extra cases traceable.
"""

from pathlib import Path
import csv, tempfile, os, sys, shutil, subprocess, copy
import io
from concurrent.futures import ThreadPoolExecutor
from collections import defaultdict

HERE = Path(__file__).resolve().parent
OLD = HERE.parents[1] / "E920/buck"
sys.path.insert(0, str(HERE.parent / "power"))
import rails

sys.path.insert(0, str(OLD))
import input_socket as sd, input_mix as mix, input_tps as tps, input_recovery as recover
from input_network import ports
from input_watch import alarm, LEGS
import physical, recorder, input_samples, input_coupled

JOBS = int(os.getenv("GR86_THREADS", "8"))
# Width, table, matrix, physical index
CASES = (
    (90, "launch", "cold", 134),
    (80, "launch", "hot", 82),
    (80, "mix", "hot", 19),
    (80, "tps", "hot", 52),
    (80, "tps", "hot", 246),
    (90, "storage", "cold", 199),
    (80, "recovery", "hot", 10),
)


def raw(w, key):
    name = "pwm" + ("" if w == 90 else "80") + "-" + key + "-HOLD.csv"
    return OLD / name


def get(case):
    w, k, m, n = case
    with raw(w, k).open() as f:
        r = list(csv.DictReader(f))[n]
    assert r["matrix"] == m, (case, r["matrix"])
    return r


def prepare(case, p, d):
    w, k, m, n = case
    r = get(case)
    if k == "tps":
        return tps.build(p, d, *list(tps.trials())[n])[0]
    n = int(r["index"])
    if k == "mix":
        spec, att, mode, _ = list(mix.trials())[n]
        seq = (
            spec["early"],
            spec["branch"],
            spec["phase"],
            spec["volts"],
            spec["switch"],
            spec["filter"],
            3.0,
            25.0,
            "none",
        )
        q, _ = tps.build(
            p, d, seq, spec["style"], spec["loadC"], spec["late"], spec["fs_MHz"]
        )
        q["changes"].update((k, spec[k]) for k in mix.PRIMARY)
        q["network"].update((k, spec[k]) for k in mix.NETWORK)
        return q | dict(attempts=att, mode=mode)
    if k == "recovery":
        (
            line,
            dip,
            phase,
            late,
            chatter,
            glitch,
            n,
            style,
            cap,
            f,
            hold,
            maxY,
            shunt,
            demag,
            rev,
            esr,
            extra,
        ) = list(recover.profiles(False))[n]
        seq = ("1V8", True, phase, line, f, "resonant", 3.0, 25.0, "none")
        q, _ = tps.build(p, d, seq, style, cap, late, 0.56 if phase else 0.44)
        (d / "after").write_text(f"{hold} {shunt} {demag} {rev}")
        q["changes"].update(dip_V=dip, chatter=chatter, glitch=glitch)
        if rev:
            q["network"].update(yu=376.0, ye=esr, logicExtra=0.003 + extra)
        if maxY:
            q["network"].update(yu=564.0, yy=34.6632, cap175=34.32)
        return q | dict(attempts=n)
    part = sd.launches if k == "launch" else sd.storage
    seq, style, cap, late, fs, bulk, esr, extra = list(part(m))[n]
    q, _ = tps.build(p, d, seq, style, cap, late, fs)
    if bulk:
        q["network"].update(yu=bulk, ye=esr, logicExtra=0.003 + extra)
    return q


def instrument(p, original, recovery):
    src = (recover.harness if recovery else tps.instrument)(p, original)
    for a, b in [
        ("static int tracker;", "static int tracker; static double usbExtra;"),
        (
            '    ifstream config(string(argv[2])+"/feed");',
            '    ifstream usb(string(argv[2])+"/usb"); if(!(usb>>usbExtra))throw runtime_error("usb");\n    ifstream config(string(argv[2])+"/feed");',
        ),
        ("Supervisor uv;", "Supervisor uv; double vUsb=0;"),
        (
            "double ix=(c.currentError+",
            """double usbI=usbExtra*norm(w.X/4.5);
        if(usbExtra>=.010) {
            // Separate passive input capacitor. Two pressure loads,
            // one update per PWM period. T in us, C in uF.
            const double rf=3920.;
            const double cf=usbExtra<.015 ? 1.34 : usbExtra<.025 ? 7.34 : usbExtra<.035 ? 2.85 : 15.6;
            usbI=(w.X-vUsb)/rf;
            vUsb+=T*(usbI-.00060*norm((vUsb-1.5)/.2))/cf;
        }
        double ix=usbI+(c.currentError+""",
        ),
    ]:
        assert src.count(a) == 1, a
        src = src.replace(a, b)
    return src


def inputs(out, w):
    for part in ("native", "returns", "terminals"):
        shutil.copyfile(raw(w, part), out / f"pwm-{part}-HOLD.csv")


def runner(tmp, pressures):
    groups = defaultdict(list)
    for case in CASES:
        w, k, m, n = case
        groups[w, m, k == "recovery"].append(case)
    prepared = []
    with alarm(LEGS):
        for (w, m, fall), items in groups.items():
            d = tmp / f"{w}-{m}-{fall}"
            d.mkdir()
            inputs(d, w)
            p = ports(d, m)
            base = recorder.harness
            src = instrument(p, base, fall)
            jobs = []
            for case in items:
                loc = d / str(len(jobs))
                q = prepare(case, p, loc)
                for x in pressures:
                    wd = d / str(len(jobs))
                    if wd != loc:
                        shutil.copytree(loc, wd)
                    (wd / "usb").write_text(str(x * 0.001))
                    jobs.append((case, x, copy.deepcopy(q)))
            prepared.append((d, jobs, src))

    def simulate(t):
        d, jobs, src = t
        file = d / "test.cpp"
        file.write_text(src)
        exe = d / "model"
        subprocess.run(
            [
                "g++",
                "-std=c++17",
                "-O3",
                "-ffp-contract=off",
                "-Wall",
                "-Wextra",
                "-Werror",
                file,
                "-o",
                exe,
            ],
            check=True,
        )
        return exe

    with ThreadPoolExecutor(min(JOBS, len(prepared))) as pool:
        exes = list(pool.map(simulate, prepared))
    os.environ["SD_JOBS"] = str(max(1, JOBS // len(exes)))

    def solve(first):
        (d, jobs, src), exe = first
        rows = recorder.solve(d, exe, [q for _, _, q in jobs])
        for i, ((case, x, q), row) in enumerate(zip(jobs, rows, strict=True)):
            path = d / str(i)
            meta = input_samples.measurements(path, row)
            meta.update(input_coupled.read_stats(path))
            meta.update(row)
            w, k, m, n = case
            yield dict(
                width=w,
                family=k,
                matrix=m,
                ordinal=n,
                load=LABELS.get(x, str(x) + "mA"),
                **{a: float(meta[a]) for a in KEYS},
            )

    with ThreadPoolExecutor(min(JOBS, len(prepared))) as pool:
        return sum(pool.map(lambda pair: list(solve(pair)), zip(prepared, exes)), [])


KEYS = "raw128_A inclusive128_A cycle128_A sd128_A write128_A IL_high_A minimum_guard_mV minimum_effective_off_spare_ns demand_minX demand_minY".split()
LABELS = {10.0: "1.34uF", 20.0: "7.34uF", 30.0: "2.85uF", 40.0: "15.60uF"}


def controls():
    # Re-select witnesses for ten extrema, including ties. No generalization to unseen cases.
    allrows = {}
    for width in (90, 80):
        for k in ("launch", "storage", "mix", "tps", "shape", "recovery", "ft"):
            with raw(width, k).open() as f:
                for i, r in enumerate(csv.DictReader(f)):
                    if rails.installed(k, r):
                        allrows[width, k, r["matrix"], i] = r
    assert len(allrows) == 1592 and all(
        float(r["currentError"]) == 0.01 for r in allrows.values()
    )
    for key in KEYS:
        f = min if key.startswith(("minimum", "demand")) else max
        assert f(float(allrows[t][key]) for t in CASES) == f(
            float(r[key]) for r in allrows.values()
        ), key


def main():
    controls()
    sweep = (0.0, 0.60, 1.40, 2.40, 4.75, -0.60, -2.40, *LABELS)
    with tempfile.TemporaryDirectory() as tmp:
        rows = runner(Path(tmp), sweep)
    assert len(rows) == len(CASES) * len(sweep)
    for r in rows:
        if r["load"] == "0.0mA":
            ref = get((r["width"], r["family"], r["matrix"], r["ordinal"]))
            assert all(abs(r[k] - float(ref[k])) <= 1e-6 for k in KEYS)
        assert max(r[k] for k in KEYS[:5]) < 0.930 and r["IL_high_A"] < 1.25
        assert (
            min(r[k] for k in KEYS[6:8]) > 0
            and r["demand_minX"] > 4.87
            and r["demand_minY"] > 4.70
        )
    buf = io.StringIO()
    w = csv.DictWriter(buf, list(rows[0]), lineterminator="\n")
    w.writeheader()
    for r in rows:
        w.writerow(
            {k: format(v, ".10g") if isinstance(v, float) else v for k, v in r.items()}
        )
    file = HERE / "reference-load-HOLD.csv"
    if sys.argv[1:] == ["--write"]:
        file.write_text(buf.getvalue())
    assert file.read_text() == buf.getvalue()
    print(len(rows), "switched cases incl", len(CASES), "matched controls")


if __name__ == "__main__":
    main()
