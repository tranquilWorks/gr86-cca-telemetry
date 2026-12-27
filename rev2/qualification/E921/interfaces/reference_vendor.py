"""Falsification test for a possible USB reference using TI's civilian macro.
The Q1 product limits and the station gates are independent requirements.
Do not redistribute the vendor model. Pin both the ZIP and its private library.
"""

from pathlib import Path
import csv, hashlib, io, os, sys, tempfile, zipfile, subprocess as sp
import numpy as np
from concurrent.futures import ThreadPoolExecutor

HERE = Path(__file__).resolve().parent
SPICE = Path(os.environ["NGSPICE"]).resolve()
MOD = Path(
    os.environ.get(
        "NG_XTRADEV", SPICE.parents[1] / "lib/x86_64-linux-gnu/ngspice/xtradev.cm"
    )
).parent


def setup(path):
    raw = Path(os.environ["TI_REF35125_MODEL"]).read_bytes()
    assert (
        hashlib.sha256(raw).hexdigest()
        == "254d04852e3bd0e4ae9f019b84cefc5caaaacd975b596a57be36c3d259890d2f"
    )
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        lib = z.read("REF35125_PSPICE/REF35.lib")
    assert (
        hashlib.sha256(lib).hexdigest()
        == "05794b68e84b2294233d7dbcdf44407af19609b945b8002c04e5a33f9165e240"
    )
    # Resolve the fallback default on the generic helper. The REF35125 wrapper
    # still supplies its actual value. Do not touch any device equations.
    lines = lib.splitlines(keepends=True)
    assert (
        b".SUBCKT REF35125" in lines[64]
        and b"{1.25}" in lines[65]
        and b"{Vref}" in lines[67]
    )
    assert (
        b".SUBCKT REF35XX_0" in lines[124]
        and lines[125].strip() == b"+ PARAMS: Vout_={Vref}"
    )
    lines[125] = lines[125].replace(b"{Vref}", b"1.25")
    (path / "ref.lib").write_bytes(b"".join(lines))
    (path / ".spiceinit").write_text(
        "set ngbehavior=psa\n"
        + "".join(
            "codemodel " + str(MOD / (name + ".cm")) + "\n"
            for name in ("analog", "xtradev", "spice2poly")
        )
    )


def solve(root, n, net, file, cols):
    path = root / n
    path.mkdir()
    (path / ".spiceinit").write_bytes((root / ".spiceinit").read_bytes())
    (path / "c.cir").write_text(net)
    proc = sp.run(
        [SPICE, "-b", "c.cir"], cwd=path, text=True, capture_output=True, timeout=180
    )
    if proc.returncode or not (path / file).is_file():
        raise RuntimeError((n, proc.returncode, proc.stderr[-600:]))
    out = np.loadtxt(path / file, usecols=cols).T
    assert np.isfinite(out).all() and np.all(np.diff(out[0]) > 0)
    return out


