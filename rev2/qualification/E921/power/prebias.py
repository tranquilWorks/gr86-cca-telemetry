"""Would charging SENSOR_REG before converter release prevent the startup pulse?"""

from concurrent.futures import ThreadPoolExecutor
import csv
import io
import os
from pathlib import Path
import sys
import tempfile
import numpy as np

import launch as L


def exercise(work, item):
    demand, v, inlet, die, end = item
    tag = f"{demand}{round(v * 1000)}"
    base = L.drive.Setup(
        start=v,
        initial_fb=v * 1014.3 / 6364.3,
        end=end,
        inlet=inlet,
        die=die,
        launch=demand,
    )
    data = L.run((tag, base, False), work)
    out = {
        k: data[k]
        for k in ("start", "die_pF", "inlet", "initial_V", "status", "aborted_at_us")
    }
    out.update(history=demand, duration_us=end)
    if data["status"] == "HOLD":
        # Challenge the charge with a separate direct sum across every
        # full rising-to-rising interval on the internal clock. Ignore
        # initial condition currents before the clocks have started.
        trace = L.decode(work / tag)
        t = trace["time"]
        y = trace["v(xreg.clk)"]
        at = np.flatnonzero((y[:-1] < 0.5) & (y[1:] >= 0.5))
        edges = t[at] + (0.5 - y[at]) * (t[at + 1] - t[at]) / (y[at + 1] - y[at])

        def ma(a, b):
            x = np.r_[a, t[(t > a) & (t < b)], b]
            i = np.interp(x, t, trace["i(vmon)"])
            return 500 * np.dot(i[1:] + i[:-1], np.diff(x)) / (b - a)

        peak, first = max((ma(a, b), a) for a, b in zip(edges, edges[1:]))
        assert abs(peak - data["cycle_mA"]) < 0.01 and first > 0.0
        out.update(worst_cycle_us=1e6 * first)
        for key in (
            "initial_out_mV",
            "cycle_mA",
            "terminal_mA",
            "sliding_nC",
            "at_us",
            "cycle_spare_mA",
            "sliding_spare_nC",
            "bypass_error_nC",
        ):
            out[key] = data[key]
    return out


def main():
    L.drive.validate()
    jobs = [
        (d, v, i, 100.0, e)
        for v in [3.7, 4.2, 4.6, 4.84, 5.0]
        for d, i, e in [("normal", "hot", 110.0), ("light", "fine", 102.0)]
    ]
    jobs.extend(("silent", v, "hot", 0.0, 102.0) for v in [4.2, 4.84])
    with (
        tempfile.TemporaryDirectory() as tmp,
        ThreadPoolExecutor(max_workers=int(os.getenv("GR86_THREADS", "4"))) as ex,
    ):
        rows = list(ex.map(lambda c: exercise(Path(tmp), c), jobs))
    buf = io.StringIO()
    writer = csv.DictWriter(buf, list(max(rows, key=len)), lineterminator="\n")
    writer.writeheader()
    for row in rows:
        writer.writerow(
            {k: format(v, ".9g") if isinstance(v, float) else v for k, v in row.items()}
        )
        print(
            row["start"],
            row["status"],
            *(
                round(row[k], 3) if k in row else "NA"
                for k in ("cycle_mA", "sliding_nC")
            ),
        )
    f = Path(__file__).with_name("prebias-HOLD.csv")
    if sys.argv[1:] == ["--write"]:
        f.write_text(buf.getvalue())
    assert f.read_text() == buf.getvalue()


if __name__ == "__main__":
    if (
        not __debug__
        or sys.argv[1:] not in ([], ["--write"])
        or os.getenv("GR86_PULSES")
    ):
        raise SystemExit("Run with assertions and a separate pulse workspace")
    main()
