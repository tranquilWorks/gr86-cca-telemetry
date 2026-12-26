"""Check sealed HF records. --deep regenerates into disposable scratch."""
import argparse
from collections import Counter
import csv
from hashlib import sha256
from itertools import product
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
E = HERE.parent
BUCK = E / "buck"
INPUTS = ("cad/GR86_Rev1.kicad_pcb", "checks/native.xml", "parts.json",
          "thermal/geometry-HOLD.csv", "buck/sensor-line-matrix-HOLD.csv",
          "buck/bindings-HOLD.csv", "buck/sensor-rectifier-HOLD.csv")
MODULES = ("comparison extracted inlet input_network input_oil installed loop physical "
           "probe recorder run_filter sensor_aperture sensor_edge sensor_line "
           "sensor_rectifier terminal_ac y_route").split()
MESH = [f"buck/pwm{w}-{t}-HOLD.csv" for w, t in
        product(("", "80"), ("native", "returns", "terminals"))]
OUTPUTS = [f"{name}-HOLD.csv" for name in ("gain", "wave", "path", "cross")]
FILES = {*("../" + x for x in INPUTS), *("../buck/" + x + ".py" for x in MODULES),
         *("../" + x for x in MESH), "transfer.py", "solve.py", "verify.py", *OUTPUTS}
FREQUENCIES = (2.1, 2.4, 2.5, 2.7)
TAGS = ("cycle_ok", "sliding_ok", "screen_4p68", "contribution_gt_sliding")


def require(ok, why):
    if not ok:
        raise ValueError(why)


def digest(file):
    return sha256(file.read_bytes()).hexdigest()


def rows(path):
    with path.open(newline="") as f:
        for row in csv.DictReader(f):
            require(None not in row and all(row.values()), str(path))
            yield row


def seal():
    actual = {}
    for line in (HERE / "inputs-outputs.sha256").read_text().splitlines():
        sha, name = line.split("  ")
        require(name in FILES and name not in actual and digest(HERE / name) == sha, name)
        actual[name] = sha
    require(set(actual) == FILES, "manifest coverage")


def native():
    geom, = rows(E / "thermal/geometry-HOLD.csv")
    require(geom["pcb_sha256"] == digest(E / INPUTS[0]) and geom["solver"] == "K9.0.9",
            "board or extraction mismatch")
    for w in (80, 90):
        mesh, = rows(BUCK / ("pwm80-native-HOLD.csv" if w == 80 else "pwm-native-HOLD.csv"))
        require(mesh["geometry"] == geom["filled_K9_copper_sha256"] and
                float(mesh["width"]) * 100 == w, "matrix provenance")
    parts = json.loads((E / "parts.json").read_bytes())
    binding = {r["ref"]:r["MPN"] for r in rows(BUCK / "bindings-HOLD.csv")}
    expected = dict(U1401="TPS63070RNMR", R128="WSL1206R0390FEA", R1401="RNCF0603TKW4K99",
                    R1404="RT0603WRB0714R3L", C1408="C0805C106J8RACAUTO",
                    C1402="CL32B106KBJNNNE", C1409="C1210C224J3GACAUTO",
                    L121="7443551221", L1401="XFL4020-152MEC")
    for k, v in expected.items():
        require(parts[k]["MPN"] == v and parts[k]["Assembly"] == "FACTORY_SMT"
                and not parts[k]["dnp"], "population " + k)
        if not k.startswith("L"):
            require(binding[k] == v, "binding " + k)


