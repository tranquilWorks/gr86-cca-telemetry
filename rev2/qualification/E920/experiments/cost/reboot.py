"""Check I05 rejection after both writes, with the staged station and fake hardware only."""
import csv
import datetime as dt
from hashlib import sha256
import io
from itertools import product
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
E = HERE.parents[1]
BASELINE = "d5e2ec594457feabf7c2617be05141327b9beec4a7f0b96901fc62b84e8124b8"


def reject(fn, expected):
    try:
        fn()
    except ValueError as error:
        if expected not in str(error):
            raise AssertionError((expected, str(error))) from error
    else:
        raise AssertionError("Accepted " + expected)


def challenge(cal, clock, before, after, switched):
    class Meter(clock.PhysicalPath):
        # PhysicalPath exercises the production clock branch using an in-memory
        # fixture. Both measured channels see a common signed offset.
        def metadata(self):
            return dict(super().metadata(), uncertainty_V=.000400)

        def observe(self):
            sig, exc, amps, stable = super().observe()
            sign = before if self.boot == 1 else after
            offset = .000400 * sign if self.mode != "open" or not switched else 0.
            return sig + offset, exc + offset, amps, stable

    start = clock.MIDNIGHT + dt.timedelta(minutes=90)
    clock.Clock.at = start
    fixture = Meter()
    report = {}

    def measure():
        cal.run(fixture.device, fixture, report, True, "EXAMPLE",
                nonces=(f"{i:016X}" for i in range(1, 32)))

    failure = ""
    if before == after:
        measure()
    else:
        failure = "reboot drift" if switched else "open signal residual"
        reject(measure, failure)
    record = json.loads(json.dumps(report, allow_nan=False))
    assert record["outputs_off"] and record["open_after_shutdown"] and fixture.is_off()
    assert sum(s.startswith("CAL VERIFY") for s, _ in record["commands"]) == 2
    assert record["before_boot"] != record["after_boot"]
    assert record["pre_cycle"] == record["post_cycle"]
    assert "ready=yes" in record["post_cycle"]
    assert cal.parse_final(record["post_cycle"], record["unit"]) == record["parsed"]
    assert record["ratio"] <= .00130
    clock.Clock.at = start + dt.timedelta(seconds=1)
    refusals = 0
    if not failure:
        assert record["verdict"] == "electrical sweep only"
        cal.audit(record, start.date())
        clock.seal(record)
    else:
        assert record["verdict"] == "abort"
        # A failed open-signal check exits before appending that metered
        # reading. Replay detects an incomplete acquisition in this case.
        reason = "reboot drift" if switched else "missing observation"
        verdict = dict(record, verdict="electrical sweep only")
        disguised = dict(verdict, retest=record["bounds"],
                         readback_sha256=sha256(record["post_cycle"].encode()).hexdigest())
        for attempt in (record, verdict, disguised):
            reject(lambda: cal.audit(attempt, start.date()), reason)
            reject(lambda: clock.seal(attempt),
                   "station shutdown required" if attempt is record else reason)
            refusals += 2
    return dict(offset_scope="switched" if switched else "all",
                before_uV=400*before, after_uV=400*after,
                initial_ratio=f'{record["ratio"]:.12f}',
                initial_SIG_uV=round(1e6*record["bounds"]["SIG"]),
                initial_EXC_uV=round(1e6*record["bounds"]["EXC"]),
                retest_SIG_uV=round(1e6*record["retest"]["SIG"]) if "retest" in record else "",
                retest_EXC_uV=round(1e6*record["retest"]["EXC"]) if "retest" in record else "",
                outcome=failure or "synthetic sweep", refusals=refusals)


def replay():
    if not __debug__:
        raise RuntimeError("Run without optimization")
    sys.dont_write_bytecode = True
    for name in ("GR86_I05_CUSTODY", "GR86_A08_RAW"):
        os.environ.pop(name, None)
    sys.path.insert(0, str(E/"tools"))
    import bench
    import product as board

    with TemporaryDirectory() as home:
        p = bench.scope["stage"](Path(home)/"E920")
        station = p.parents[1]/"station"
        sys.path[:0] = map(str, (p, p.parent, station))
        import calibrate
        import dry_unit
        import utc_test

        dry_unit.synthetic_station()
        assert board.pin(board.BIND) == BASELINE
        assert Path(calibrate.__file__) == station/"calibrate.py"
        assert board.load()["calibration"]["staged_sha"] == board.pin(station/"calibrate.py")
        with patch.object(dt, "datetime", utc_test.Clock):
            rows = [challenge(calibrate, utc_test, before, after, switched)
                    for before, after in product((-1, 1), repeat=2)
                    for switched in (False, True)]
    assert len(rows) == 8 and sum(r["refusals"] for r in rows) == 24
    stream = io.StringIO()
    writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return stream.getvalue().encode()


if __name__ == "__main__":
    if sys.argv[1:] not in ([], ["--csv"]):
        raise SystemExit("Use reboot.py [--csv]")
    data = replay()
    if sys.argv[1:]:
        sys.stdout.buffer.write(data)
    else:
        if data != (HERE/"reboot-HOLD.csv").read_bytes():
            raise ValueError("I05 reboot results changed")
        print("PASS 8 ready maps, 4 healthy synthetic I05 archives, "
              "12 adverse station audits and 12 I05 refusals. HOLD.")
