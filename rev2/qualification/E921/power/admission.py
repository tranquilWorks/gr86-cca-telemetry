"""Rail Y rectifier candidates. Necessary bounds, no permission to change the circuit."""

from itertools import product
from math import log1p
from decimal import Decimal as D
import sys

import exchange as ex

X = 4.87
floor = 4.70
Y = 695.117
small = 210.56
peak = (
    (0.240 + 0.235 + 0.180 + 0.003421978 + 0.0043) * 3.46 / (floor * 0.80)
    + 0.024106
    + 0.0011
)
available = 0.930 - 0.010 - 0.253
assert peak < available


def thresholds(top, bottom, leak, rising):
    volt = (1.183, 1.223) if rising else (1.076, 1.116)
    t = [a * top for a in (0.9935, 1.0065)]
    b = [a * bottom for a in (0.9935, 1.0065)]
    return [
        v + (v / bot + i * 1.0e-6) * up
        for v, up, bot, i in product(volt, t, b, (-leak, leak))
    ]


def integrated():
    # LM73100. Retain existing startup budget and live ramp tests.
    assert min(thresholds(4990, 1000, 0.1, True)) > 5.1
    assert min(thresholds(6340, 931, 1.0, True)) > 5.1
    delay = max(
        -3.432e-3
        * a
        * b
        / (a + b)
        * log1p(-1.223 / ((4.65 / a - 0.1e-6) * a * b / (a + b)))
        for a, b in product(
            (4990 * 0.9935, 4990 * 1.0065), (2000 * 0.9935, 2000 * 1.0065)
        )
    )
    source = ex.records(ex.B / "experiments/rejoin/time-HOLD.csv")
    fixed = float(source[0]["prior_ms"]) - 4.46642144 * 31.41125
    available_ms = 930 - fixed - delay
    # Equation 4 specifies nominal ramp only. Scale vs current as
    # a challenge, with the same +/-6% effective capacitor allowance.
    lo = 16.88325 * 2 * 3.66 / (0.94 * 2.34)
    hi = available_ms / 5.10 * 2 * 1.15 / (1.06 * 2.34)
    assert lo > hi > 0.0
    rows = []
    for name, up, down in [
        ("fitted_enable", 4990, 1000),
        ("fitted_power_good", 6340, 931),
        ("trial_enable", 4990, 2000),
        ("trial_power_good", 4990, 2000),
    ]:
        leak = 0.1 if name.endswith("enable") else 1.0
        rise = thresholds(up, down, leak, True)
        fall = thresholds(up, down, leak, False)
        rows.append(
            dict(
                pin=name,
                upper_ohm=up,
                lower_ohm=down,
                rise_min_V=min(rise),
                rise_max_V=max(rise),
                fall_min_V=min(fall),
                fall_max_V=max(fall),
                trial_enable_delay_ms=delay,
                trial_ramp_budget_ms=available_ms,
                trial_min_dvdt_nF=lo,
                trial_max_dvdt_nF=hi,
                status="NOT_SELECTED",
            )
        )
    return rows


def release():
    # Start from the most favorable constant X. A step reversal starts
    # with zero delivery until the hypothesized gate admits current.
    rows = []
    for name, threshold, wait, vf in [
        ("LM73100", 0.125, 50.0, 0.0),
        ("LM74700", 0.057, 2.6, 0.029),
    ]:
        for cap, r, initial in product(
            (small, Y), (0.141, ex.RPATH, 0.230), (3.729275355795594, 4.70)
        ):
            ready = X - threshold - peak * wait / cap
            steady = X - max(peak * r + vf, peak * (r + 0.004) if vf else 0.0)
            delta = X - ready
            # In the fast-on limit ignore the forward regulator while
            # charging to challenge the shunt. It is not a current limit.
            instant = delta / r
            limit = min(X - floor, r * available)
            response = cap * (limit - threshold) / peak
            assert abs(cap * (X - threshold - ready) - wait * peak) < 1.0e-9
            # A passive closing path from the challenge prebias cannot
            # limit inrush and support steady load at the same time.
            need_now = (X - initial) / available
            free = available - peak
            q = cap * (max(initial, steady) - initial)
            rows.append(
                dict(
                    case=name,
                    storage_uF=cap,
                    base_mohm=r * 1000,
                    prebias_V=initial,
                    admission_mV=threshold * 1000,
                    delay_us=wait,
                    conditional_voltage_deadline_us=cap
                    * (X - floor - threshold)
                    / peak,
                    conditional_joint_deadline_us=response,
                    gate_at_end_mV=delta * 1e3,
                    delay_floor_spare_mV=(ready - floor) * 1000,
                    steady_spare_mV=(steady - floor) * 1000,
                    frozen_X_path_mA=instant * 1000,
                    instant_spare_mA=1000 * (available - instant),
                    passive_at_prebias_A=(X - initial) / r,
                    min_passive_mohm=need_now * 1e3,
                    max_live_mohm=(X - floor - vf) / peak * 1000,
                    min_refill_us_with_load=q / free,
                    status="SENSITIVITY_ONLY",
                )
            )
    trial = [r for r in rows if r["prebias_V"] < 4.0]
    assert all(r["min_passive_mohm"] > r["max_live_mohm"] for r in trial)
    assert all(
        r["delay_floor_spare_mV"] < 0
        for r in trial
        if r["case"] == "LM73100" and r["storage_uF"] == small
    )
    for r in trial:
        if r["case"] == "LM74700":
            assert r["conditional_joint_deadline_us"] > r["delay_us"]
            assert (r["steady_spare_mV"] > 0) == (r["base_mohm"] < 230.0)
    return rows


def screen():
    (zero,) = [
        r
        for r in ex.records(ex.P / "reverse-history-HOLD.csv")
        if r["source"] == "traces" and int(r["index"]) == 0
    ]
    peak_rev = float(zero["peak_reverse_A"])
    assert peak_rev < 0.2
    transfer = ex.records(ex.P / "transfer-HOLD.csv")
    (isolated,) = [r for r in transfer if r["option"] == "ideal"]
    x = float(isolated["X_end_V"])
    assert x < 2.5
    direct = ex.records(ex.P / "reverse-parts-20261227.csv")
    charge = {}
    for r in direct:
        assert r["isBuyComponent"] == "1" and r["process"] == "smtWeld"
        assert int(r["canPresaleNumber"]) >= 50 and int(r["preMinPurchaseNum"]) <= 50
        (p,) = [
            D(z)
            for lo, hi, z in (x.split(":") for x in r["price_USD"].split("|"))
            if int(lo) <= 50 <= int(hi)
        ]
        charge[r["listed_mpn"]] = p
    assert charge == {
        "TPS2121RUXR": D(".6291"),
        "TPS2116DRLR": D(".2435"),
        "LM73100RPWR": D(".799"),
        "LM74700QDBVRQ1": D("1.6584"),
        "CSD17577Q3A": D(".42"),
    }
    print(
        "Enabled reference peak reverse mA",
        peak_rev * 1000,
        "ideal interruption X V",
        x,
        "illustrative hot direct path mOhm",
        (ex.RPATH - 0.024 + 0.04485) * 1000,
    )
    print(
        "Unfitted controller + FET USD",
        charge["LM74700QDBVRQ1"] + charge["CSD17577Q3A"],
    )


if __name__ == "__main__":
    if not __debug__ or sys.argv[1:] not in ([], ["--write"]):
        raise SystemExit("enable assertions")
    screen()
    for name, rows in [("admission", release()), ("redrive", integrated())]:
        ex.report(rows, name, bool(sys.argv[1:]))
        print(name, len(rows), "HOLD")
