"""Replay BASE-2 near the enable boundary from the extracted verification directory."""

import csv
from functools import partial
import os
from pathlib import Path
import sys


def cases():
    # Row 2 is the first data row of issued/uvlo.csv. Only the held load
    # changes for the 0.85 A runs. The initial step remains the issued one.
    for floor in (7.735, 7.740, 7.745):
        steps = (5, 2.5, 1.25, 0.625) if floor == 7.740 else (2.5,)
        for ramp in (0, 1, 10):
            for step in steps:
                yield 1.45, 1.44, 0.0, 8, floor, ramp, 0.99, step
    for floor in (7.736, 7.737, 7.738):
        yield 1.45, 1.44, 0.0, 8, floor, 0, 0.85, 2.5
    for floor in (7.80, 7.84, 7.87):
        steps = (5, 2.5, 1.25, 0.625) if floor == 7.84 else (2.5,)
        for step in steps:
            yield 1.50, 1.40, 0.25, 8, floor, 0, 0.99, step
    for floor in (7.80, 7.83, 7.835, 7.84, 7.85, 7.87, 8.00):
        for ramp in (0, 1):
            for load in (0.85, 0.99):
                yield 1.50, 1.40, 0.25, 13.5, floor, ramp, load, 2.5


def main():
    root = Path.cwd()
    sys.path.insert(0, str(root / "tools"))
    os.environ["ISSUED_CASES"] = str(root / "issued")
    # The submitted module initializes from its CLI arguments at import.
    sys.argv = ["edge_dips.py", "board", str(root / "dip-regulator"), "unused.csv"]
    import edge_dips

    original = edge_dips.arguments
    writer = None
    for rise, fall, path, start, floor, ramp, load, step in cases():
        edge_dips.uv[0].update(en_rise=rise, en_fall=fall, shunt_offset_V=0.0)
        edge_dips.arguments = partial(original, path_ohm=path)
        result = edge_dips.run((0, start, floor, ramp, load, "hot"), timestep=step)
        row = {"en_rise_V": rise, "en_fall_V": fall, "added_series_ohm": path, **result}
        if writer is None:
            writer = csv.DictWriter(sys.stdout, fieldnames=row, lineterminator="\n")
            writer.writeheader()
        writer.writerow(row)
        sys.stdout.flush()


if __name__ == "__main__":
    main()
