"""From rev2/qualification/E919 at 7459032, run python3 -B /path/to/registration_repro.py.
Exercise only the inspector's read-only I05 archive path with its own synthetic
fixtures, temporary station and trial records. A successful replay shows the
historical behavior and grants no authority to program, assemble or release.
"""
from pathlib import Path
import sqlite3
import sys
import tempfile


def main():
    if not __debug__:
        raise SystemExit("Enable Python assertions")
    sys.dont_write_bytecode = True
    e = Path.cwd()
    sys.path[:0] = [str(e / folder) for folder in
                    ("images", "operator", "../E9/bench", "../E9/station", "tools")]
    import dry_unit
    import sequence
    from flash_check import PROFILES

    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        dry_unit.synthetic_station()
        store = Path(dry_unit.mock.name)
        meta = dict(unit="02:22:33:44:55:66", lot="simulation", serial="TEST",
                    utc_date="2025-01-01", logger_sha=PROFILES["logger"][3],
                    display_sha=PROFILES["display"][3])
        before = dict(acquisition_id="1"*32, captured_utc="2025-01-01T01:01:01.000000Z")
        row = dict(acquisition_id="2"*32, captured_utc="2025-01-01T01:06:01.000000Z")
        station = dict(started_utc="2025-01-01T01:03:01.000000Z",
                       finished_utc="2025-01-01T01:05:01.000000Z",
                       open_after_shutdown=True, outputs_off=True, before_boot=1,
                       after_boot=2, version=5, unit=meta["unit"], serial=meta["serial"],
                       equipment=dict(firmware_sha256=meta["logger_sha"]))
        dry_unit.blank(folder, meta, before, row, station)

        def inspect():
            return sequence.provision(meta, before, row, folder / "provision", station)

        # The shipped synthetic ledger lacks an owners table. Add a complete
        # synthetic index for the control, then withhold the display entry.
        display = dry_unit.display_mac(meta)
        with sqlite3.connect(store / "ledger.sqlite3") as db:
            rid, = db.execute("SELECT run FROM runs").fetchone()
            db.execute("CREATE TABLE owners(name TEXT PRIMARY KEY,run TEXT)")
            db.executemany("INSERT INTO owners VALUES(?,?)",
                           [(name, rid) for name in ("serial:test", "mac:"+meta["unit"], "mac:"+display)])
            db.commit()
            assert inspect() == display
            db.execute("DELETE FROM owners WHERE name=?", ("mac:"+display,))
            db.commit()
            assert inspect() == display
            print("I05 archive review accepted with complete index and with display owner missing")
        dry_unit.mock.cleanup()


if __name__ == "__main__":
    main()
