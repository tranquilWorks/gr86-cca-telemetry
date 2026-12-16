"""Size limits for missing models. Conservative rectangular keep-outs in native coordinates."""
from access import board,root,courts,nearest,space,bounds,k,csv
import json
j=board.FindFootprintByReference('J201')
j.BuildCourtyardCaches()
courts['J201']=(j.GetLayer(),bounds(j.GetCourtyard(j.GetLayer()).BBox()))
# U201 has a concave radio keepout. Use its actual courtyard, not its
# bounding rectangle, for the nest. Other residuals are rectangular screens.
def probe_space(ref,point):
    return min((f.GetCourtyard(f.GetLayer()).Distance(point)/1e6,f.GetReference())
        for f in board.GetFootprints() if f.GetReference() in courts and
        f.GetReference()!=ref and f.GetLayer()==courts[ref][0])

parts=json.load(open(root/'parts.json'))
out=root/'checks/46c'
with open(root/'checks/fit-review.csv') as f:
    refs=[r['ref'] for r in csv.DictReader(f) if r['review']=='missing body']
assert len(refs)==31
with open(out/'envelopes.csv','w') as f:
    w=csv.writer(f)
    w.writerow('ref mpn source layer x1 y1 x2 y2 nominal_court_mm neighbor residual_after_0.15_each_mm case_height_limit_mm disposition'.split())
    for ref in refs+['U401','J201','R1401','R1403']:
        layer,box=courts[ref]
        dist,n=nearest(ref,box)
        part=parts[ref]
        w.writerow([ref,part['MPN'],part.get('Datasheet',''),board.GetLayerName(layer),*box,dist,n,round(dist-.30,5),
                    '12 + standoff' if ref=='C407' else 'pending enclosure','HOLD verify drawing and assembly' if dist>.3 else 'HOLD tolerance overlap'])
with open(out/'probes.csv','w') as f:
    w=csv.writer(f)
    w.writerow('ref pad x y radius registration land_reserve neighbor_reserve nearest'.split())
    for ref in ('R1401','R1403','J201'):
        for p in board.FindFootprintByReference(ref).Pads():
            if not p.GetNumber():continue
            x,y=[i/1e6 for i in p.GetPosition()]
            a,b,c,d=bounds(p.GetBoundingBox())
            for r in (.1,.3):
                outer=r+.10
                dist,n=probe_space(ref,p.GetPosition())
                w.writerow([ref,p.GetNumber(),x,y,r,.1,round(min(x-a,c-x,y-b,d-y)-outer,5),round(dist-outer-.15,5),n])
with open(out/'lands.csv','w') as f:
    w=csv.writer(f)
    w.writerow('ref pad x_mm y_mm mask_expansion_mm'.split())
    for ref in ('U1301','U1401'):
        for p in board.FindFootprintByReference(ref).Pads():
            if not p.GetNumber():continue
            if p.GetNumber():w.writerow([ref,p.GetNumber(),*[i/1e6 for i in p.GetPosition()],p.GetSolderMaskExpansion(k.F_Mask)/1e6])

# Fitted access, board X axis. Separate a direct end contact from a
# flat outer toe. Never assume the entire pad remains exposed after reflow.
from itertools import product
import math
with (root/'checks/882/contacts.csv').open('w') as f:
    w=csv.writer(f)
    w.writerow('ref pad surface profile radius_mm registration_mm placement_mm fillet_mm compression_mm sweep_mm required_width_mm target_x_mm target_y_mm x_reserve_mm y_reserve_mm neighbor_mm disposition'.split())
    for ref,length,width,terminal in [('R1401',1.55,.80,.10),('R1403',1.60,.80,.10)]:
        tolerance=.20 if ref=='R1403' else .10
        end=tolerance/2+.05  # worst body edge including placement
        fp=board.FindFootprintByReference(ref)
        center=fp.GetPosition().x/1e6
        for p in fp.Pads():
            if not p.GetNumber():continue
            x,y=[i/1e6 for i in p.GetPosition()]
            a,b,c,d=bounds(p.GetBoundingBox())
            sign=1 if x>center else -1
            toe=abs((c if sign>0 else a)-center)
            for (profile,r,reg),fillet,compression in product(
                    [('standard',.10,.10),('fine',.04,.03)],[.05,.15],[.30,.70]):
                # 2 degree tilt, drawing-specific length/width, ±0.05 placement.
                sweep=compression*math.tan(math.radians(2))
                outer=r+reg+sweep
                # Intersection of end metallization over placement + length.
                top=length/2
                for face,left,right,half in [
                    ('top',top+end-terminal,top-end,(width-tolerance)/2-.05),
                    ('flat toe',top+end+fillet,toe,min(y-b,d-y))]:
                    target=center+sign*(left+right)/2
                    tx=k.VECTOR2I(round(target*1e6),round(y*1e6))
                    clearance,_=probe_space(ref,tx)
                    margins=[(right-left)/2-outer,half-outer,clearance-.15-outer]
                    w.writerow([ref,p.GetNumber(),face,profile,r,reg,.05,fillet,compression,
                        *[round(v,6) for v in (sweep,2*outer,target,y,*margins)],
                        'trial only' if min(margins)>0 else 'reject screen'])

with (root/'checks/82e/keepouts.csv').open('w') as f:
    w=csv.writer(f)
    w.writerow('ref pad x_mm y_mm distance_mm neighbor old_dist_mm trial_dist_mm'.split())
    for ref,span in [('R1401',1.425),('R1403',1.55)]:
        fp=board.FindFootprintByReference(ref)
        for p in fp.Pads():
            if not p.GetNumber():continue
            x,y=[i/1e6 for i in p.GetPosition()]
            mid=fp.GetPosition().x/1e6
            target=round(mid+math.copysign(span,x-mid),3)
            dist,n=probe_space(ref,k.VECTOR2I(round(target*1e6),round(y*1e6)))
            def at(delta):
                tx=mid+math.copysign(delta,x-mid)
                return probe_space(ref,k.VECTOR2I(round(tx*1e6),round(y*1e6)))[0]
            w.writerow([ref,p.GetNumber(),target,y,dist,n,
                        at(1.325 if ref=='R1401' else 1.375),at(1.325 if ref=='R1401' else 1.4)])

# Re-evaluate the shifted probe positions against actual courtyards.
with (root/'checks/07b/keepouts.csv').open('w') as f:
    w=csv.writer(f)
    w.writerow('ref pad x_mm y_mm distance_mm neighbor old_dist_mm trial_dist_mm'.split())
    for ref,span in [('R1401',1.425),('R1403',1.538)]:
        fp=board.FindFootprintByReference(ref)
        for p in fp.Pads():
            if not p.GetNumber():continue
            x,y=[i/1e6 for i in p.GetPosition()]
            mid=fp.GetPosition().x/1e6
            target=round(mid+math.copysign(span,x-mid),3)
            dist,n=probe_space(ref,k.VECTOR2I(round(target*1e6),round(y*1e6)))
            def at(delta):
                tx=mid+math.copysign(delta,x-mid)
                return probe_space(ref,k.VECTOR2I(round(tx*1e6),round(y*1e6)))[0]
            w.writerow([ref,p.GetNumber(),target,y,dist,n,
                        at(1.325 if ref=='R1401' else 1.375),at(1.325 if ref=='R1401' else 1.4)])
