"""F96 sensitivity to total tip-to-land registration. Millimetres in, micrometres out."""
import csv
import math
from pathlib import Path

root = Path(__file__).resolve().parents[1]
with (root/'checks/82e/targets.csv').open() as f:
    targets = list(csv.DictReader(f))

def limits(row):
    # Use the existing tip, fillet, shank and neighbor model. Recalculate
    # the active (mask and paste) constraints without rounding up a limit.
    reg = 1000 * float(row['registration_mm'])
    half = 500 * float(row['extension_mm'])
    reach = 1000 * (float(row['radius_mm']) + float(row['stroke_mm']) * math.tan(math.radians(2)))
    edge = half - 50 - reach
    for name in ('mask_etch_margin_mm','paste_margin_mm'):
        assert abs(edge-reg-1000*float(row[name])) < .001
    return dict(mask_etch=edge-25, paste=edge,
                shank=reg+1000*float(row['shank_margin_mm'])-75,
                tip=reg+1000*float(row['tip_margin_mm']))

assert {(r['ref'],r['pad']) for r in targets} == {(r,p) for r in ('R1401','R1403') for p in ('1','2')}
report=[]
for row in targets:
    bounds=limits(row)
    active=min(bounds,key=bounds.get)
    limit=bounds[active]
    nominal=1000*float(row['registration_mm'])
    assert active=='mask_etch' and nominal<limit
    if row['ref']=='R1403':
        assert 27.539 < limit < 27.540  # do not round the limit up for acceptance
    for error in sorted({nominal,25,27,27.54,28,75}):
        report.append(dict(ref=row['ref'],pad=row['pad'],active_limit=active,
                           total_registration_um=error,exclusive_limit_um=round(limit,6),
                           excess_um=round(limit-error,6),
                           within_model=all(error<x for x in bounds.values())))
with (root/'checks/631/fixture.csv').open('w',newline='') as f:
    out=csv.DictWriter(f,fieldnames=report[0],lineterminator='\n')
    out.writeheader()
    out.writerows(report)
print('PASS F96 registration sensitivity on four targets. R1403 clears 27 um and fails 27.54 um. Tooling on hold.')
