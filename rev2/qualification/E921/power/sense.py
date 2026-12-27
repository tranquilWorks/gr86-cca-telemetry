"""Independent gain window for the split bus with U804A/B still sharing SD_REF."""

from pathlib import Path
from unittest.mock import patch
from itertools import product
import csv
import subprocess
import tempfile
import sys
import numpy as np
import branch as b

# Retain R814 at 0.05%, 5 ppm/K across 125 K, 4500 ppm of history.
# R820 and R815 are 10 k, 0.01%, 2 ppm/K, 2000 ppm history.
LO = 10000 * (1 - 0.00235) - 0.05
HI = 20000 - LO
DK = 0.0005 + 0.000625 + 0.0045
BMIN = LO / (LO + HI + 33200 * (1 + DK) + 0.30)
BMAX = HI / (LO + HI + 33200 * (1 - DK) - 0.30)
POINTS = (0.01, 0.005, 0.0025)


def replace(src, a, z):
    assert src.count(a) == 1, a
    return src.replace(a, z)


def service():
    # A single physical host endpoint, not an arbitrarily switching envelope.
    # G * card > BMAX * filtered_host + error at every sample.
    s = b.s.cpp()
    s = replace(s, "m.ceiling=.001*stod(m.name.substr(1));", "m.ceiling=0.;")
    s = replace(
        s,
        "double quietG=",
        """double v1=x.v[1],v2=x.v[2],card=x.v[4],floor1=0.,floor2=0.;
        double quietG=""",
    )
    s = replace(
        s,
        "double a0=t-first-hold, a1=a0+h;",
        r"""
                auto lowpass=[&](double memory,int i,double tau){
                    double u=h/tau,g=-expm1(-u);
                    return memory+(startv.u[i]-memory)*g+(endv.u[i]-startv.u[i])*(1.-g/u);
                };
                v1=lowpass(v1,1,3.60); v2=lowpass(v2,2,3.60); card=lowpass(card,4,.022);
                if(t>=first-25.){
                    floor1=max(floor1,(BHI*v1+.005)/card);
                    floor2=max(floor2,(BHI*v2+.005)/card);
                }
                double a0=t-first-hold, a1=a0+h;""".replace("BHI", str(BMAX)),
    )
    s = replace(s, "<<','<<t0<<", "<<','<<t0<<','<<floor1<<','<<floor2<<")
    commands = []
    for cmd, d in b.probes():
        if d["witness"] not in (
            "410/125/1.38/slow-1/H/0.001/0.2065/34.788",
            "410/125/3.432/slow-1/H/0.001/0.2065/34.788",
        ):
            continue
        for dt in POINTS:
            a = cmd.split()
            a[17] = str(dt)
            assert float(a[37]) == 0.01 and float(a[24]) == 0.2065
            commands.append((" ".join(a), dict(step=dt, part=d["cin"])))
    assert len(commands) == 6
    with patch.object(b, "solver", lambda: s), patch.object(b, "counts", ["g1", "g2"]):
        return b.tests(commands, 2)