def control(root):
    deck = """Visible load dependence at 1.75 V and 1.7 V
.param pi=3.141592653589793
.include ../ref.lib
Vx in 0 pwl(0 0 .2m 0 .25m 1.75 1450m 1.75 1450.1m 1.70 2900m 1.70)
Ci in 0 .1u
Xdet 0 in in nr o REF35125
Co o 0 10u
Iload o 0 pwl(0 0 700m 0 700.1m .25m 975m .25m 975.1m 10m 1250m 10m 1250.1m 0 2150m 0 2150.1m .25m 2425m .25m 2425.1m 10m 2700m 10m 2700.1m 0 2900m 0)
Rnr nr 0 1T
.temp 25
.options method=gear reltol=0.00001 gmin=1e-12
.control
tran 50u 2900m 0 50u
set numdgt=12
wrdata longout v(in) v(o)
quit
.endc
.end
"""

    def steady(dt):
        t, i, o = solve(
            root,
            "control" + str(dt),
            deck.replace("50u ", str(dt) + "u ").replace(
                " 50u\n", " " + str(dt) + "u\n"
            ),
            "longout",
            (0, 1, 3),
        )
        assert t[-1] >= 2.9 - 1e-8
        for k in (699, 974, 1249, 1449, 2149, 2424, 2699, 2899):
            v = o[(t * 1000 > k - 20) & (t * 1000 <= k)]
            yield dict(
                step_us=dt,
                ms=k,
                input_V=np.interp(k * 0.001, t, i),
                low_V=min(v),
                high_V=max(v),
                sample_V=np.interp(k * 0.001, t, o),
            )

    coarse, fine = [list(steady(dt)) for dt in (50, 20)]
    for a, b in zip(coarse, fine, strict=True):
        assert (
            abs(b["sample_V"] - a["sample_V"]) < 1.0e-6
            and b["high_V"] - b["low_V"] < 1.0e-6
        )
    # Two very long settling windows and a repeat at the low input.
    for off in (0, 4):
        a, b, c, d = (r["sample_V"] for r in fine[off : off + 4])
        assert (
            abs(a - 1.25) < 0.000625
            and 0.0016 < a - b < 0.0017
            and 0.0017 < a - c < 0.0019
            and 0.0033 < d - c < 0.0035
        )
    save("dc", coarse + fine)


def save(tag, rows):
    s = io.StringIO()
    w = csv.DictWriter(s, list(rows[0]), lineterminator="\n")
    w.writeheader()
    for row in rows:
        w.writerow(
            {
                k: format(v, ".9g")
                if isinstance(v, float) and abs(v) > 1.0e-12
                else 0
                if isinstance(v, float)
                else v
                for k, v in row.items()
            }
        )
    file = HERE / f"reference-{tag}-HOLD.csv"
    if sys.argv[1:] == ["--write"]:
        file.write_text(s.getvalue())
    assert s.getvalue() == file.read_text(), tag


def sim(root, test):
    n, t, rf, ci, rt, rb, co, x, ramp, step = test
    net = f"""REF35 decision
.param pi=3.141592653589793
.include ../ref.lib
Vx x 0 pwl(0 0 200u 0 {ramp + 0.2}m {x} 155m {x} 155.001m 0 220m 0 220.001m 5.1 365m 5.1)
Rin x in {rf}
Ci in 0 {ci}u
Xdet 0 in in nr o REF35125
Co o 0 {co}u
Rt o p {rt}
Rb p 0 {rb}
Cs p 0 1n
Rnr nr 0 1T
.temp {t}
.options method=gear reltol=0.0001 gmin=1e-12
.control
tran {step}u 365m 0 {step}u
set numdgt=12
wrdata data v(x) v(in) v(o) v(p)
quit
.endc
.end
"""

    ts, xs, i, o, p = solve(root, n, net, "data", (0, 1, 3, 5, 7))
    ts *= 1000
    assert ts[-1] >= 364.99

    def val(v, k):
        return v[np.searchsorted(ts, k)]

    def ends(a, b):
        bad = ((p < 1.225) | (p > 1.254) | (i < 1.7)) & (ts >= a) & (ts < b)
        return max(ts[bad], default=-1.0) - a

    r = dict(
        key=n,
        T=t,
        rf=rf,
        ci=ci,
        rt=rt,
        rb=rb,
        co=co,
        x=x,
        ramp=ramp,
        step=step,
        first_V=val(o, 154),
        second_V=val(o, 364),
        p_initial=val(p, 154),
        p_final=val(p, 364),
        p_max=max(p),
        hi=max(o - i),
        lo=min(o),
        inp_min=min(i),
        inp_max=max(i),
        rise1=ends(0.2, 155),
        rise2=ends(220, 365),
        fallend=min(
            ts[(ts > 155) & ((p < 1.225) | (p > 1.254) | (i < 1.7))], default=365.0
        )
        - 155,
        peak=max((xs - i) / rf) * 1000,
        reverse=min((xs - i) / rf) * 1000,
    )

    return r


