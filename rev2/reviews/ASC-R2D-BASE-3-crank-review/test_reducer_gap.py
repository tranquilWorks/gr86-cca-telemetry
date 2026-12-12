"""Run with: python3 test_reducer_gap.py /path/to/unpacked/H2-service-station

Check only FA24's trace reducer. Synthetic channel substitutions below
exercise the analyzer independently of physical power or reset behavior.
Exit 1 when the supplied reducer overlooks the 3V3 dropout.
"""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(sys.argv[1]).resolve() / "tools"))
from test_input_capture import InputCapture
from input_capture import reduce_trace

fixture = InputCapture()
fixture.setUp()
spec, rows = fixture.spec, fixture.rows
for r in rows:
    t = r["time_s"]
    battery = 7.84 if .011 <= t < .091 else 13.5
    enabled = r["u121_en_V"] > 1.45
    amps = (.90 if battery < 10 else .50) if enabled else .004
    fuse_in = battery - .25 * amps
    fuse_out = fuse_in - .078 * amps
    diode = fuse_out - (.75 if enabled else .50)
    protected = diode - .25 * amps
    vin = protected - .038 * amps
    out = .90 * vin if enabled else .06
    r.update(battery_plus_V=battery - .075 * amps, battery_return_V=-.075 * amps,
             input_A=amps, fuse_in_V=fuse_in, fuse_out_V=fuse_out, diode_out_V=diode,
             q101_out_V=protected, u101_gate_V=protected + 11, u101_uv_V=.087 * diode,
             u123_sense_V=(vin + .12 * out) / 19.12, u123_out_V=out, u121_vin_V=vin,
             u121_en_V=out / 2, rail3v3_V=3.3 if enabled else 0.)

control = reduce_trace(rows, spec)
print(f"Baseline accepted, hold {control['hold_battery_V']:.3f} V, recovery 5.00 V / 3.30 V")
for channel, fault in (("tp122_V", 4.65), ("rail3v3_V", 1.90)):
    altered = [dict(r) for r in rows]
    for row in altered:
        if .122 <= row["time_s"] < .135:
            row[channel] = fault
    try:
        result = reduce_trace(altered, spec)
    except ValueError as error:
        print(f"{channel} rejected at {fault:.2f} V: {error}")
    else:
        print(f"{channel} accepted at {fault:.2f} V, identical report = {result == control}")
        sys.exit(1)