def ceiling():
    # A valid cut has to start before 298 mV minus both time debits.
    # Maximize the gain that could have crossed by that deadline. Do not
    # assume monotone slew and give full credit for any earlier crossing.
    s = b.sob.source(False)
    s = (
        s[: s.index("        // Reverse the divider")]
        + s[s.index("        const double load0=") :]
    )
    s = replace(
        s,
        "fa=lp(fa,startv.u[3],endv.u[3],h/3.60);",
        "fa=lp(fa,startv.u[1],endv.u[1],h/4.25);",
    )
    s = replace(
        s,
        "sl=lp(sl,startv.u[3],endv.u[3],h/4.25);",
        "sl=lp(sl,startv.u[2],endv.u[2],h/4.25);",
    )
    s = replace(
        s,
        "endv.u[3],endv.u[4],fa,sl",
        "max({endv.u[1],endv.u[2],endv.u[3]}),endv.u[4],fa,sl",
    )
    s = replace(
        s,
        "for(double current:{.088,.18367,.244,.248})",
        "for(double current:{.244,.248})",
    )
    start = s.index("            for(int p:{0,1})for(auto &m:parts){")
    end = s.index("    void run(ostream &out){", start)
    s = (
        s[:start]
        + r"""
            for (int port:{1,2}) {
                const double deadline=t298-.820;
                double best=0.;bool covered=false;
                double sense=samples.front().card,ref=0.;
                Reading old=samples.front();lastJ=old.card;
                for(auto &r:samples){
                    double j=socket(r);
                    double next=port==1?r.fast:r.slow;
                    if(r.t>old.t){
                        double from=lastJ;
                        if(old.t<=end4+1.e-8 && r.t>end4+1.e-8)from-=(current-load0)*this->r[4];
                        double h=min(deadline,r.t)-old.t;
                        if(h<=0.)throw runtime_error("deadline alignment");
                        double f=h/(r.t-old.t);
                        sense=lp(sense,from,from+f*(j-from),h/.220);
                        next=ref+f*(next-ref);
                    }
                    best=max(best,(BLO*next-.005)/sense);
                    if(r.t>=deadline){covered=true;break;}
                    ref=next;old=r;lastJ=j;
                }
                if(!covered)throw runtime_error("incomplete window");
                out<<name<<','<<offset<<','<<taper<<','<<current<<','<<port<<','<<deadline<<','<<best<<'\n';
            }
        }
    }
""".replace("BLO", str(BMIN))
        + s[end:]
    )
    cmds = []
    for line in b.late():
        x = line.split()
        if x[0] not in (
            "V11960-270-1.38-0.8-0.2065-8.0",
            "V11960-270-3.432-0.8-0.2065-8.0",
        ):
            continue
        for dt in POINTS:
            a = x.copy()
            a[17] = str(dt)
            a[0] = f"{x[31]}/{dt}"
            assert float(a[37]) == 0.01 and float(a[32]) == 8.0
            cmds.append(" ".join(a))
    assert len(cmds) == 6
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp)
        exe = b.q.build(path, s)
        (path / "input").write_text("\n".join(cmds) + "\n")
        subprocess.run([exe, path / "input", path / "out"], check=True)
        with (path / "out").open() as file:
            rows = [
                dict(
                    zip(
                        "cin step off taper A port deadline upper".split(),
                        map(float, [*k.split("/"), *r]),
                        strict=True,
                    )
                )
                for k, *r in csv.reader(file)
            ]
        assert len(rows) == 6 * 27 * 3 * 2 * 2
        return rows


def bound():
    with patch.object(b, "PROBE_A", 0.0):
        start = service()
        lost = ceiling()
    for r in start:
        for port, A in product((1, 2), (0.244, 0.248)):
            low = r["g" + str(port)]
            cut = min(
                (
                    x
                    for x in lost
                    if x["cin"] == r["part"]
                    and x["step"] == r["step"]
                    and x["port"] == port
                    and x["A"] == A
                ),
                key=lambda x: x["upper"],
            )
            yield dict(cut, lower=low, window=cut["upper"] - low, status="HOLD")


