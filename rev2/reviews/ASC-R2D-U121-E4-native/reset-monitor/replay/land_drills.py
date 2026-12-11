"""Locate through vias whose drilled hole overlaps a surface-mount land in the native PCB."""
import argparse
import csv
import json
from pathlib import Path
from shapely import Point,STRtree
from grid_route import area

def run(a):
    d=json.loads(a.geometry.read_text())
    pads=json.loads(a.pads.read_text())
    lookup={p[1]:f'{ref}.{p[0]}' for ref,part in pads.items() for p in part['pads']}
    plated={(n,tuple(at)) for n,at,r,pth in d['holes'] if pth}
    drills={(n,tuple(at)):r for n,at,r,pth in d['holes'] if not pth}
    plated_ids={u for n,ls,k,r,raw,u in d['metal'] if k=='pad' and any(layer in (1,2) for layer in ls)}
    surfaces=[(area(raw),n,u,ls[0]) for n,ls,k,r,raw,u in d['metal'] if k=='pad' and u in lookup and u not in plated_ids and ls[0] in (0,3)]
    tree=STRtree([s[0] for s in surfaces]);rows=[]
    for net,ls,k,rad,raw,u in d['metal']:
        if k!='via':continue
        pos=tuple(raw[0]);bore=drills[(net,pos)];site=Point(pos)
        for idx in tree.query(site.buffer(rad+.002)):
            land,n,p,side=surfaces[idx]
            if land.distance(site)>=bore or (n,pos) in plated:continue
            if net!=n:raise ValueError('drill crosses foreign copper '+lookup[p])
            rows.append(dict(pin=lookup[p],net=net,layer=('F.Cu' if side==0 else 'B.Cu'),x_mm=pos[0],y_mm=pos[1],via_mm=2*rad,drill_mm=2*bore,center_on_land=land.covers(site),uuid=u))
    rows.sort(key=lambda r:(r['pin'],r['x_mm'],r['y_mm']))
    with a.output.open('w') as out:
        w=csv.DictWriter(out,fieldnames='pin net layer x_mm y_mm via_mm drill_mm center_on_land uuid'.split(),lineterminator='\n')
        w.writeheader();w.writerows(rows)
    print(len(rows),'native drill-to-land contacts')
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('geometry','pads','output'):p.add_argument(n,type=Path)
    run(p.parse_args())
