"""Unscreened USB design decision. Check the corners, loading and incremental cost.
Retain fitted controls through interfaces/limits.py. No model vendor approval implied.
"""

import sys, math, itertools as it, csv, io
from collections import Counter
from decimal import Decimal as D
from pathlib import Path
import numpy as np
from limits import hardware, detector, table

P = Path(__file__).resolve().parent
sys.path.insert(0, str(P.parent / "order"))
import pilot as market

FEED = "ERA3AEB4021V"
IN = "C0805C106J8RACAUTO"
OUT = "GCM188R71C105KA64D"
UP = "CRCW060347R0FKEA"
DN = "CRCW06035K10FKEA"
TRIM = "CRCW0603330RFKEA"
SER = "REF35125QDBVRQ1"
SH_A = "LM4050AEM3-2.5/NOPB"
SH_B = "TL4050B25QDBZRQ1"
SHUNT = [
    "CRCW06032K20FKEA",
    "RNCF0603TKW2K00",
    "RNCF0603TKW2K00",
    "CRCW060322R0FKEA",
    "CRCW060310R0FKEA",
]
SERIES = [SER, FEED, IN, OUT, UP, DN]
PAIRS = {
    "series": SERIES,
    "trim": SERIES + [TRIM],
    "shuntA": [SH_A] + SHUNT,
    "shuntB": [SH_B] + SHUNT,
}
SIGNS = (-1, 1)
ERR = (
    0.009
    + 0.008
    + 0.0024
    + 1.34 * 10 ** (-54 / 20)
    + 2 * (0.000240 + 0.000200 + 0.000005)
    + 0.001
)


def save(k, rows):
    buf = io.StringIO()
    w = csv.DictWriter(buf, list(rows[0]), lineterminator="\n")
    w.writeheader()
    for row in rows:
        w.writerow(
            {
                k: format(v, ".10g") if isinstance(v, float) else v
                for k, v in row.items()
            }
        )
    f = P / f"reference-{k}-HOLD.csv"
    if sys.argv[1:] == ["--write"]:
        f.write_text(buf.getvalue())
    assert f.read_text() == buf.getvalue(), k


def cost():
    lots, _, _ = market.population()
    parts = market.index(market.CAPTURE, "listed_mpn")
    for path in (P.parent / "power/candidates-20261227.csv", P / "shunts-20261227.csv"):
        for row in market.read(path):
            m = row["listed_mpn"]
            assert m not in parts and row["status"] == "HOLD"
            parts[m] = row

    def get(m, per, stored):
        if not per:
            return (0, D(0), 0)
        x = lots.get(
            m, dict(historical_moq=0, historical_loss_each=0, historical_setup_floor=0)
        ) | dict(per_start=per)
        p = parts[m]
        assert p["process"] == "smtWeld" and p["isBuyComponent"] == "1"
        d = market.demand(x, p, 2, 25, stored)
        tx = market.trial(x, p, d)
        q = tx["trial_units" if stored else "break_units"]
        return (
            q,
            tx["trial_USD" if stored else "break_USD"],
            max(0, q - int(p["canPresaleNumber"])),
        )

    records = []
    for key, items in PAIRS.items():
        for stored in (False, True):
            for m, n in Counter(items).items():
                base = int(lots.get(m, {}).get("per_start", 0))
                b, u, s = get(m, base, stored)
                a, v, t = get(m, base + n, stored)
                records.append(
                    dict(
                        variant=key,
                        stored_conditional=stored,
                        mpn=m,
                        code=parts[m]["code"],
                        extra_per_board=n,
                        prior_units=b,
                        trial_units=a,
                        public_hint=parts[m]["canPresaleNumber"],
                        short_before=s,
                        short_after=t,
                        added_USD=v - u,
                        added_each_USD=(v - u) / D(50),
                    )
                )
    save("cost", records)
    for key in PAIRS:
        print(
            key,
            "extra USD each (pooled, stored with available breaks)",
            *(
                sum(
                    r["added_each_USD"]
                    for r in records
                    if r["variant"] == key and r["stored_conditional"] == z
                )
                for z in (False, True)
            ),
        )


def interval(v, frac, add=0):
    return tuple(v * (1 + s * frac) + s * add for s in SIGNS)


def bus(dk, old):
    return interval(267000, (0.006 if old else 0.001) + 25e-6 * dk, 0.05), interval(
        100000, (0.002 if old else 0.001) + 25e-6 * dk, 0.02
    )