def tap():
    # Replace R820 by two precision 4990 ohm devices, one above R814
    # and one below it. Also try series 22 ohm restoration at the source.
    # The integral of the residual response is (G^-1 C v - G^-1 b)/v.
    for extra in (False, True):
        cases = []
        parts = [
            (4990, 0.00235, 0.05),
            (33200, 0.00625, 0.30),
            (4990, 0.00235, 0.05),
            (10000, 0.00235, 0.05),
        ]
        if extra:
            parts.insert(0, (22, 0.05, 0.30))
        size = len(parts)
        inc = np.eye(size, size - 1) - np.eye(size, size - 1, k=-1)
        for signs in product((-1, 1), repeat=size):
            r = np.array(
                [
                    base + sign * (base * tolerance + lead)
                    for (base, tolerance, lead), sign in zip(parts, signs)
                ]
            )
            G = inc.T @ np.diag(1.0 / r) @ inc
            Z = np.linalg.inv(G)
            gain = Z[:, 0] / r[0]
            assert abs(gain[-1] - r[-1] / sum(r)) < 1e-12
            # Linear sensitivity of delay to every individual capacitance.
            coeff = Z[-1] * gain / gain[-1] * 1e-6
            terms = np.r_[1.0, gain]
            cross = (inc @ Z[-1])[:-1] * np.diff(terms) / gain[-1] * 1e-6
            lo = np.array(([0.3] if extra else []) + [5.0, 0.3, 5.0])
            hi = np.array(([1.5] if extra else []) + [25.0, 1.5, 25.0])
            floor = coeff @ lo + np.minimum(cross, 0.0).sum() * 0.12
            ceil = coeff @ hi + np.maximum(cross, 0.0).sum() * 0.12
            cases.append(
                [
                    floor + coeff[-1] * 470 * 0.95,
                    ceil + coeff[-1] * 470 * 1.05,
                    (3.60 - floor) / (0.95 * coeff[-1]),
                    (4.25 - ceil) / (1.05 * coeff[-1]),
                ]
            )
        lo, hi = np.min(cases, axis=0), np.max(cases, axis=0)
        yield dict(
            restore_ohm=22 if extra else 0,
            min_us=lo[0],
            max_us=hi[1],
            nominal_min_pF=hi[2],
            nominal_max_pF=lo[3],
            status="HOLD",
        )


def current():
    # The veto allowance already opposes PLTU, KOA, the two 10k series
    # parts and RUN_DIV excursions. Keep the functional 20 uA reserve in
    # addition to the absolute 3 mA ceiling.
    import break_drive as driver

    with (b.s.OLD / "interlock/monitor-combined-HOLD.csv").open() as f:
        aged = [
            r
            for r in csv.DictReader(f)
            if r["koa_ppm_K"] == "5" and float(r["R831_drift"]) <= 0.05
        ]
    assert aged
    load = 3.49e6 / ((19600.0 + 180000.0) * 0.989875 - 0.28)
    cold = 3.49e6 / (19600.0 * 0.989875 - 0.14)
    active = min(float(x["run_uA"]) for x in aged)
    veto = min(float(x["veto_uA"]) for x in aged)
    assert 20 < veto < 20.01 and active > 20.0
    seq = [
        r
        for r in driver.stimuli()
        if r["driver_mA"] == 2.7
        and r["PG_edge"] == 0.88
        and r["leak_uA"] == 19.6
        and r["upper_fraction"] == 0.025
    ]
    assert len(seq) == 6
    for ra, rb in product((7680, 8060, 8200, 8250), (4530, 4640, 4750)):
        runs = driver.solve([r | dict(R810=ra, R811_ohm=rb * 1.025) for r in seq])
        held, race = driver.margins(runs)
        # Credit the most favorable savings of the two installed histories,
        # even for the cold trial. Still insufficient for concurrent pulses.
        ca = 3.49e6 * (1 / 7680.0 - 1 / ra) / 0.975
        cb = 3.49e6 * (1 / 4530.0 - 1 / rb) / 0.975
        for name, cost in (
            ("unchanged", 0.0),
            ("divider", load),
            ("divider-cold", cold),
        ):
            run = active + ca - cost
            stop = veto + ca + cb - cost
            yield dict(
                R810=ra,
                R811=rb,
                event=name,
                extra_uA=cost,
                active_uA=run,
                veto_uA=stop,
                guard_uA=min(run, stop) - 20,
                held_ns=held,
                race_ns=race,
                status="HOLD",
            )


if __name__ == "__main__":
    if not __debug__ or sys.argv[1:] not in ([], ["--write"]):
        raise SystemExit("assertions required")
    rows = list(bound())
    print(
        len(rows),
        "windows, largest and smallest",
        max(x["window"] for x in rows),
        min(x["window"] for x in rows),
    )
    b.emit("branch-window", rows, bool(sys.argv[1:]))
    b.emit("branch-tap", list(tap()), bool(sys.argv[1:]))

    b.emit("branch-current", list(current()), bool(sys.argv[1:]))
