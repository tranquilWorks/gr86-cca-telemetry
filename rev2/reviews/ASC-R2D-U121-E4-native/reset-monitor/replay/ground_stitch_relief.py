"""Select real through-ground stitches and identify existing signal tracks displaced by their lands."""
import argparse,json
from pathlib import Path
from shapely import Point,LineString,STRtree,union_all,from_wkb
from grid_route import area
def build(a):
    d=json.loads(a.geometry.read_text());faces=json.loads(a.faces.read_text());a.out.mkdir(exist_ok=True,parents=True)
    copper=[];ids=[];mandatory=set();original=d['metal']
    for n,ls,k,r,co,u in original:
        if n=='GND':continue
        sh=area(co) if k=='pad' else Point(co[0]).buffer(r) if k=='via' else LineString(co).buffer(r)
        clearance=max(.15,d['net_clearance_mm'].get(n,0),r if k=='pad' else 0)
        copper.append(sh.buffer(.3+clearance+.012));ids.append((n,k,u))
        if k=='pad' or (k=='line' and r>.16) or n in ('5V_HO','5V_BST','5V_LO','5V_LO_GATE','5V_SW','5V_VCC','5V_LS_SENSE','5V_VIN_BLOCKED'):mandatory.add(u)
    for j,(n,co,r,pth) in enumerate(d['holes']):
        u='hole'+str(j);copper.append(Point(co).buffer(r+.15+(.30 if pth else .25)+.01));ids.append((n,'hole',u));mandatory.add(u)
    tree=STRtree(copper)
    main=union_all([from_wkb(bytes.fromhex(w)) for _,w in faces[0]['faces']])
    keep=union_all([area(polys).buffer(.31) for _,nt,nv,polys in d['rules'] if nt or nv])
    for j,f in enumerate(faces[1:],1):
        if not f['pads']:continue
        surface=union_all([from_wkb(bytes.fromhex(w)) for _,w in f['faces']])
        # A solid via land can bridge a small gap after zone refill. Check both connections natively.
        region=surface.buffer(.1).intersection(main.buffer(.1)).difference(keep);x,y,X,Y=surface.bounds
        options={}
        for i in range(int((X-x)/.05)+1):
            for h in range(int((Y-y)/.05)+1):
                pt=Point(x+i*.05,y+h*.05)
                if not region.contains(pt):continue
                hits=[ids[k] for k in tree.query(pt,predicate='intersects')];cuts=tuple(sorted(set(hits)))
                if any(u in mandatory for _,_,u in cuts):continue
                score=(sum(3 if k=='via' else 1 for _,k,_ in cuts),-min(main.boundary.distance(pt),surface.boundary.distance(pt)))
                if cuts not in options or options[cuts][0]>score:options[cuts]=(score,pt)
        rs=[]
        for i,(c,(score,pt)) in enumerate(sorted(options.items(),key=lambda v:v[1][0])[:16]):
            xy=list(pt.coords[0]);q=dict(cuts=c,routed=[['GND',[[-1,xy,xy,.6]]]],score=score)
            (a.out/f'island-{j}-{i}.json').write_text(json.dumps(q));rs.append([list(c),xy])
        print(j,rs[:3],flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('geometry','faces','out'):p.add_argument(n,type=Path)
    build(p.parse_args())
