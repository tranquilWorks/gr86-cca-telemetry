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
            if p.GetNumber():w.writerow([ref,p.GetNumber(),*[i/1e6 for i in p.GetPosition()],p.GetSolderMaskExpansion(k.F_Mask)/1e6])
