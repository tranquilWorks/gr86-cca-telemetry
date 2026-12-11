"""Create single-pad fault fixtures by removing only native copper touching the selected pad."""
import argparse
import json
from pathlib import Path
from shapely import LineString, Point
from grid_route import area
def run(geometry,pads,out):
    board=json.loads(geometry.read_text())
    parts=json.loads(pads.read_text())
    out.mkdir(exist_ok=True,parents=True)
    for ref,pin in [('U129','1'),('U129','4'),('U125','3'),('U126','8'),('C186','1')]:
        part=parts[ref];desc=next(x for x in part['pads'] if x[0]==pin);uid=desc[1];net=desc[2];layer=part['layer']
        target=area(next(v[4] for v in board['metal'] if v[-1]==uid and v[1]==[layer]))
        cuts=[]
        for n,layers,kind,r,coords,other in board['metal']:
            if n!=net or layer not in layers or kind=='pad':continue
            shape=Point(coords[0]) if kind=='via' else LineString(coords)
            if shape.distance(target)<=r+.00001:cuts.append([n,kind,other])
        assert cuts,desc
        (out/(ref+'-'+pin+'.json')).write_text(json.dumps(dict(ref=ref,pin=pin,pad_uuid=uid,net=net,cuts=cuts,routed=[]),indent=2)+'\n')
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('geometry','pads','out'):p.add_argument(n,type=Path)
    run(**vars(p.parse_args()))
