"""Connect isolated grounded pads to the verified ground network using real filled copper as endpoints."""
import argparse
import json
from pathlib import Path
import shapely
from pad_route import solve

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for key in ('geometry','surfaces','library','out'):p.add_argument(key,type=Path)
    p.add_argument('--pitch',type=float,default=.047)
    p.add_argument('--margin',type=float,default=15)
    p.add_argument('--width',type=float,default=.16)
    p.add_argument('--floating-faces',action='store_true',help='Include detached ground copper reported by native DRC even when it has no component pads')
    a=p.parse_args();parts=json.loads(a.surfaces.read_text());d=json.loads(a.geometry.read_text())
    main=parts[0]
    def decode(v):return [(l,shapely.from_wkb(bytes.fromhex(raw))) for l,raw in v['faces']]
    destination=decode(main);a.out.mkdir(parents=True,exist_ok=True)
    for i,part in enumerate(parts[1:],1):
        if not part['pads'] and not a.floating_faces:continue
        x,y,X,Y=part['bounds'];c=[(x+X)/2,(y+Y)/2,[],'ground',None,[]]
        route=solve(d,['GND',c,c],a.pitch,a.width,a.margin,a.library,[decode(part),destination])
        if route:(a.out/f'{i:02}.json').write_text(json.dumps({'routed':[['GND',route]]},separators=(',',':')))
        print(part['pads'],len(route),flush=True)
