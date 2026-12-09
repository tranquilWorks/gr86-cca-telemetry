"""Reduce a synchronous, settled-operation FA26/FA29 scope export. All times are seconds and voltages volts."""
import argparse
import csv
import json
import math
from pathlib import Path

COLUMNS = ("time_s", "tp122_V", "tp505_V", "remote_B_minus_A_V")


def analyze(stream):
    reader=csv.DictReader(stream)
    if tuple(reader.fieldnames or ()) != COLUMNS:
        raise ValueError("Expected columns " + ", ".join(COLUMNS))
    points=[]
    for row in reader:
        if None in row or any(row.get(k) in (None,"") for k in COLUMNS):
            raise ValueError("Incomplete sample")
        values=[float(row[k]) for k in COLUMNS]
        if not all(math.isfinite(v) for v in values) or points and values[0] <= points[-1][0]:
            raise ValueError("Require finite simultaneous samples with strictly increasing time")
        points.append(values)
    if len(points)<2:
        raise ValueError("At least two simultaneous samples are required")
    result={}
    for col,lo,hi in ((1,4.90,5.10),(2,4.90,5.10),(3,4.75,5.25)):
        voltages=[row[col] for row in points]
        # Crossings are estimated by straight-line interpolation between successive samples.
        duration=0.
        for first,last in zip(points,points[1:]):
            v0,v1=first[col],last[col]
            low,high=sorted((v0,v1))
            if low==high:
                outside=float(low<lo or low>hi)
            else:
                inside=max(0.,min(hi,high)-max(lo,low))/(high-low)
                outside=1.-inside
            duration+=(last[0]-first[0])*outside
        result[COLUMNS[col]]=dict(window_V=[lo,hi],minimum_V=min(voltages),maximum_V=max(voltages),
                                  samples_outside=sum(v<lo or v>hi for v in voltages),
                                  estimated_seconds_outside=duration)
    return dict(samples=len(points),span_s=points[-1][0]-points[0][0],
                max_sample_interval_s=max(b[0]-a[0] for a,b in zip(points,points[1:])),
                largest_board_to_sensor_drop_V=max(p[2]-p[3] for p in points),channels=result)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scope_csv",type=Path)
    args=parser.parse_args()
    with args.scope_csv.open() as stream:
        print(json.dumps(analyze(stream),indent=2,allow_nan=False))