def jobs():
    yield ("control", 25, 0.001, 0.1, 47, 1e11, 10, 1.75, 5, 10)
    yield ("bench", 25, 0.001, 0.1, 47, 5100, 10, 1.75, 5, 10)
    yield ("direct", 25, 0.001, 10, 47, 5100, 1, 4.38, 5, 10)
    yield ("slow", 25, 4420, 4.7, 19600, 2e6, 1, 4.38, 5, 10)
    yield ("bias", 25, 4020, 4.7, 22, 2320, 1, 4.38, 5, 10)
    yield ("base", 25, 4020, 10, 47, 5100, 1, 4.38, 5, 10)
    for t in (-40, 25, 125):
        for a, (rf, ci, rt, rb, co) in enumerate(
            (
                (3920, 2.85, 50.07, 5407, 1.56),
                (4120, 15.6, 43.93, 4793, 0.285),
                (4120, 2.85, 43.93, 4793, 1.56),
                (4120, 15.6, 50.07, 5407, 1.56),
            )
        ):
            yield (f"t{t}_q{a}", t, rf, ci, rt, rb, co, 4.38, 5, 10)

    yield ("fine125", 125, 4120, 2.85, 43.93, 4793, 1.56, 4.38, 5, 2.5)
    for step in (1.25, 0.625):
        yield (f"fine{step}", 125, 4120, 2.85, 43.93, 4793, 1.56, 4.38, 5, step)
    yield ("trim", 125, 4120, 2.85, 43.93, 5103.7, 1.56, 4.38, 5, 10)


def main():
    if not __debug__ or sys.argv[1:] not in ([], ["--write"]):
        raise SystemExit("enable checks")
    with tempfile.TemporaryDirectory() as work:
        root = Path(work)
        setup(root)
        control(root)
        with ThreadPoolExecutor(min(int(os.getenv("GR86_THREADS", 4)), 6)) as pool:
            rows = list(pool.map(lambda x: sim(root, x), jobs()))
    assert len(rows) == 22
    assert rows[2]["hi"] > 0.69 and rows[3]["hi"] > 0.18
    assert max(r["p_max"] for r in rows[5:]) > 1.33
    same = [r for r in rows if r["key"] == "t125_q2" or r["key"].startswith("fine")]
    assert len(same) == 4
    for r in rows:
        r["peak_step_margin_mV"] = ""
        r["cut_step_margin_us"] = ""
        r["numerical"] = "comparison only"
    for k, limit, name in (
        ("p_max", 1.0, "peak_step_margin_mV"),
        ("fallend", 25.0, "cut_step_margin_us"),
    ):
        slack = limit - 1000 * (max(r[k] for r in same) - min(r[k] for r in same))
        for r in same:
            r[name] = slack
    for r in same:
        r["numerical"] = (
            "PASS"
            if min(r["peak_step_margin_mV"], r["cut_step_margin_us"]) > 0
            else "FAIL"
        )
    assert same[0]["cut_step_margin_us"] > 0 and same[0]["peak_step_margin_mV"] < 0
    print(
        "peak and cut numerical margins (mV, us)",
        same[0]["peak_step_margin_mV"],
        same[0]["cut_step_margin_us"],
        same[0]["numerical"],
    )
    for r in rows[5:]:
        assert r["hi"] < 0.3 and r["fallend"] > 4.2
        assert 0 < r["rise1"] < 140 and 0 < r["rise2"] < 140
        assert (
            1.225
            < min(r["p_initial"], r["p_final"])
            <= max(r["p_initial"], r["p_final"])
            < 1.254
        )
        assert max(r["peak"], -r["reverse"]) < 1.4
    save("cycles", rows)
    print(
        "22 startups/cuts and 16 regulation controls. Loaded model contradicts Q1 transfer. HOLD."
    )


if __name__ == "__main__":
    main()