def source(key, extra, model):
    if key.startswith("shunt"):
        # Total through-temperature at regulation current, load window and
        # independent extra pressure. Check the bias against 65 uA .. 1 mA.
        limit = (0.015 if key == "shuntA" else 0.018) + 0.0012
        sh = interval(2.5, extra * 1e-6, limit)
        down = interval(2000, 0.00235, 0.05)
        top = tuple(r + w for r, w in zip(down, interval(32, 0.06, 0.50), strict=True))
        bias = [
            (x - u) / rf - u / (a + b)
            for x, u, rf, a, b in it.product(
                (4.38, 5.10), sh, interval(2200, 0.06, 0.25), top, down
            )
        ]
        assert min(bias) > 65e-6 and max(bias) < 0.001
        return sh, top, down
    # Compound min and max coefficients. Keep the full 10 mA allowance.
    sh = tuple(
        1.25
        * math.prod(
            1 + s * p * 1.0e-6 for p in (500, 165 * 15, 4.3 * 160, 10 * 60, extra)
        )
        + s * model * 0.001
        for s in SIGNS
    )
    r = interval(5100, 0.06, 0.25)
    if key == "trim":
        r = tuple(a + b for a, b in zip(r, interval(330, 0.06, 0.25), strict=True))
    return sh, interval(47, 0.06, 0.25), r


def bounds(key, dk, old, extra, model, leak):
    sh, top, down = source(key, extra, model)
    j = (leak + 0.01) * 1e-9
    a, b = bus(dk, old)
    refs = [
        (u / r - i * j) / (1 / r + 1 / q)
        for u, r, q, i in it.product(sh, top, down, SIGNS)
    ]
    trips = []
    # Independently oppose both signs of the errors on both nodes.
    for r, q, v, s, n in it.product(a, b, (min(refs), max(refs)), SIGNS, SIGNS):
        p = v + s * ERR
        y = p + (p / q + n * j) * r
        assert abs((y - p) / r - p / q - n * j) < 2e-18
        trips.append(y)
    lo, hi = (4.35, 4.75) if old else (4.40, 4.70)
    low, high = min(trips), max(trips)
    for s, t, v, r, q in zip(
        SIGNS, (low, high), (min(refs), max(refs)), a, reversed(b)
    ):
        assert abs((v + s * ERR) * (1 + r / q) + s * j * r - t) < 1e-13
    return dict(
        variant=key,
        dK=dk,
        aged=old,
        extra_ppm=extra,
        model_mV=model,
        leak_nA=leak,
        low_ref_V=min(refs),
        high_ref_V=max(refs),
        ref_mV=1000 * min(min(refs) - 1.225, 1.254 - max(refs)),
        low_V=low,
        high_V=high,
        trip_mV=1000 * min(low - lo, hi - high),
        check_mV=1000 * min(low - lo, hi - high) - (5 if old else 0),
    )


def limits():
    rows = []
    for k in PAIRS:
        for m in [0.0] if k.startswith("shunt") else [0.0, 1.8, 3.4]:
            for old, age in [
                (False, 0),
                (True, 0),
                (True, 1000),
                (True, 2000),
                (True, 4500),
                (True, 7000),
            ]:
                for dk, leak in ((0, 10), (100, 10), (125, 10), (100, 100)):
                    rows.append(bounds(k, dk, old, age, m, leak))
    save("range", rows)
    for k in PAIRS:
        m = 0.0 if k.startswith("shunt") else 1.8
        q = bounds(k, 100, False, 0, m, 10)

        def reserve(extra):
            p = bounds(k, 100, True, extra, m, 10)
            return min(p["ref_mV"], p["check_mV"])

        a, b = 0.0, 50000.0
        for _ in range(32):
            c = (a + b) / 2
            if reserve(c) > 0:
                a = c
            else:
                b = c
        print(
            k,
            "fresh mV",
            round(q["trip_mV"], 4),
            "life pressure to joint boundary ppm",
            round(a, 3),
        )
    assert bounds("series", 100, False, 0, 1.8, 10)["trip_mV"] > 0
    assert bounds("series", 100, False, 0, 3.4, 10)["trip_mV"] < 0
    assert bounds("trim", 100, False, 0, 3.4, 10)["trip_mV"] < 0
    assert bounds("series", 100, True, 4500, 1.8, 10)["ref_mV"] < 0
    assert bounds("trim", 100, True, 4500, 1.8, 10)["ref_mV"] > 0
    assert bounds("shuntB", 100, True, 2000, 0.0, 10)["ref_mV"] < 0


