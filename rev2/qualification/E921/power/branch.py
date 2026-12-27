"""Split the socket supply before the logic link. Counterfactuals only.

Use identical branch R and L definitions for the switching, stability,
service and sudden-cut replays. Retain the upstream feed and the original
logic sheet. No limiter in the proposed branch. Never modify E920 tables.
"""

import card_current as s
from pathlib import Path
import argparse
import csv
import itertools as it
import inspect
import io
import math
import os
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch

from card_current import p
import parasitic
import retune

q = p.s
assert q is parasitic.s
sys.path.insert(0, str(s.OLD / "interlock"))
import socket_boundary as sob


HERE = Path(__file__).resolve().parent
DECK = ((270, 20), (340, 95), (410, 125))
BYPASS = (0.075, 0.35, 0.75, 1.38, 3.432)
SPLIT = (0.55, 0.45)
PROBE_A = 0.000018


def emit(name, rows, write):
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=list(rows[0]), lineterminator="\n")
    w.writeheader()
    for row in rows:
        assert list(row) == list(rows[0])
        assert all(math.isfinite(v) for v in row.values() if isinstance(v, float))
        w.writerow(
            {
                k: (format(v, ".9g") if isinstance(v, float) else v)
                for k, v in row.items()
            }
        )
    target = HERE / (name + "-HOLD.csv")
    if write:
        target.write_text(buf.getvalue())
    assert target.read_text() == buf.getvalue(), name
    print(name, len(rows), "sets", flush=True)


def geo(m, sd, nh):
    # Source sheet has identical columns 1, 2, 3 before the link,
    # all at the regulator side of R153. Keep that upstream mutual.
    def M(link, mode, factor, copper, weight, grid=0.04):
        R, H, rp, lp = m(link, mode, factor, copper, weight, grid)
        rr = q.pickup.read("3V3_SOURCE", q.SOURCE, grid, "mOhm")
        if mode == "sheet":
            hh = q.pickup.read("3V3_SOURCE", q.SOURCE, grid, "sheet_nH")
        else:
            assert mode == "line"
            lengths = [21.25, 5.46, 10.56, 15.66, 18.2, 20.15, 2.5, 22.5, 20.15]
            hh = [[min(a, b) for b in lengths] for a in lengths]

        def separate(z, source, value):
            assert q.BRANCH[1:4] == (0, 0, 0)
            a = [list(row) for row in z]
            for j in (1, 2, 3):
                assert source[3][j] == source[3][3]
                a[j][3] = a[3][j] = source[3][j] + (value * 0.001 if j == 3 else 0.0)
            return a

        return (
            separate(R, q.addmatrix(rr, copper), sd),
            separate(H, q.addmatrix(hh, factor), nh),
            rp,
            lp,
        )

    return M


def divide(x, remote, ci):
    x[29:32] = map(str, (*[remote * k for k in SPLIT], ci))
    x[37] = str(float(x[37]) + PROBE_A)
    return x


def armed(d):
    exe, ac, step, rc, ci, sd, nh, cu = d
    base = inspect.getsource(q.transfers)
    ns = vars(q).copy()
    ns["CIN"] = ci
    assert base.count("28.4*remote,22.*remote,10.*remote") == 1 and SPLIT == (
        0.55,
        0.45,
    )
    exec(
        base.replace(
            "28.4*remote,22.*remote,10.*remote", "0.55*60.4*remote,0.45*60.4*remote,CIN"
        ),
        ns,
    )

    def cases(deck):
        for info, cmd in parasitic.shifted(
            [(key, cfg | dict(step=0.004)) for key, cfg in deck],
            rc,
            tuple(c + cu for c in p.tracks()),
        ):
            x = cmd.split()
            remote = info["remote_uF"]
            divide(x, remote, ci)
            yield info, " ".join(x)

    with (
        patch.object(q, "matrices", geo(q.matrices, sd, nh)),
        patch.object(q, "transfers", ns["transfers"]),
    ):
        acs = [q.ac(info) for info, _ in cases(ac)]
        steps = q.motion(exe, list(cases(step)))
    row = dict(
        tag=f"{sd}-{nh}",
        RC=rc,
        CIN=ci,
        pF=cu,
        nstep=len(steps),
        nac=len(acs),
        failstep=sum(not r["all_pads"] for r in steps),
        failac=sum(not r["ac"] for r in acs),
    )
    assert len(steps) == len(step) and len(acs) == len(ac)
    row["reject"] = sum(not r["admitted"] for r in steps)
    for k in (
        "phase_reserve_deg",
        "gain_reserve_dB",
        "low_mV",
        "high_mV",
        "lower_guard_mV",
        "upper_guard_mV",
        "sensor_hold_mV",
        "U202_hold_mV",
        "unity_recovery_mV",
        "steady_ripple_mV",
    ):
        lim = min(acs if k in acs[0] else steps, key=lambda r: r[k])
        row[k] = round(lim[k], 5)
        row[k + "_id"] = lim["id"]
    return row


