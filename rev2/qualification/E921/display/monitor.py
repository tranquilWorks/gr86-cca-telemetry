"""Independent BOX age, throughput and loss challenges. No radio access."""

import csv
from pathlib import Path
import struct
import subprocess
import tempfile

import expiry as budget

here = Path(__file__).resolve().parent
sim = here.parent / "dash-link/sim"
dash = sim.parent / "dash_link"


def sweep():
    with tempfile.TemporaryDirectory() as tmp:
        binary = Path(tmp) / "phase"
        subprocess.run(
            [
                "c++",
                "-std=c++17",
                "-O2",
                "-Wall",
                "-Werror",
                "-Wextra",
                "-I",
                dash,
                here / "monitor_phase.cpp",
                dash / "monitor_text.cpp",
                "-o",
                binary,
            ],
            check=True,
        )
        buf = subprocess.check_output([binary])
    assert buf == (here / "monitor-phase-HOLD.csv").read_bytes()
    rows = [
        {k: int(v) for k, v in x.items()}
        for x in csv.DictReader(buf.decode("ascii").splitlines())
    ]
    for period in [40, 20]:
        r = [x for x in rows if x["rpm_offer_ms"] == period]
        assert len(r) == 63 and {(i["draw_ms"], i["phone_ms"]) for i in r} == {
            (d, p) for d in range(30, 33) for p in range(20, 41)
        }
        assert all(x["phases"] == x["draw_ms"] * x["phone_ms"] for x in r)
        assert sum(x["phases"] for x in r) == 58590
        assert max(x["oil_age_ms"] for x in r) == 103
        assert max(x["local_rpm_age_ms"] for x in r) <= 40
        span = max(max(x["rpm20_ms"], x["oil20_ms"]) for x in r)
        assert span * 1000 + 26008 <= 1000000
        bad = sum(x["rpm_age_ms"] > 100 for x in r)
        assert bad == (39 if period == 40 else 0)
        worst = max(x["rpm_age_ms"] for x in r)
        assert worst == period + 40 + 35 - 2
        if period == 40:
            (witness,) = [x for x in r if x["draw_ms"] == 30 and x["phone_ms"] == 24]
            assert witness["legacy_rpm20_ms"] == 1200 and witness["rpm20_ms"] == 810
        print(
            "MONITOR",
            period,
            "ms RPM offers, 58590 phases, span us spare",
            1000000 - 26008 - span * 1000,
            "worst RPM ms",
            worst,
            "over 100 ms in",
            bad,
            "of 63 sets",
        )
    # The commercial app controls filters. Fast timing under two PIDs
    # does not prove spare radio capacity under all channel sets.
    source = (
        here.parent / "firmware-source/firmware/rev1/cca_telemetry/cca_telemetry.ino"
    ).read_text()
    assert "BLE_TOKEN_RATE_PER_SECOND = 120;" in source
    baseline = 50 + 25 + 11 + 6
    fast = baseline + 25
    assert baseline + 10 < 120 and fast == 117 and fast + 10 > 120
    return rows


def scripted():
    def read(name):
        with (sim / ("monitor-" + name + "-HOLD.csv")).open() as f:
            rows = list(csv.DictReader(f))
        result = {(int(x["upstream_ms"]), int(x["phone_period_ms"])): x for x in rows}
        assert len(result) == len(rows)
        return result

    old = read("cadence-incoming")
    missed = read("cadence-alias")
    candidate, fast = read("cadence"), read("fast")
    assert len(old) == 7 and len(candidate) == 11
    assert (
        set(candidate)
        == set(fast)
        == set(missed)
        == set(old) | {(0, 24), (35, 24), (35, 23), (35, 26)}
    )
    for key in old:
        for field in ["rpm_min", "pressure_min"]:
            assert int(candidate[key][field]) >= int(old[key][field])
    for key in [(0, 24), (35, 24)]:
        assert (
            int(missed[key]["rpm_min"]) == 16 and int(candidate[key]["rpm_min"]) >= 24
        )
    late = []
    for rows in [candidate, fast]:
        for (delay, period), r in rows.items():
            count = min(int(r[k + "_min"]) for k in ("pressure", "rpm"))
            span = max(int(r[k + "_span20_ms"]) for k in ("pressure", "rpm"))
            rate = count >= 20 and span * 1000 + 26008 <= 1000000
            assert rate == (r["service"] == "met") == (period <= 40)
            assert (int(r["blank_decisions"]) == 0) == (period <= 40)
            assert int(r["render_errors"]) == 0
            tail = 10 + int(r["max_to_callback_ms"]) + 40
            assert tail == int(r["tail_ms"])
            draw = 10 + int(r["max_oil_draw_age_ms"])
            bound = max(tail, draw) * 1000
            confirm = bound + budget.UPPER - budget.DRAW
            fresh = bound <= budget.DRAW and int(r["max_rpm_draw_age_ms"]) <= 100
            assert fresh == (r["decision"] == "within")
            if delay <= 35 and period <= 40:
                assert fresh and confirm <= budget.LIMIT
            if delay == 260:
                assert not fresh and rate and draw == 289 and confirm == 450008
                late.append(confirm)

    # Delay cannot be uniquely recovered from ID or payload. Same
    # callback clock and byte stream, incompatible acquisition clocks.
    def trace(delay):
        return [
            (t - delay, t, struct.pack(">BiBi", 7, 1600 + t, 8, 2500 + t))
            for t in range(1000, 2000, 20)
        ]

    first, second = trace(20), trace(260)
    assert [x[1:] for x in first] == [x[1:] for x in second]
    assert (
        max(t - a for a, t, _ in first) < 106 < 250 < min(t - a for a, t, _ in second)
    )
    assert len(late) == 2
    print(
        "MONITOR fastest controls pass, 60 ms rate misses, delayed optical bound us",
        max(late),
        "HOLD",
    )


if __name__ == "__main__":
    assert __debug__
    sweep()
    scripted()
