"""Exercise the E9.20 issue 257 supplementary PG ramp reader.

From rev2/qualification/E920 run python3 -B /path/to/pg_overlap.py.
These synthetic examples exercise the offline HOLD reader only. They do not
represent an actual test or override the separate card interruption survey.
"""
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path.cwd() / "experiments"))
import overlap_trial as trial
import overlap as pg


def replay(root):
    meta = json.loads(pg.TEMPLATE.read_bytes())
    meta.update(serial="fixture", unit="test", instrument_record="test", lot="L1")
    meta["artifacts"]["interruption_review"]["acquisition_id"] = "test"
    run = root/"metadata.json"
    run.write_text(json.dumps(meta))

    def case(tag, *, expected, peak=198000, **change):
        witness = trial.specimen(root, tag)
        witness.update(change)
        witness["intervals"][0]["u801_peak_ua"] = peak
        doc = dict(identity=pg.archive.identify(meta,"test","socket-ramp"), events=[witness])
        key = trial.write(root, json.dumps(doc).encode(), "json")
        try:
            report, = pg.load(run, root, key)
        except ValueError as e:
            print(tag, "REJECTED", e)
            assert expected is False
        else:
            print(tag, "ACCEPTED BY SUPPLEMENT", report["status"])
            assert expected and report["status"] == "HOLD"

    case("original", expected=True)
    case("rise_13.3004_ms_early", expected=True, sg_low_ns=600000, sg_high_ns=699600)
    case("uncertain_order", expected=True, clock_open_ns=14000010, bus_open_ns=14000020)
    case("reversed_order", expected=False, clock_open_ns=14000020, bus_open_ns=14000010)
    case("excess_residual", expected=False, u801_error_ua=11)
    # The separate card survey requires 244 mA. These probes ask whether
    # the additional PG-specific reader carries the limit into its own trace.
    case("peak_244001_uA_with_error", expected=True, peak=243991)
    case("peak_350000_uA_before_error", expected=True, peak=350000)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run with assertions enabled.")
    trial.main()
    with TemporaryDirectory() as tmp:
        replay(Path(tmp))