def dynamics(jobs):
    ac = retune.select(True)
    step = retune.select(False)
    assert len(ac) == 4 and len(step) == 33
    with tempfile.TemporaryDirectory() as tmp:
        exe = q.build(tmp, q.pulsed())
        cmds = [
            (exe, ac, step, r, c, b, n, cu)
            for r, c, (b, n), cu in it.product(
                (19100.0, 22100.0), BYPASS, DECK, (0.0, 5.0)
            )
        ]
        # Workers patch module globals in their own independent processes.
        from concurrent.futures import ProcessPoolExecutor

        with ProcessPoolExecutor(jobs) as pool:
            return list(pool.map(armed, cmds))


def worst(kind, tag, rows, keys):
    assert rows
    record = dict(
        trial=kind,
        group=tag,
        samples=len(rows),
        rejected=sum(x["failed"] for x in rows),
    )
    fail = next((x for x in rows if x["failed"]), None)
    record["adverse"] = fail["witness"] if fail else ""
    for key in keys:
        assert all(math.isfinite(x[key]) for x in rows)
        w = min(rows, key=lambda r: r[key])
        record[key] = w[key]
        record[key + "_case"] = w["witness"]
    return record


def solver():
    src = s.cpp()

    def sub(a, b):
        nonlocal src
        assert src.count(a) == 1, a
        src = src.replace(a, b)

    sub("m.ceiling=.001*stod(m.name.substr(1));", "m.ceiling=0.;")
    sub(
        "double quietG=",
        """
        double src[2][2]={{x.v[1],x.v[1]},{x.v[2],x.v[2]}}, mon[2]={x.v[4],x.v[4]};
        double holdB=9.,mx=0.,sourceLo=9.,sourceHi=0.,hostLo=9.,hostHi=0.;
        double quietG=""",
    )
    sub(
        "double a0=t-first-hold, a1=a0+h;",
        """
                // Oppose detector tracking, resistor history and board load.
                for(int k=0;k<2;++k){
                    double tau=k?.54:.05;
                    for(int j=0;j<2;++j)
                        src[j][k]+=h/(tau+.5*h)*(.5*(startv.u[j+1]+endv.u[j+1])-src[j][k]);
                    tau=k?.30:.027;
                    mon[k]+=h/(tau+.5*h)*(.5*(startv.u[4]+endv.u[4])-mon[k]);
                }
                if(t>=first-25.){
                    const double a=1./(1.+(10000.*1.010125+.14)/(180000.*.989875-.14));
                    const double b=1./(1.+(19600.*.989875-.14)/(180000.*1.010125+.14));
                    holdB=min(holdB,min(mon[0],mon[1])*a-b*max({src[0][0],src[0][1],src[1][0],src[1][1]})-.005);
                    for(auto &v:{startv,endv}){
                        hostLo=min({hostLo,v.u[1],v.u[2]});hostHi=max({hostHi,v.u[1],v.u[2]});
                        sourceLo=min({sourceLo,v.u[0],v.u[5],v.u[6],v.u[7],v.pre,v.post});
                        sourceHi=max({sourceHi,v.u[0],v.u[5],v.u[6],v.u[7],v.pre,v.post});
                        for(int j:{1,2,3})mx=max(mx,abs(v.u[j]-v.u[4]));
                    }
                }
                double a0=t-first-hold, a1=a0+h;""",
    )
    sub(
        "<<','<<t0<<",
        "<<','<<t0<<','<<holdB<<','<<mx<<','<<hostLo<<','<<hostHi<<','<<sourceLo<<','<<sourceHi<<','<<limits<<','<<shorts<<",
    )
    sub("if(limits||shorts||!held", "if(!held")
    return src


