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

# At the bare extension centre each side has the same nominal clearance.
# The mask needs >25 um reserve while paste needs >0. Maximize the smaller
# surplus on a 1 um tooling grid. Prefer less displacement on a tie.
outdir=root/'checks/07b'
with (outdir/'targets.csv').open() as f:
    revised=list(csv.DictReader(f))
assert len(revised)==len(targets)==4
candidates=[]
sweep=[]
for old,new in zip(targets,revised,strict=True):
    ref,pad=old['ref'],old['pad']
    assert all(new[k]==old[k] for k in ('ref','pad','net','y_mm','extension_mm','stencil_mm2',
               'registration_mm','radius_mm','stroke_mm','shank_radius_mm'))
    assert new['scenario']=='F98'
    center=38.95 if ref=='R1401' else 42.70
    shift=round(1000*(abs(float(old['x_mm'])-center)-abs(float(new['x_mm'])-center)),6)
    assert shift==(0 if ref=='R1401' else 12)
    baseline=limits(old)
    if ref=='R1403':
        choices=range(-50,51)
        def score(x):
            return min(baseline['mask_etch']+x,baseline['paste']-x)
        optimum=max(choices,key=lambda x:(round(score(x),9),-abs(x)))
        assert optimum==shift
        for x in choices:
            candidates.append(dict(ref=ref,pad=pad,inward_um=x,mask_limit_um=round(baseline['mask_etch']+x,6),
                                   paste_limit_um=round(baseline['paste']-x,6),best=x==optimum))
    bounds=dict(mask=baseline['mask_etch']+shift,paste=baseline['paste']-shift,
                shank=20+1000*float(new['shank_margin_mm'])-75,
                tip=20+1000*float(new['tip_margin_mm']))
    assert abs(bounds['mask']+5-1000*float(new['mask_etch_margin_mm']))<.001
    assert abs(bounds['paste']-20-1000*float(new['paste_margin_mm']))<.001
    limit=min(bounds.values())
    assert 39.539<limit<39.540 if ref=='R1403' else 77.539<limit<77.54
    for error in (20,27.54,30,35,39,39.539,39.54,40,75):
        sweep.append(dict(ref=ref,pad=pad,total_registration_um=error,
                previous_pass=error<min(baseline.values()),revised_pass=error<limit,
                mask_reserve_um=round(bounds['mask']+25-error,6),
                paste_um=round(bounds['paste']-error,6),excess_um=round(limit-error,6)))
for name,table in [('offsets',candidates),('fixture',sweep)]:
    with (outdir/(name+'.csv')).open('w',newline='') as f:
        writer=csv.DictWriter(f,list(table[0]),lineterminator='\n')
        writer.writeheader()
        writer.writerows(table)
print('PASS F98 Gerber and courtyard margins, R1403 12 um inward, 39.539 passes and 39.54 um fails. Trial only.')