def gains():
    grid = product((90, 80), ("hot", "cold"), range(1728, 2752), (.1, 1., 3.), range(4))
    by_case = [[] for _ in range(4)]
    for row, key in zip(rows(HERE / OUTPUTS[0]), grid, strict=True):
        actual = (int(row["width"]), row["copper"], int(row["index"]),
                  float(row["common_nH"]), int(row["case"]))
        require(actual == key and 0 < float(row["at_2p5"]) <= float(row["carrier_ratio"])
                <= float(row["sampled_peak"]) < 1 and
                float(row["at_MHz"]) in (2.1, 2.25, 2.4, 2.5, 2.55, 2.7) and
                0 < float(row["drive_ohm"]) < 1, "carrier gain or grid")
        by_case[key[-1]].append((float(row["at_2p5"]), key[:4], float(row["carrier_ratio"])))
    out = {}
    for i, group in enumerate(by_case):
        ordered = sorted(group, key=lambda r:r[0])
        out[i, "peak"] = ordered[-1][1]
        if i in (0, 2):
            out[i, "median"] = ordered[len(group)//2][1]
    best = max(by_case[0], key=lambda r:r[2])[1]
    require(best == (90, "cold", 1825, .1), "directed case selection")
    return out


def check(row):
    def num(key):
        return float(row[key])
    mean, sliding = num("cycle_A"), num("sliding_A")
    peak, low = num("contribution_A"), num("low_V")
    require(0 < mean <= sliding < 1 and mean < peak < 1 and
            abs(peak - mean - num("ripple_A")) < 3e-8 and
            abs(peak - sliding - num("excess_A")) < 3e-8 and
            0 < low < 4.84 and 5.10 < num("high_V") < 9 and
            0 < num("effective_nH") < 10 and 0 <= num("direct_ratio") < 1,
            "invalid reconstruction")
    require(0 <= num("grid_A") < .000001 and 0 <= num("grid_V") < .000010
            and abs(num("ripple_A")-num("peak96_A")) < .0001
            and abs(num("sag_V")-num("sag96_V")) < .003,
            "grid or truncation sensitivity")
    expected = (mean <= .480, sliding <= .480, low >= 4.68, peak > sliding)
    require(all(row[k] == str(v) for k, v in zip(TAGS, expected, strict=True)), "wrong classification")


def waves(selected):
    # Independent consistency with the body-diode test, including every
    # scheduled width, loss allocation and warm pre-bias.
    anchors = {}
    for r in rows(BUCK / "sensor-rectifier-HOLD.csv"):
        if (r["C_uF"], r["ff_nF"], r["pre_V"], r["early_port"], r["extra_nJ"]) == (
                "172.802", "206.8", "0", "False", "0"):
            anchors[float(r["linear_us"]),float(r["Vf"])] = r
    profiles = ((400, .6), (400, .7), (400, .8), (400, 1.), (400, 0.), (600, 1.))
    keys = set(product(selected, profiles, (5., 10., 20.), (0., 20.), (0., *FREQUENCIES)))
    table = list(rows(HERE / OUTPUTS[1]))
    for row in table:
        check(row)
        def n(k):
            return float(row[k])
        s = int(row["case"]), row["path"]
        require(selected[s] == (n("width"), row["copper"], n("index"), n("common_nH")),
                "wrong representative")
        profile = n("ramp_us"), n("diode_V")
        f = n("MHz") if n("MHz") in FREQUENCIES else 0.
        k = (s, profile, n("edge_ns"), n("packet_nJ"), f)
        require(k in keys and (f or abs(n("MHz")-2-n("duty")) < 1e-8), "duplicate frequency")
        keys.remove(k)
        require(abs(n("cycle_A") - .005 - n("duty")*n("output_A")
                    - .001*n("MHz")*n("packet_nJ")/4.65) < 1e-8, "pulse charge")
        if profile[1]:
            anchor = anchors[profile]
            require(n("residual_V") == 0 and n("output_V") == 1.20 and
                    all(n(a) == float(anchor[b]) for a, b in
                        (("duty","D"),("time_us","time_us"),("output_A","io_A"))), "rectifier linkage")
        else:
            require(n("residual_V") == .35 and n("time_us") == 400 and 1.20 < n("output_V") < 3.90,
                    "warm case")
    require(not keys and len(table) == 1080 and
            [sum(r[k]=="True" for r in table) for k in TAGS] == [900, 540, 669, 72],
            "wave coverage or controls")
    return table


def paths():
    grid = product((.1, 1., 3.), ("base", "shared_only", "L121", "open_Y_load"),
            ("cold", "fine"), ((.001, .2), (.003, .1), (.012, .8), (.030, 2.)),
            ("direct", "structural", "split", "penalty"),
            ((3.5, 3.5), (4.7, 3.5), (7., 3.5), (10., 10.)), FREQUENCIES)
    counts = Counter()
    for r, key in zip(rows(HERE / OUTPUTS[2]), grid, strict=True):
        check(r)
        def x(k):
            return float(r[k])
        require((x("common_nH"), r["model"], r["local"], (x("ESR"), x("ESL_nH")),
                 r["path"], (x("near_uF"), x("far_uF")), x("MHz")) == key and
                (x("width"), r["copper"], x("index")) == (90, "cold", 1825) and
                0 < x("max_ratio") < 1 and 2.1 <= x("at_MHz") <= 2.7, "path grid")
        counts.update(k for k in TAGS if r[k]=="True")
        if key[0:2] == (.1, "base") and key[-2:] == ((4.7, 3.5), 2.1):
            if key[2:5] == ("cold", (.001, .2), "direct"):
                require(x("low_V") > 4.68 and x("excess_A") > .110 and x("sliding_A") < .48,
                        "missing high R128 contribution witness")
            if key[2:5] == ("fine", (.012, .8), "split"):
                require(x("low_V") < 4.68 and x("excess_A") < -.019,
                        "missing opposite-direction witness")
    require([counts[k] for k in TAGS] == [6144, 1536, 1884, 888], "path controls")


def cross():
    for r, k in zip(rows(HERE / OUTPUTS[3]), product(range(4), (5.,10.,20.), (0.,.35), (0.,20.)),
                    strict=True):
        require(tuple(float(r[key]) for key in ("case","edge_ns","residual_V","packet_nJ")) == k,
                "isolated grid")
        for key, eps in (("peak_A", 3e-6), ("low_V", .0025), ("high_V", .0025)):
            require(abs(float(r["field_"+key])-float(r["exact_segment_"+key])) < eps,
                    "time-domain crosscheck")


def faults(data):
    for k, bad in (("cycle_ok","flip"),("sliding_ok","flip"),("contribution_gt_sliding","flip"),
                   ("screen_4p68","flip"),("contribution_A","0.001"),("grid_A","0.1"),
                   ("sag96_V","9"),("excess_A","nan"),("effective_nH","-1")):
        original = data[0]
        v = str(original[k] != "True") if bad == "flip" else bad
        try:
            check(dict(original, **{k:v}))
        except ValueError:
            continue
        raise ValueError("mutation escaped " + k)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--deep", action="store_true")
    args = parser.parse_args()
    seal()
    native()
    faults(waves(gains()))
    paths()
    cross()
    if args.deep:
        env = dict(os.environ, LC_ALL="C", TZ="UTC", PYTHONHASHSEED="0", PYTHONDONTWRITEBYTECODE="1",
                   OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1", OMP_NUM_THREADS="1")
        with TemporaryDirectory(prefix="gr86-hf-") as d:
            subprocess.run([env["CAM"], "-B", str(HERE / "solve.py"), d],
                           cwd=d, check=True, env=env)
            for filename in OUTPUTS:
                require(digest(Path(d)/filename) == digest(HERE/filename), "replay differs " + filename)
        seal()
    print("HF records verified. 49,152 gain, 1,080 wave, 6,144 path and 48 isolated trials. "
          "9 detected mutations. Both lots on HOLD.")


if __name__ == "__main__":
    main()
