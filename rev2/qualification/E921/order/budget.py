"""Verify public calculator comparisons and cash required at each start, offline."""

import csv
from decimal import Decimal as D
from hashlib import sha256
from io import StringIO
from pathlib import Path
import re
import zipfile

P = Path(__file__).resolve().parent
SEALED = "c53122d8b334e396ff20a4ca4656de0cbdb404e79d668b22cfc173035c3b7d47"
CALCULATOR = "34dfc61490ff04c7503d7577940820fa250a9bf84ba7792ab2124984097d1f03"


def read(path):
    with path.open(newline="") as f:
        data = list(csv.DictReader(f, strict=True))
    assert data and all(
        None not in r and None not in r.values() and r["status"] == "HOLD" for r in data
    )
    return data


def fabrication(E):
    manifest = E / "quote/HOLD.sha256"
    assert sha256(manifest.read_bytes()).hexdigest() == SEALED
    for line in manifest.read_text().splitlines():
        key, name = line.split("  ")
        assert sha256((manifest.parent / name).read_bytes()).hexdigest() == key, name
    with zipfile.ZipFile(E / "quote/CAM-HOLD.zip") as z:
        edge = z.read("GR86_Rev1-Edge_Cuts.gm1").decode()
    # This outline's only two arcs round the near-origin corner, well inside the four extrema.
    assert "%MOMM*%" in edge and "%FSLAX46Y46*%" in edge and edge.count("G02*") == 2
    coords = re.findall(r"^X(-?\d+)Y(-?\d+)", edge, re.M)
    dims = [(max(a) - min(a)) / 10**6 for a in zip(*(map(int, p) for p in coords))]
    assert dims == [120.8, 99]
    stack = read(E / "quote/stack-HOLD.csv")
    assert [D(r["thickness_mm"]) for r in stack if r["kind"] == "core"] == [
        D(".16")
    ] * 2
    assert {r["material"] for r in stack if r["kind"] == "core"} == {"FR4 Tg170"}
    price = P / "ESTIMATOR-20261227-HOLD.csv"
    assert sha256(price.read_bytes()).hexdigest() == CALCULATOR
    rows = read(price)
    quotes = {}
    for r in rows:
        assert [float(r[x]) for x in ("x_mm", "y_mm")] == dims
        assert r["stack"] == "JLC061621-7628" and not any(
            r[k] for k in ("confirmed_offer", "actual_drawing_USD", "approval")
        )
        fees = [
            D(v)
            for k, v in r.items()
            if k.endswith("_USD")
            and k not in ("Calculated Price_USD", "actual_drawing_USD")
        ]
        assert (
            len(fees) == 14
            and min(fees) >= 0
            and sum(fees) == D(r["Calculated Price_USD"])
        )
        assert (
            D(r["Impedance Control_USD"]) > 0 and D(r["Impedance Test Report_USD"]) > 0
        )
        if r["role"] == "wrong Tg control":
            assert r["material"] == "FR4 TG155"
            continue
        assert r["role"] == "unselected stack comparison" and r["material"].endswith(
            "TG170"
        )
        key = r["material"], int(r["bare_quantity"])
        assert key not in quotes
        quotes[key] = sum(fees)
    assert len(rows) == 6 and len(quotes) == 4
    return quotes


def split(order, basis):
    # Allocate annual purchases at the first start. Independent buys draw once per setup.
    by_mpn = lambda k: {r["mpn"]: r for r in read(order / (k + "-HOLD.csv"))}
    mix, stored, one = map(by_mpn, ["mix", "stored", "lot25"])
    assert len(mix) == 217 and mix.keys() == stored.keys() == one.keys()
    first = second = 0
    mode = basis + "_USD"
    n = 0
    for m, r in mix.items():
        separate = D(r["separate_USD"]) if basis == "trial" else 2 * D(one[m][mode])
        annual = D(stored[m][mode])
        assert D(r[mode]) == min(separate, annual)
        if annual <= separate:
            first += annual
            n += 1
        else:
            first += separate / 2
            second += separate / 2
    return first, second, n