def strong():
    # Retain raised transconductance spread, +5 pF path additions, and 90 ns edges.
    for k, tag in enumerate(("slow", "fast", "mid")):
        for sg in (-1, 1):
            kw = (
                {
                    "temp": -40,
                    "L": 8.16,
                    "f": 570.0,
                    "v": 4.55,
                    "gm": 0.8,
                    "slope": 0.65,
                    "setting": (21326.0, 1836.0, 73.5, 224.4),
                    "phase": 0.05,
                    "added_A": 0.004,
                },
                {
                    "temp": 125,
                    "L": 8.16,
                    "f": 570.0,
                    "v": 4.55,
                    "gm": 1.2,
                    "slope": 0.65,
                    "setting": (22874.0, 1764.0, 76.5, 215.6),
                    "phase": 0.5,
                    "added_A": 0.004,
                },
                {
                    "temp": 125,
                    "L": 4.352,
                    "f": 1090.0,
                    "v": 5.1,
                    "gm": 1.0,
                    "slope": 0.35,
                    "setting": (22100.0, 1800.0, 75.0, 220.0),
                    "phase": 0.05,
                    "added_A": 0.004,
                },
            )[k]
            for local, remote, cap, ron in (
                (53.0, 38.0, 34.788, 0.0065),
                (53.0, 38.0, 34.788, 0.0965),
                (53.0, 38.0, 34.788, 0.2065),
                (53.0, 38.0, 8.0, 0.2065),
                (137.436, 95.0, 34.788, 0.0965),
                (53.0, 38.0, 12.0, 0.2065),
            ):
                kw.update(
                    age=0.002, transfer=True, sg=sg, cs=local, cb=remote, bank=cap
                )
                rc, cz, cp, cff = kw["setting"]
                ca, cb, cg = (x + 5 for x in p.tracks())
                row, line = q.sample(
                    "z", **(kw | dict(setting=(rc, cz + cb, cp + ca, cff)))
                )
                x = line.split()
                x[180] = str(float(x[180]) / (1 + cg / cff))
                x[24] = str(ron)
                for z in (45, 46):
                    x[z] = str(float(x[z]) * 1.01)
                x[15] = "0.09"
                yield tag + str(sg), x


counts = "holdB mx hostLo hostHi sourceLo sourceHi limits shorts".split()


def tests(cmds, jobs):
    fields = (
        s.p.tr.FIELDS
        + "net_uC stored_uC err_uC slew_mV_us crossing244_us crossing50_us peakQ_uC peakU_uC first_us".split()
        + counts
    )
    with tempfile.TemporaryDirectory() as t:
        td = Path(t)
        exe = q.build(td, solver())

        def process(i):
            path = td / str(i)
            group = cmds[i::jobs]
            path.write_text("".join(cmd + "\n" for cmd, _ in group))
            subprocess.run([exe, path, path.with_suffix(".csv")], check=True)
            rec = list(
                csv.DictReader(path.with_suffix(".csv").open(), fieldnames=fields)
            )
            return [
                dict(m, **{k: float(x) for k, x in r.items() if k != "id"})
                for (_, m), r in zip(group, rec, strict=True)
            ]

        with ThreadPoolExecutor(max_workers=jobs) as pool:
            return [x for g in pool.map(process, range(jobs)) for x in g]


def probes():
    for sd, nh in DECK:
        with patch.object(q, "matrices", geo(q.matrices, sd, nh)):
            for i, x in strong():
                if float(x[28]) > 15:
                    continue
                x[48] = str(0.1855067 - float(x[40]))
                for ci in (0.075, 1.38, 3.432):
                    for esr, esl in ((0.01, 0.002), (0.001, 0.00025)):
                        for mode in ("C", "H", "S", "D"):
                            # Continuous card, held through host release, simultaneous
                            # release and card-only rising load across both loss endpoints.
                            y = divide(x.copy(), 38.0, ci)
                            y[9], y[10] = str(esr), str(esl)
                            y[0] = f"b0#0_{mode}"
                            y[17] = ".005"
                            if mode == "C":
                                y[40] = str(float(y[40]) + float(y[48]))
                                y[48] = "0"
                            elif mode == "D":
                                y[45] = y[46] = "0"
                            name = f"{sd}/{nh}/{ci}/{i}/{mode}/{esr}/{y[24]}/{y[32]}"
                            yield " ".join(y), dict(witness=name, mode=mode, cin=ci)


