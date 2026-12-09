"""Score both sides of every active operating interval, including the opposite edge."""
import math

INTERVALS=("load","settled","unload")
def inside(low,high,outside_us):
    return (all(math.isfinite(v) for v in (low,high,outside_us)) and
            4.90<=low<=high<=5.10 and outside_us==0.)

def passes_normal(rows):
    return (tuple(row["interval"] for row in rows)==INTERVALS and
            all(inside(row["min_V"],row["max_V"],row["outside_us"]) for row in rows))

