"""Integer split-feed screen. Lifecycle sensitivities and two-lot cost, never a substitution order."""

import csv, sys, itertools as it, math
from decimal import Decimal as D
from io import StringIO
from pathlib import Path
from functools import lru_cache

P = Path(__file__).resolve().parent
BASE = P.parents[1] / "E920/experiments/d-mesh"
sys.path.insert(0, str(P.parent / "order"))
import pilot as market

CAPS = ("C1210C106J3RACAUTO", "C1210C475J5RACAUTO", "C1210C225K5RACAUTO")
NOM = (100, 47, 22)  # tenths of a uF
MAX_TENTHS = 1420
SOCKET = (2, 0, 0)
CIN = (0, 0, 1)


def save(k, rows):
    buf = StringIO()
    w = csv.DictWriter(buf, list(rows[0]), lineterminator="\n")
    w.writeheader()
    for r in rows:
        w.writerow(
            {k: format(n, ".10g") if isinstance(n, float) else n for k, n in r.items()}
        )
    out = P / ("branch-" + k + "-HOLD.csv")
    if sys.argv[1:]:
        out.write_text(buf.getvalue())
    assert out.read_text() == buf.getvalue()


def read(path):
    with path.open() as f:
        return list(csv.DictReader(f))


def dot(x, y):
    return sum(a * b for a, b in zip(x, y, strict=True))


def total(*p):
    return tuple(map(sum, zip(*p, strict=True)))


def factors():
    rows = read(BASE / "floors-HOLD.csv")
    for name, age in (
        ("tenYears", 0.85),
        ("ratedTCC", 0.85),
        ("ratedTCC", 0.7),
        ("joint", 0.85),
        ("joint", 0.7),
    ):
        g = [x for x in rows if x["scenario"] == name and float(x["retention"]) == age]
        unit = tuple(
            min(float(x[k]) for x in g) for k in ("unit_uF", "C185_uF", "C216_uF")
        )
        if name == "tenYears":
            # Referee hours in the three MPN-specific KEMET spec sheets, page one.
            assert len(g) == 1
            (reference,) = [
                x
                for x in rows
                if x["scenario"] == "ratedTCC" and float(x["retention"]) == 0.85
            ]
            for h, k, u in zip(
                (48, 1000, 1000), ("unit_uF", "C185_uF", "C216_uF"), unit, strict=True
            ):
                assert (
                    abs(
                        float(reference[k]) / 0.85 * (1 - 0.03 * math.log10(87660 / h))
                        - u
                    )
                    < 1e-9
                )
            for trim in (48, 1000):
                (r,) = [
                    a
                    for a in read(BASE / "age-HOLD.csv")
                    if a["hours10"] == "48"
                    and a["hours47"] == a["hours22"] == str(trim)
                    and a["loss10_percent"] == a["loss_trim_percent"] == "3"
                ]
                z = tuple(float(r[k]) for k in ("C10_uF", "C47_uF", "C22_uF"))
                if trim == 48:
                    yield "retain-48h-stress", z, 0.85
                else:
                    assert max(abs(a - b) for a, b in zip(z, unit)) < 1e-8
        yield name + "-" + str(age), unit, age


