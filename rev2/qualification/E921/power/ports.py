"""Second check with D-layout capacitor sites, separate ground and terminal sensing.

The new branch is lumped. Card path and ground geometry still come from
layout D. No new copper or capacitor population is accepted by this replay.
"""

import argparse
import io
import math
from pathlib import Path
import sys, os, numpy as np

HERE = Path(__file__).resolve().parent
root = HERE.parents[1] / "E920"
import csv

sys.path.insert(0, str(root / "experiments/d-window"))
import verify as a
import card_history as ch

from unittest.mock import patch
from functools import lru_cache
from itertools import product

r = ch.p.r


def topology(ohms, nh, ron):
    orig = r.combine

    @lru_cache(maxsize=256)
    def private(grid, mode, k, mult, link, card, places):
        base, induct = orig(grid, mode, k, mult, link, ron if card else card, places)
        hi = [x[0] for x in r.TERMS.values()]
        ld = r.matrix("load")[0]
        cardnames = set(r.CARDS)
        leg = np.array(
            [name in ("host", "C801") or name in cardnames for name in r.TERMS]
        )
        pad = np.array([p in ld or name in cardnames for p, name in zip(hi, r.TERMS)])
        assert leg.sum() == 6 and np.all(~leg | pad)
        # Remove only the load sheet, link, and bridge impedances in branch entries,
        # including their shared terms. Keep the complete source, card and returns.
        bus = tuple(
            t if t in ld else "U801.1" if name in cardnames else "R177.2"
            for t, name in zip(hi, r.TERMS)
        )
        rb, lb = r.select("load", bus)
        drop = (leg[:, None] | leg[None, :]) & np.outer(pad, pad)
        scale = 2.0 if mode == "line" else k
        z = base - drop * (rb * mult * 0.001 + link) + np.outer(leg, leg) * ohms
        h = (
            induct
            - drop * ((lb + r.bare("bridge", "R177.1", kind=2)) * scale * 0.001)
            + np.outer(leg, leg) * nh * 0.001
        )
        for x in (z, h):
            assert (
                np.max(abs(x - x.T)) < 1.0e-11
                and np.linalg.eigvalsh(x[:18, :18]).min() > -1.0e-11
            )
        return z, h

    return private


def trials(ohms, nh, groups, ron):
    data = a.v.c.load(root / "experiments")
    with patch.object(r, "combine", topology(ohms, nh, ron)):
        f = ch.opening_commands(data)
        old = list(f(data, False)) + list(f(data, True))
        base = old + list(ch.charge_variants(old))
    assert len(base) == 60
    for cmd in base:
        u = cmd.split()
        if u[0] not in groups:
            continue
        for add, bank in product((0.075, 0.35, 1.38, 3.432), (None, 34.788)):
            z = u.copy()
            z[17] = ".004"
            z[47] = str(float(z[47]) + 0.000018)
            # Move C801 to the host as an unswitched support at C216, and add
            # the small dedicated branch bypass. R,ESL are the original controls.
            z[43] = str(float(z[43]) + float(z[31]))
            z[31] = str(add)
            if bank:
                z[32] = str(bank - float(z[44]))
            # Nominal controller scaling when C178, C177 and C170 are unchanged.
            sc = 22100.0 / 19100.0
            for n in (12, 13, 14):
                z[n] = str(float(z[n]) * sc ** (1 if n == 12 else -1))
            z[24] = str(ron)
            yield (
                dict(rs=ohms, L=nh, cin=add, ron=ron, bank="max" if bank else "as-D"),
                " ".join(z),
            )


def challenge(jobs):
    data = a.v.c.load(root / "experiments")
    control = a.start(data)
    orig = (
        dict(
            rs=0.0,
            L=0.0,
            cin=float(control[31]),
            ron=float(control[24]),
            bank="control",
        ),
        " ".join(control),
    )
    targets = ("V11960_loss", "V11965_rapid", "V11960_minimum")
    cmds = [orig] + [
        x
        for t in ((0.27, 20), (0.34, 95), (0.41, 125))
        for ron in (0.0065, 0.2065)
        for x in trials(*t, targets, ron)
    ]
    assert len(cmds) == 145
    rows = list(a.data_rows(cmds, jobs))
    assert len(rows) == len(cmds) and len({r["input_sha"] for r in rows}) == len(rows)
    assert abs(rows[0]["max_mA"] - 255.436) < 0.001 and rows[0]["max_mV"] > 53.0
    keep = "rs L cin ron bank id input_sha local_uF card_uF slew_ns step_ns max_mA min_mA max_mV min_mV at_peak_mV at_gap_mA limit_margin_mA drop_margin_mV".split()
    out = []
    for z in rows:
        y = {k: z[k] for k in keep}
        y["processor_uF"] = z["host_uF"] - z["cin"]
        y["guard_mV"] = 298 - max(z["max_mV"], -z["min_mV"])
        y["inferred_mV"] = 50 - 0.2065 * max(z["max_mA"], -z["min_mA"])
        y["spare_nC"] = 1 - 1000 * abs(z["final_uC"] - z["integral_uC"])
        y["rejected"] = int(
            min(
                y[k]
                for k in (
                    "guard_mV",
                    "inferred_mV",
                    "spare_nC",
                    "drop_margin_mV",
                    "limit_margin_mA",
                )
            )
            <= 0
        )
        out.append(y)
    assert out[0]["rejected"]
    print(
        "Split",
        len(out) - 1,
        "max mA, mV, balance nC",
        max(r["max_mA"] for r in out[1:]),
        max(r["max_mV"] for r in out[1:]),
        min(r["spare_nC"] for r in out[1:]),
    )
    return out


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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    parser.add_argument(
        "--jobs", type=int, default=int(os.environ.get("GR86_THREADS", "4"))
    )
    args = parser.parse_args()
    if not __debug__ or args.jobs < 1:
        raise SystemExit("positive workers and assertions required")
    emit("branch-ports", challenge(args.jobs), args.write)


if __name__ == "__main__":
    main()