def service(jobs):
    cmds = list(probes())
    rows = tests(cmds, jobs)
    assert len(rows) == len(cmds) == 2160
    rows.sort(key=lambda r: r["witness"])
    assert len(set(r["witness"] for r in rows)) == len(rows)
    keys = "feed_mA delivery_mV inferred_mV guard_mV card_mV host_mV cin_mV pickup_mV low_mV high_mV charge_nC".split()
    for r in rows:
        assert abs(r["first_us"] + 0.09) < 1.0e-5
        peak = max(r["peak_feed_mA"], -r["trough_mA"])
        r.update(
            feed_mA=244 - peak,
            delivery_mV=50 - r["peak_drop_mV"],
            inferred_mV=50 - 0.2065 * peak,
            guard_mV=298 - 1000 * r["mx"],
            card_mV=1000 * r["card_min_V"] - 2700,
            host_mV=1000 * r["hostLo"] - 3121.05,
            cin_mV=1000 * r["host_min_V"] - 3121.05,
            pickup_mV=1000 * r["holdB"],
            low_mV=1000 * r["sourceLo"] - 3255,
            high_mV=3455 - 1000 * r["sourceHi"],
            charge_nC=1 - r["err_uC"] * 1e3,
        )
        r["failed"] = int(min(r[k] for k in keys) <= 0 or r["limits"] or r["shorts"])
    return [
        worst(
            "release",
            f"{ci}/{mode}",
            [r for r in rows if r["cin"] == ci and r["mode"] == mode],
            keys,
        )
        for ci, mode in it.product((0.075, 1.38, 3.432), ("C", "H", "S", "D"))
    ]


def cutsrc():
    src = sob.source(False)

    def sub(a, b):
        nonlocal src
        assert src.count(a) == 1, a
        src = src.replace(a, b)

    def block(a, b, r):
        sub(src[src.index(a) : src.index(b, src.index(a) + 1)], r)

    block("        // Reverse the divider", "        const double load0=", "")
    block(
        "            for(int p:{0,1})for(auto &m:parts){",
        "                double edge=",
        """
            for(int p:{0,1})for(double tau:{.027,.3}){
                const double beta=1./(1.+(19600.*1.010125+.14)/(180000.*.989875-.14));
                const double gain=1./(1.+(10000.*.989875-.14)/(180000.*1.010125+.14));
""",
    )
    sub("double t,v3,card,fast,slow;", "double t,v3,card,fast,slow,less;")
    sub(
        "fa=lp(fa,startv.u[3],endv.u[3],h/3.60);",
        """auto sense=[](const Sample &a){return min(a.u[1],a.u[2]);};
                fa=lp(fa,sense(startv),sense(endv),h/.05);""",
    )
    sub(
        "sl=lp(sl,startv.u[3],endv.u[3],h/4.25);",
        "sl=lp(sl,sense(startv),sense(endv),h/.54);",
    )
    sub(
        "endv.u[3],endv.u[4],fa,sl",
        "max({endv.u[3],endv.u[2],endv.u[1]}),endv.u[4],fa,sl,min({endv.u[3],endv.u[2],endv.u[1]})",
    )
    sub("gmax=max(gmax,gap);", "gmax=max({gmax,gap,j-r.less});")
    sub(
        '                if(markers!=1||edge<end4||od<.005)throw runtime_error("edge not resolved");',
        '                if(edge>=900.)throw runtime_error("no crossing");',
    )
    block(
        "                out<<name",
        "            }\n        }\n    }",
        r"""                out<<name<<','<<offset<<','<<taper<<','<<dt<<','<<c[4]<<','<<current<<','
                   <<before<<','<<(p?.54:.05)<<','<<tau<<','<<markers<<','<<initial_gap<<','<<edge<<','
                   <<od*1e3<<','<<1000*(t300-edge)<<','<<1000*(t298-edge)
                   <<','<<1000*(.30-gmax)<<','<<1000*(jmin-2.7)<<'\n';
""",
    )
    sub(
        "gmax=max(gmax,cross(old.v3-lastJ,old.t,gap,r.t,edge+.8));",
        "gmax=max({gmax,cross(old.v3-lastJ,old.t,gap,r.t,edge+.8),cross(lastJ-old.less,old.t,j-r.less,r.t,edge+.8)});",
    )
    return src


def late(dt=0.005):
    # Two physical offsets at 8 uF, explicitly pressure the opposite
    # 8.16 uF fixture endpoint. Never take installed storage credit here.
    for sd, nh in DECK:
        for ci in BYPASS:
            for info, params in seed():
                if info not in ("V11960", "V11965"):
                    continue
                for gm in (0.8, 1.2):
                    kw = params | dict(gm=gm, step=dt, slope=0.65)
                    rc = 22100.0 * (0.965 if gm < 1 else 1.035)
                    with patch.object(q, "matrices", geo(q.matrices, sd, nh)):
                        _, cmd = next(
                            parasitic.shifted(
                                [(info, kw)], rc, tuple(x + 5 for x in p.tracks())
                            )
                        )
                    x = divide(cmd.split(), 38.0, ci)
                    assert float(x[32]) == 8.0
                    for ron, cf in it.product((0.0065, 0.2065), (8.0, 8.16)):
                        x[0] = f"{info}-{sd}-{ci}-{gm}-{ron}-{cf}"
                        x[24] = str(ron)
                        x[32] = str(cf)
                        yield " ".join(x)


