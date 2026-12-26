"""Independent reading of the parent's numerical trace. No instrument claims."""
import csv
from decimal import Decimal
from fractions import Fraction
from hashlib import sha256
from io import StringIO
from pathlib import Path
import sys

from envelopes import Rise, falling, require

HERE = Path(__file__).resolve().parent
REFERENCE = HERE.parent/"clock-trace-HOLD.csv"
PIN = "342038c3add1cde274b012af010388a2ec377bf24feb3a9949203427cd6452cb"
CARD = 3_410_000_000   # nV. Stationary supply in this model only.


def read_trace(path):
    raw = path.read_bytes()
    require(sha256(raw).hexdigest() == PIN, "changed clock simulation")
    r = csv.DictReader(StringIO(raw.decode("ascii")), strict=True)
    assert r.fieldnames == ["relative_ns", "host_V", "switch_V", "socket_V", "plus_47_V", "plus_100_V"]
    wave = []
    for i, row in enumerate(r):
        t = Decimal(row["relative_ns"])*1000
        y = Decimal(row["socket_V"])*10**9
        assert t == 10*i-4000 and y == int(y)
        wave.append((int(t), int(y)))
    assert len(wave) == 5001
    return wave


def exposures(wave):
    # Preserve sample order. The applied time challenge is a common origin
    # shift on the model grid, not independent jitter on neighboring points.
    for name,a,b in (("handoff",-250,46000), ("gap",0,30000), ("late",5000,30000),
                     ("clamp",30000,46000)):
        for error, alignment in ((0,0), (20000000,100)):
            result = Rise()
            for t, y in wave:
                if t-alignment >= a and t+alignment <= b:
                    result.push(t, y, CARD, error, error)
            first, last, threshold = result.pair
            amount = Fraction(*result.best)*CARD
            # Keep an exact rational result, even when the error signs on
            # supply measurements make the witness a nonterminating decimal.
            yield dict(window=name, error_nV=error, alignment_ps=alignment,
                       low_ps=first, high_ps=last, ratio=str(Fraction(*threshold)),
                       guarded_rise_nV=str(amount), lower_uV=int(amount//1000),
                       disposition="SIMULATION HOLD")


def phase_grid(wave):
    values = [y for t,y in wave if 0 <= t <= 30000]
    assert all(CARD < 4*y and 8*y < 5*CARD for y in values)
    # For a differentiable curve with an M-Lipschitz derivative, each
    # central second difference is bounded by M h². Even opposing ±1 nV
    # errors on the parent export require this necessary minimum. It is
    # never an upper certificate. At coarser spacings larger bounds make
    # a monotonicity certificate harder, not easier.
    m_floor = (max(abs(a-2*b+c) for a,b,c in zip(values,values[1:],values[2:]))-4)*10000
    for step in (10, 50, 100, 200, 250, 500, 1000, 1200, 1250, 1500, 2000, 2500):
        stride = step//10
        counts = []
        monotone = rejected = 0
        for first in range(stride):
            q = values[first::stride]
            counts.append(sum(a < 1_790_000_000 <= b for a,b in zip(q,q[1:])))
            if all(a>b for a,b in zip(q,q[1:])):
                monotone += 1
                rejected += any(not falling(a,b,CARD,CARD,1,0,m_floor*step**2,0)[2]
                                for a,b in zip(q,q[1:]))
        assert monotone == rejected
        yield dict(grid_ps=step, offsets=stride, threshold_uV=1790000,
                   min_rises=min(counts), max_rises=max(counts), missed_all=counts.count(0),
                   strictly_falling=monotone, excluded_with_floor=rejected,
                   necessary_curvature_nV_ns2=m_floor,
                   disposition="SIMULATION HOLD")


def table(rows):
    text = StringIO()
    writer = csv.DictWriter(text, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return text.getvalue().encode()


def replay(path=REFERENCE):
    data = read_trace(path)
    events = list(exposures(data))
    aliases = list(phase_grid(data))
    assert events[3]["lower_uV"] >= 251000 and events[7]["lower_uV"] >= 301800
    assert aliases[0]["min_rises"] == aliases[4]["min_rises"] == 24
    assert aliases[8]["missed_all"] == 82 and aliases[-1]["missed_all"] == 168
    assert aliases[8]["strictly_falling"] == 11 and aliases[-1]["strictly_falling"] == 40
    for name, values in (("rises", events), ("alias", aliases)):
        require(table(values) == (HERE/(name+"-HOLD.csv")).read_bytes(), "simulation replay")
    return data


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 1:
        raise SystemExit("Run alias.py with no flags and no optimization")
    replay()
    print("HOLD. 24 in-band rises through 1.79 V. A 1.25 ns grid misses every rise at 82/125 offsets.")