def families(unit, need, ceiling):
    # Complete integer range. Count the scarce capacitor sites on each rail.
    for i in range(ceiling // 100 + 1):
        for j in range((ceiling - 100 * i) // 47 + 1):
            for k in range((ceiling - 100 * i - 47 * j) // 22 + 1):
                members = i, j, k
                value = dot(members, unit)
                if value >= need:
                    yield members, dot(members, NOM), value


def winners(unit, age):
    small = 0.8 * 0.85 * 0.60 * age
    lo, hi = 53.0 - 0.1 * small, 38.0 - 6.4 * small
    largest = max(x / n for x, n in zip(unit, NOM))
    reserve = MAX_TENTHS - dot(CIN, NOM)
    # Even a fractional mix of the most charge-efficient capacitor cannot beat these bounds.
    low = list(families(unit, lo, reserve - math.ceil(hi / largest)))
    high = list(families(unit, hi, reserve - math.ceil(lo / largest)))
    for (a, na, av), (b, nb, bv) in it.product(low, high):
        q = na + nb + dot(CIN, NOM)
        if q <= MAX_TENTHS:
            assert q * 0.156 + 11.872 + 1.608 <= 235 + 1e-10
            yield (a, b, q, av - lo, bv - hi)


def price_study():
    lots, _, _ = market.population()
    parts = market.index(market.CAPTURE, "listed_mpn")
    for r in read(P / "candidates-20261227.csv"):
        assert (
            r["listed_mpn"] not in parts
            and r["status"] == "HOLD"
            and r["process"] == "smtWeld"
        )
        parts[r["listed_mpn"]] = r

    @lru_cache(None)
    def bid(m, per):
        p = parts[m]
        blank = dict(historical_moq=0, historical_setup_floor=0, historical_loss_each=0)
        data = lots.get(m, blank) | dict(per_start=per)
        if not per:
            return dict(qty=0, short=0, USD=D("0"))
        demand = market.demand(data, p, 2, 25)
        a = market.trial(data, p, demand)
        return dict(
            qty=a["break_units"],
            short=max(0, a["break_units"] - int(p["canPresaleNumber"])),
            USD=a["break_USD"],
        )

    def costs(counts):
        return sum(bid(m, n)["USD"] for m, n in zip(CAPS, counts, strict=True)) / 50

    def delta(counts):
        sites = {ref: m for m, x in lots.items() for ref in x["refs"].split()}
        # The two clocks and the entire U804 divider network remain charged at
        # fitted costs. No cost credit for an unchosen protection change.
        from collections import Counter

        changes = Counter(dict(zip(CAPS, counts, strict=True)))
        changes.update(("PT0805FR-070R27L", "RT0603BRD0722K1L"))
        changes.subtract(
            sites[r] for r in "C155 C156 C157 C179 C201 C204 C801 C803 R183".split()
        )
        assert len(changes) == 8
        for m, step in sorted(changes.items()):
            n = int(lots[m]["per_start"]) if m in lots else 0
            before = bid(m, n)
            after = bid(m, n + step)
            assert n + step >= 0
            yield dict(
                mpn=m,
                code=parts[m]["code"],
                fitted=n,
                trial=n + step,
                fitted_buy=before["qty"],
                trial_buy=after["qty"],
                counter=parts[m]["canPresaleNumber"],
                short=after["short"],
                was_USD=before["USD"],
                trial_USD=after["USD"],
                unit_delta_USD=(after["USD"] - before["USD"]) / 50,
                status="HOLD",
            )

    return costs, delta


def run():
    costs, delta = price_study()
    assert abs(MAX_TENTHS * 0.156 + 11.872 + 1.608 - 235) < 1e-12
    rows = []
    for kind, unit, age in factors():
        options = list(winners(unit, age))
        # Optimistic lower limit even with infinite space and identical charge efficiency on both rails.
        need = 91.0 - 6.5 * 0.8 * 0.85 * 0.60 * age
        ideal = need / max(p * 10 / n for p, n in zip(unit, NOM)) + dot(CIN, NOM) * 0.1

        def key(r):
            a, b, q, x, y = r
            ns = total(a, b, SOCKET, CIN)
            return costs(ns), sum(ns), q, -min(x, y), a, b

        cheap = min(options, key=key, default=None)
        best = min(
            options,
            key=lambda r: (key(r)[1], key(r)[0], r[2], sum(r[0]), key(r)[3:]),
            default=None,
        )
        row = dict(
            corner=kind,
            C10=unit[0],
            C47=unit[1],
            C22=unit[2],
            small_age=age,
            fractional_min_Q_equiv_uF=1.56 * ideal + 11.872 + 1.608,
            bus_solutions=len(options),
            socket_spare_uF=dot(unit, SOCKET) + 0.1 * 0.8 * 0.85 * 0.60 * age - 12.0,
            local="",
            host="",
            local_spare_uF="",
            host_spare_uF="",
            Q_spare_uF="",
            sites="",
            bank_USD="",
            min_bank_USD="",
            min_cost_sites="",
            status="HOLD",
        )
        if best:
            a, b, q, x, y = best
            row.update(
                local=" ".join(map(str, a)),
                host=" ".join(map(str, b)),
                local_spare_uF=x,
                host_spare_uF=y,
                Q_spare_uF=(MAX_TENTHS - q) * 0.156,
                sites=key(best)[1],
                bank_USD=key(best)[0],
                min_bank_USD=key(cheap)[0],
                min_cost_sites=key(cheap)[1],
            )
        if kind.startswith("tenYears"):
            assert options and row["socket_spare_uF"] > 0 and dot(CIN, unit) >= 1.38
            ns = total(a, b, SOCKET, CIN)
            chosen = list(delta(ns))
            print(
                "KEMET units per board",
                ns,
                "delta",
                sum(r["unit_delta_USD"] for r in chosen),
                "USD/board excluding detection and layout",
            )
            save("delta", chosen)
        if kind == "ratedTCC-0.85":
            assert (
                not options
                and row["fractional_min_Q_equiv_uF"] > 235
                and row["socket_spare_uF"] < 0
            )
        rows.append(row)
    save("banks", rows)


if __name__ == "__main__":
    if not __debug__ or sys.argv[1:] not in ([], ["--write"]):
        raise SystemExit("assertions required")
    run()