def seed():
    for i, (v, temp, L, cf, es, el, dc, card, shift, coords) in enumerate(
        it.product(
            (4.55, 5.1),
            (-40, 125),
            (4.352, 8.16),
            (570.0, 1090.0),
            (0.001, 0.01),
            (0.00025, 0.002),
            (-1, 1),
            (8.0, 12.0, 34.632, 34.788),
            (0.05, 0.5),
            (
                (53.0, 38.0),
                (53.0, 94.848),
                (53.0, q.CBMAX),
                (q.CSMAX, q.CBMAX),
                (q.CSMAX, 38.0),
            ),
        )
    ):
        name = f"V1{i:04d}"
        if name in sob.PROFILES:
            yield (
                name,
                dict(
                    temp=temp,
                    sg=dc,
                    f=cf,
                    v=v,
                    L=L,
                    bank=card,
                    age=0.002,
                    cs=coords[0],
                    cb=coords[1],
                    esr=es,
                    esl=el,
                    phase=shift,
                    shape="sheet",
                    k=2.0,
                    copper=0.542 if temp < 0 else 1.1,
                    transfer=True,
                ),
            )


def cuts(jobs):
    fields = "id offset taper dt cap A conducting tc ta markers gap edge od at300 at298 spare reserve".split()
    cmds = list(late())
    assert len(cmds) == 240
    with tempfile.TemporaryDirectory() as tmp:
        t = Path(tmp)
        exe = q.build(t, cutsrc())

        def sim(i):
            inp = t / f"i{i}"
            out = t / f"o{i}"
            inp.write_text("\n".join(cmds[i::jobs]) + "\n")
            subprocess.run([exe, inp, out], check=True)
            z = []
            with out.open() as f:
                for r in csv.DictReader(f, fieldnames=fields):
                    z.append({k: float(v) if k != "id" else v for k, v in r.items()})
            return z

        with ThreadPoolExecutor(jobs) as pool:
            data = [r for g in pool.map(sim, range(jobs)) for r in g]
    assert len(data) == len(cmds) * 27 * 3 * 4 * 2 * 2, len(data)

    assert {r["id"] for r in data} == {r.split()[0] for r in cmds}
    for r in data:
        r["cin"] = float(r["id"].split("-")[2])
        r["before_mA"] = 244 - 1000 * r["conducting"]
        r["before_mV"] = 50 - 1000 * r["gap"]
        r["od_mV"] = r["od"] - 5
        r["edge_spare_ns"] = r["at298"] - 820
        r["guard_mV"] = r["spare"] - 2
        r["failed"] = int(
            min(
                r[k]
                for k in (
                    "before_mA",
                    "before_mV",
                    "od_mV",
                    "edge_spare_ns",
                    "guard_mV",
                    "reserve",
                )
            )
            < 0
            or r["markers"] != 1
            or r["edge"] < r["taper"]
        )
        r["witness"] = ",".join(
            map(str, [r[k] for k in ("id", "offset", "taper", "A", "tc", "ta")])
        )
    # Ensure tie resolution and witness selection do not depend on the number of workers.
    data.sort(key=lambda r: r["witness"])
    assert len(set(r["witness"] for r in data)) == len(data)
    return [
        worst(
            "cut",
            f"{ci}/{cf}/{current}",
            [
                r
                for r in data
                if r["cin"] == ci and r["cap"] == cf and r["A"] == current
            ],
            "before_mA before_mV od_mV at300 edge_spare_ns spare guard_mV reserve".split(),
        )
        for ci, cf, current in it.product(
            BYPASS, (8.0, 8.16), (0.088, 0.18367, 0.244, 0.248)
        )
    ]


FUNCTIONS = {"ac": dynamics, "release": service, "cut": cuts}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    parser.add_argument(
        "--jobs", type=int, default=int(os.environ.get("GR86_THREADS", "4"))
    )
    parser.add_argument("--only", choices=list(FUNCTIONS))
    args = parser.parse_args()
    if not __debug__ or args.jobs < 1:
        raise SystemExit("positive workers and assertions required")
    for key, func in FUNCTIONS.items():
        if args.only and key != args.only:
            continue
        emit("branch-" + key, func(args.jobs), args.write)


if __name__ == "__main__":
    main()