def loss():
    rows = []
    for name, rf, rc, d, ci, co in (
        ("old trim", 4420, 19600, 2e6, 1.34, 1.56),
        ("fast", 3920, 50.07, 5407, 2.85, 1.56),
        ("trim", 3920, 50.07, 5756.3, 2.85, 1.56),
    ):
        # Coasting barrier d(VREF-VIN)/dt at 300 mV. Reserve the complete
        # C1202 as an additional load, board leakage and typical-plus IQ.
        # The affine numerator is extremal at an endpoint. This test is
        # conditional on no internal sourcing when OUT > VIN.
        for v in (0.30, 1.35):
            room = (
                (v / (rc + d) - 10.01e-9) * ci / (co + 0.001054)
                - (v - 0.3) / rf
                - 5.0e-6
            )
            rows.append(
                dict(
                    network=name,
                    vo_V=v,
                    vin_V=v - 0.30,
                    ci_uF=ci,
                    co_uF=co,
                    extra_sink_room_uA=room * 1e6,
                )
            )
    assert (
        rows[1]["extra_sink_room_uA"] < 0
        and min(r["extra_sink_room_uA"] for r in rows[2:]) > 80.0
    )
    save("coast", rows)
    cap = (2.85, 15.6)
    load = 1.35 / (43.93 + 4793) + 5.0e-6
    # Model the controlled charge branch separately from the external line.
    # This static bound requires a settled output capacitor. A previously
    # charged output, undervoltage or a source transient needs waveform data.
    hi = 4120.0
    lo = 3920.0
    assert 5.1 / lo < 0.0014
    launch = -hi * max(cap) * math.log(1 - 1.7 / (4.38 - load * hi)) / 1000
    # Oppose feed tolerance and reserve a sag to VIN = 1.7 V.
    coast = (
        lo
        * min(cap)
        * math.log((4.38 - load * hi + load * lo) / (1.7 + load * lo))
        / 1000
    )
    assert launch < 140 and coast > 4.2
    print(
        "RC ms to 1.7 V before startup charge, settled hold ms",
        launch,
        coast,
        "headroom uA",
        min(r["extra_sink_room_uA"] for r in rows[2:]),
    )


def unplug():
    # Solve the full state transition [cable, sense], independent of
    # the closed form in limits.py. Time is in ms at the matrix interface.
    db = table("unplug")
    assert len(db) == 2160
    out = []
    for k in ("series", "trim"):
        for model in (1.8, 3.4):
            failed = 0
            valid = []
            for r in db:
                d, aged, j, w, c, h, i = (
                    float(r[n])
                    for n in (
                        "dK",
                        "drift",
                        "nA",
                        "cable_nF",
                        "C1201",
                        "initial_V",
                        "injection_uA",
                    )
                )
                u = (
                    bounds(k, d, bool(aged), 2000 if aged else 0, model, j)["low_ref_V"]
                    - ERR
                )
                t, b = bus(d, bool(aged))
                a, tb = t[0], b[1]
                c += 0.026
                leak = -(j + 0.01) * 1e-9
                # KCL at both nodes, decay in milliseconds.
                g = 1.0e6 / a
                m = np.array([[-g / w, g / w], [g / c, -(g + 1.0e6 / tb) / c]])
                src = np.array([i / w, -leak * 1.0e6 / c])
                dest = np.linalg.solve(m, -src)
                start = np.array([h, (h / a - leak) / (1 / a + 1 / tb)])
                e, v = np.linalg.eig(m)
                assert np.all(e < 0) and np.isrealobj(e)
                gain = v[1, :] * np.linalg.solve(v, start - dest)

                def seen(ms):
                    return dest[1] + float(np.dot(gain, np.exp(e * ms)))

                assert abs(seen(0) - start[1]) < 1e-10 and seen(0) > u
                failed += seen(2.976) > u
                if w <= 10 and i <= 1:
                    low, high = 0.0, 2.976
                    assert seen(high) < u
                    for _ in range(35):
                        mid = (low + high) * 0.5
                        if seen(mid) < u:
                            high = mid
                        else:
                            low = mid
                    valid.append((high + 0.024, d, aged, j, w, c, h, i))
            worst, *at = max(valid)
            assert failed and worst < 3.0
            out.append(
                dict(
                    variant=k,
                    model_mV=model,
                    cases=len(db),
                    misses=failed,
                    bounded=len(valid),
                    worst_ms=worst,
                    slack_ms=3 - worst,
                    **dict(
                        zip(
                            "dK aged leak_nA wire_nF node_nF start_V inject_uA".split(),
                            at,
                            strict=True,
                        )
                    ),
                )
            )
    save("unplug", out)


def main():
    if not __debug__ or sys.argv[1:] not in ([], ["--write"]):
        raise SystemExit("enable assertions")
    hardware()
    detector()
    limits()
    loss()
    cost()
    unplug()


if __name__ == "__main__":
    main()
