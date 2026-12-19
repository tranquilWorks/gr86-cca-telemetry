"""Check the archived E9.15 simulation evidence offline without running the solver."""
import csv
from decimal import Decimal
from hashlib import sha256
from io import StringIO
from itertools import groupby
from pathlib import Path
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
DIGEST = "26a7d572c9abbe8cf1d3cdf6cb724a6b5013ec41789ced9ff2848ebdf5b398bb"


def check(ok, detail):
    if not ok:
        raise ValueError(detail)


def recount(tag, data, summary):
    pg, guard = (Decimal(summary[k]) for k in ("PG5_us", "guard_us"))
    short, periods, after_guard, after_pg = [], [], [], 0
    last = None
    for row in csv.DictReader(StringIO(data)):
        start, end = (Decimal(row[k]) for k in ("start_us", "next_start_us"))
        check(24000 < start < end < 29000 and last in (None, start), (tag, start))
        last = end
        ns = (end - start) * 1000
        check(abs(ns - Decimal(row["period_ns"])) < Decimal("0.0002"), (tag, ns))
        periods.append(ns)
        short.append(ns < 1000)
        if ns < 1000:
            after_pg += start > pg
            if start > guard:
                after_guard.append((ns, end))
    longest = max((len(list(g)) for k, g in groupby(short) if k), default=0)
    result = dict(intervals=len(periods), sub_1us=sum(short), longest_run=longest,
                  sub_1us_after_PG5=after_pg, sub_1us_after_guard=len(after_guard),
                  min_ns=min(periods), min_ns_after_guard=min(after_guard)[0],
                  last_sub_1us_end_us_from_guard=after_guard[-1][1] - guard)
    for key, value in result.items():
        check(Decimal(summary[key]) == value, (tag, key, value, summary[key]))
    print(tag, "intervals", len(periods), "below 1 us", sum(short),
          "after PG5", after_pg, "after guard", len(after_guard), "longest run", longest)


def main():
    path = HERE / "switching-HOLD.zip"
    check(sha256(path.read_bytes()).hexdigest() == DIGEST, "Archive digest mismatch")
    with ZipFile(path) as z:
        manifest = z.read("SHA256SUMS").decode().splitlines()
        check(len(z.namelist()) == len(set(z.namelist())) == len(manifest) + 1 == 10,
              "Unexpected archive members")
        for line in manifest:
            digest, name = line.split(maxsplit=1)
            check(sha256(z.read(name)).hexdigest() == digest, name)
        summary = (HERE / "switching-summary-HOLD.csv").read_text()
        check(summary.splitlines() == z.read("summary.csv").decode().splitlines(), "Summary drift")
        rows = list(csv.DictReader(StringIO(summary)))
        check(len(rows) == len({r["case"] for r in rows}) == 4, "Expected four sensitivities")
        for row in rows:
            tag = row["case"]
            recount(tag, z.read(tag + ".csv").decode(), row)
    print("PASS archived simulation recount only. Both lots remain on HOLD.")


if __name__ == "__main__":
    main()
