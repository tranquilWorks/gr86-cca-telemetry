"""Map connected ground copper on all four layers before choosing locations for return stitches."""
import argparse,json
from pathlib import Path
from collections import defaultdict
from shapely import Point, LineString, Polygon, union_all, STRtree, make_valid
from grid_route import area
def run(a):
    d=json.loads(a.geometry.read_text());zs=json.loads(a.zones.read_text())
    layer_shapes=[[] for _ in range(4)];through={};labels=[]
    for layer,name,polys in zs:
        for outer,holes in polys:
            if len(outer)>2:layer_shapes[layer].append(make_valid(Polygon(outer,holes)))
    for net,ls,k,r,raw,u in d['metal']:
        if net!='GND':continue
        if k=='pad':
            shape=area(raw);q=shape.representative_point();labels.append([u,ls[0],q])
            if u in through:through[u][1].update(ls)
            else:through[u]=[q,set(ls)]
        elif k=='via':
            q=Point(raw[0]);shape=q.buffer(r,quad_segs=16);through[u]=[q,set(ls)]
        else:shape=LineString(raw).buffer(r,quad_segs=10)
        for layer in ls:layer_shapes[layer].append(shape)
    geoms=[];layer=[];parents=[]
    for l,shapes in enumerate(layer_shapes):
        whole=union_all(shapes)
        for s in getattr(whole,'geoms',[whole]):
            if s.geom_type=='Polygon':layer.append(l);parents.append(len(geoms));geoms.append(s)
    tree=STRtree(geoms)
    def root(i):
        while parents[i]!=i:parents[i]=parents[parents[i]];i=parents[i]
        return i
    for pt,layers in through.values():
        if len(layers)<2:continue
        hits=[i for i in tree.query(pt,predicate='intersects') if layer[i] in layers]
        if hits:
            for i in hits[1:]:parents[root(i)]=root(hits[0])
    sets=defaultdict(list)
    for i in range(len(geoms)):sets[root(i)].append(i)
    tagged=defaultdict(list)
    for uid,side,q in labels:
        for i in tree.query(q,predicate='intersects'):
            if layer[i]==side:tagged[root(i)].append(uid)
    records=[]
    for g,items in sorted(sets.items(),key=lambda t:-sum(geoms[i].area for i in t[1])):
        q=union_all([geoms[i] for i in items])
        records.append({'id':int(g),'area_mm2':sum(geoms[i].area for i in items),'layers':sorted({layer[i] for i in items}),'bounds':q.bounds,'pads':sorted(set(tagged[g]))})
    if getattr(a,'surfaces',None):
        faces=[{'pads':r['pads'],'bounds':r['bounds'],'faces':[[layer[i],geoms[i].wkb_hex] for i in sets[r['id']]]} for r in records]
        a.surfaces.write_text(json.dumps(faces,separators=(',',':')))
    if a.routes:
        import math
        from types import SimpleNamespace
        from grid_route import main as route
        main_id=records[0]['id'];target={l:union_all([geoms[i] for i in sets[main_id] if layer[i]==l]) for l in range(4)}
        links=[]
        for item in records[1:]:
            if not item['pads']:continue
            starts=[];goals=[];x0,y0,x1,y1=item['bounds'];cx=(x0+x1)/2;cy=(y0+y1)/2
            for i in sets[item['id']]:
                shape=geoms[i].buffer(-.095);x0,y0,x1,y1=geoms[i].bounds
                for ix in range(math.floor(x0/.22),math.ceil(x1/.22)+1):
                    for iy in range(math.floor(y0/.22),math.ceil(y1/.22)+1):
                        x=ix*.22;y=iy*.22
                        if shape.contains(Point(x,y)):starts.append([x,y,[layer[i]],'isolated ground',item['pads'][0]])
            for l in range(4):
                for ix in range(-12,13):
                    for iy in range(-12,13):
                        x=cx+ix*.42;y=cy+iy*.42
                        if target[l].contains(Point(x,y).buffer(.14)):goals.append([x,y,[l],'main ground','solid-'+str(l)])
            if not starts or not goals:continue
            near=min(goals,key=lambda v:math.dist(v[:2],[cx,cy]))
            links.append(['GND',[*starts[0],starts],[*near,goals]])
        tmp={**d,'links':links,'classes':{**d['classes'],'GND':'LOGIC'}}
        if a.link_geometry:a.link_geometry.write_text(json.dumps(tmp,separators=(',',':')))
        # These are supervisor and reference returns. Power-stage grounds retain their existing copper.
        route(SimpleNamespace(kernel=a.kernel,multi=a.multi,out=a.routes,limit=None,pitch=.075,margin=6),tmp)
    a.output.write_text(json.dumps(records,indent=2)+'\n');print('ground components',[(round(v['area_mm2'],3),len(v['pads'])) for v in records[:20]])
if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    for k in ('geometry','zones','output'):ap.add_argument(k,type=Path)
    ap.add_argument('--surfaces',type=Path);ap.add_argument('--link-geometry',type=Path);ap.add_argument('--routes',type=Path);ap.add_argument('--kernel',type=Path);ap.add_argument('--multi',type=Path)
    run(ap.parse_args())