def counters(E):
    """Tie even rejected electrical candidates to the exact public capture."""
    from pilot import CAPTURE

    rows = (
        read(CAPTURE)
        + read(E / "power/candidates-20261227.csv")
        + read(E / "interfaces/shunts-20261227.csv")
    )
    stock = {r["code"]: r["canPresaleNumber"] for r in rows}
    assert len(stock) == len(rows) == 225

    def check(code, count):
        if code not in stock or stock[code] != count:
            raise ValueError("stale stock for " + code)

    total = 0
    for name, k, v, size in [
        *(
            (f"order/{plan}", "code", "public_hint", 217)
            for plan in ("pilot2", "pilot5", "lot25", "pooled", "stored")
        ),
        ("order/triage", "public_lookup", "stock_or_public_hint", 217),
        ("order/balances-20261227", "code", "canPresaleNumber", 217),
        ("order/history", "current_code", "presale", 217),
        ("order/exceptions", "code", "public_hint", 87),
        ("power/branch-delta", "code", "counter", 8),
        ("interfaces/reference-cost", "code", "public_hint", 46),
    ]:
        with (E / (name + "-HOLD.csv")).open() as f:
            items = [r for r in csv.DictReader(f, strict=True) if r[k]]
        assert len(items) == size
        if size == 217:
            assert len({r[k] for r in items}) == 217
        for r in items:
            check(r[k], r[v])
        total += size
    before = {
        r["code"]: r["canPresaleNumber"]
        for r in read(E / "order/public-20261226-2357.csv")
    }
    stale = 0
    for code, amount in before.items():
        try:
            check(code, amount)
        except ValueError:
            stale += 1
    assert len(before) == 217 and stale == 32
    print(
        total,
        "public counters match across 11 tables,",
        stale,
        "stale December 26 witnesses rejected",
    )


def compute(E):
    counters(E)
    quotes = fabrication(E)
    order = E / "order"
    splits = {k: split(order, k) for k in ("preorder", "break", "trial")}
    data = []
    for r in read(order / "cost-HOLD.csv"):
        assert r["landed_USD"] == "" and r["barePCB"] == ""
        start, boards = (int(r[k]) for k in ("starts", "assembled"))
        qty = boards // start
        assert start in (1, 2) and qty * start == boards and qty in (2, 5, 25)
        plan, basis = r["plan"], r["component_basis"]
        parts = D(r["parts_USD"])
        if plan == "mix":
            first, last, annual = splits[basis]
        elif plan == "separate":
            first, last, annual = parts / 2, parts / 2, 0
        else:
            first, last, annual = parts, D(0), 217 if start == 2 else 0
        assert first + last == parts
        keys = "owner_U401_USD setup stencil hand feeders SMT secondary review packing xray fixture".split()
        other = sum(D(r[k]) for k in keys) / start
        assert first + last + other * start == D(r["subtotal_USD"])
        bare = max(5, qty)
        for material in sorted({k[0] for k in quotes}):
            fee = quotes[material, bare]
            a = first + other + fee
            b = last + other + fee if start == 2 else D(0)
            assert a + b == D(r["subtotal_USD"]) + start * fee
            data.append(
                dict(
                    plan=plan,
                    starts=start,
                    assembled_each=qty,
                    component_basis=basis,
                    fee_basis=r["fee_basis"],
                    pooled_lines=annual,
                    material_screen=material,
                    bare_each=bare,
                    estimator_each_start_USD=fee,
                    owner_and_assembly_each_start_USD=other,
                    parts_A_USD=first,
                    parts_B_USD=last if b else "",
                    cash_A_USD=a,
                    cash_B_USD=b or "",
                    cash_A_per_board_USD=a / qty,
                    cash_B_per_board_USD=b / qty if b else "",
                    cash_total_USD=a + b,
                    average_USD=(a + b) / boards,
                    above_150_USD=(a + b) / boards - 150,
                    Newark_owner_unit_USD=D("19.55"),
                    Newark_A_USD=a - D(r["owner_U401_USD"]) / start + D("19.55") * qty,
                    Newark_B_USD=b - D(r["owner_U401_USD"]) / start + D("19.55") * qty
                    if b
                    else "",
                    Newark_average_USD=(a + b - D(r["owner_U401_USD"])) / boards
                    + D("19.55"),
                    actual_stack_USD="",
                    delivered_USD="",
                    approved="",
                    status="HOLD",
                )
            )
    assert (
        len(data)
        == len(
            {
                (r["plan"], r["component_basis"], r["fee_basis"], r["material_screen"])
                for r in data
            }
        )
        == 126
    )
    return data


def verify(E, write=False):
    assert __debug__
    rows = compute(E)
    stream = StringIO()
    out = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
    out.writeheader()
    out.writerows(rows)
    path = P / "cash-HOLD.csv"
    if write:
        path.write_bytes(stream.getvalue().encode())
    assert path.read_bytes() == stream.getvalue().encode()
    for r in rows:
        if r["component_basis"] == "trial" and r["fee_basis"] == "leadless":
            print(
                r["plan"],
                r["material_screen"],
                *[
                    str(round(r[k], 2)) if r[k] else "-"
                    for k in ("cash_A_USD", "cash_B_USD", "average_USD")
                ],
            )
    print(len(rows), "conditional comparisons. No accepted supplier prices. HOLD.")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("enable assertions")
    verify(P.parent)
