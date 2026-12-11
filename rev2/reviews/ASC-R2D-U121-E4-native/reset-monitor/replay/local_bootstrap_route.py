"""Route both capacitor lands to their controller pins on the same face and preserve the source return."""
import argparse,copy,json,math,itertools
from pathlib import Path
from shapely import box,Point,LineString,union_all
from shapely.affinity import translate
from shapely.geometry import mapping
from grid_route import area
from pad_route import solve

def build(a):
    d=json.loads((a.base/'geometry.json').read_text());meta=json.loads((a.cap/'pads.json').read_text());cap_geom=json.loads((a.cap/'geometry.json').read_text());a.out.mkdir(parents=True,exist_ok=True)
    drop={'fff3faaa-68fe-44a7-a5d7-43f4c9c0d0c0','9c8d7253-3df3-431a-b3d2-e055d1946d80','3cc8b69e-0bc8-428d-9b4f-3cdb603f2821','076f6be6-65e0-451c-af61-6f12a8201407','50e301db-b8be-4f74-8b56-beb3152fb47d','21e4a657-0799-45b6-aac9-e13586de4763'}
    if a.retain_vin:
        drop-={'076f6be6-65e0-451c-af61-6f12a8201407','50e301db-b8be-4f74-8b56-beb3152fb47d','21e4a657-0799-45b6-aac9-e13586de4763'}
    cuts=[[m[0],m[2],m[-1]] for m in d['metal'] if m[-1] in drop];assert len(cuts)==len(drop)
    region=box(45,22,60,34);keep=[]
    def shape(m):
        n,l,k,r,co,u=m
        return area(co) if k=='pad' else Point(co[0]).buffer(r) if k=='via' else LineString(co).buffer(r)
    for m in d['metal']:
        if m[-1] not in drop and region.intersects(shape(m)):keep.append(m)
    d['metal']=keep;d['holes']=[h for h in d['holes'] if region.intersects(Point(h[1])) and (a.retain_vin or h[1]!=[52.8,26.1])]
    lands={p[1] for p in meta['C186']['pads']};caps=[m for m in cap_geom['metal'] if m[-1] in lands]
    ports={p[2]:p[1] for p in meta['U121']['pads'] if p[0] in ('17','18','19','20')}
    loc=meta['C186']['xy'];origin={m[-1]:shape(m) for m in keep};qs=meta['Q121']['pads'][3][1]
    # Keep the native power pin, the nearest end of the original C124 line and the Q121 gate.
    def shid(m):return origin.get(m[-1]) if m[-1] in origin else shape(m)
    head=lambda m:tuple(shid(m).representative_point().coords[0])
    world=box(44,20,60,36);grid=Path('work/island_kernel.so')
    for x,y in [(52.20,27.50),(52.19,27.51),(52.21,27.5),(52.21,27.49),(52.22,27.51),(52.20,27.48),(52.22,27.40),(52.18,27.39),(52.22,27.30),(52.18,27.27),(52.23,27.23),(52.19,27.13),(52.21,27.04)]:
        new=[]
        for n,ll,k,r,co,u in caps:
            def shift(q):
                if not q:return []
                if isinstance(q[0],(int,float)):return [q[0]+x-loc[0],q[1]+y-loc[1]]
                return [shift(v) for v in q]
            new.append([n,ll,k,r,shift(co),u])
        capids={m[0]:m[-1] for m in new};mats=keep+new;md={m[-1]:m for m in mats};vnet='5V_VIN_BLOCKED'
        safe={n:union_all([shid(m).buffer(max(.25,d['net_clearance_mm'].get(m[0],0))) for m in mats if m[0]!=n and 3 in m[1]]) for n in capids}
        if any(shape(m).intersects(safe[m[0]]) for m in new):continue
        # Only the existing 0.30 mm controller VIN feed moves, with the same via dimensions.
        drill=union_all([shid(m).buffer(.31+max(.25,d['net_clearance_mm'].get(m[0],0))) for m in mats if m[0]!=vnet]+[Point(z[1]).buffer(z[2]+.41) for z in d['holes']]+[area(s).buffer(.31) for ls,nt,nv,s in d['rules'] if nt or nv])
        avoid={l:union_all([shid(m).buffer(.155+max(.25,d['net_clearance_mm'].get(m[0],0))) for m in mats if m[0]!=vnet and l in m[1]]) for l in [1,3]}
        vias=[]
        for ix,iy in itertools.product(range(-20,21),range(-27,10)):
            pt=(52.8+.05*ix,26.1+.05*iy)
            if drill.intersects(Point(pt)):continue
            if any(avoid[l].intersects(LineString([pt,q])) for l,q in [(1,(50.,26.2)),(3,(54.44,27.03))]):continue
            vias.append(pt)
        if a.retain_vin:vias=[None]
        if not vias:
            print(x,y,'controller VIN needs a detour',flush=True);vias=[None]
        for via in sorted(vias,key=lambda p:math.dist(p,[52.8,26.1]) if p else 0)[:2]:
         vpaths=[[-1,via,via,.6],[1,via,[50,26.2],.30],[3,via,[54.44,27.03],.30]] if via else []
         for priority in [('ho','bst','sw','old'),('sw','ho','bst','old'),('bst','ho','sw','old')]:
            dd={**d,'metal':mats.copy(),'holes':d['holes']+([[vnet,via,.15,False]] if via else [])}
            def append(n,ps):
                for l,u,v,w in ps:dd['metal'].append([n,[0,1,2,3] if l==-1 else [l],'via' if l==-1 else 'line',w/2,[u,v],'new'+str(len(dd['metal']))])
            append(vnet,vpaths);plans=[[vnet,vpaths]]
            targets={'ho':('5V_HO',ports['5V_HO'],qs,.20),'bst':('5V_BST',ports['5V_BST'],capids['5V_BST'],.20),'sw':('5V_SW',ports['5V_SW'],capids['5V_SW'],.22),'old':('5V_BST','65c05ee8-aa48-46d6-9241-d1b5ca91602f',capids['5V_BST'],.20)}
            for k in priority:
                n,u,v,w=targets[k];m1=md[u];m2=md[v];g1=shid(m1);g2=shid(m2)
                fixed={**dd,'rules':dd['rules']+[[[0,1,2],True,True,d['outline']]]}
                pa,pb=[tuple(g.representative_point().coords[0]) for g in (g1,g2)]
                terms=[[3,g] for g in (g1,g2)]
                route=solve(fixed,[n,[*pa,[],'from',None,[]],[*pb,[],'to',None,[]]],.018,w,1.1,grid,[[terms[0]],[terms[1]]])
                if not route:break
                append(n,route);plans.append([n,route])
            print(x,y,via,priority,'routes',len(plans)-1,flush=True)
            if len(plans)==5:
                (a.out/'placement.json').write_text(json.dumps([x,y]));(a.out/'plan.json').write_text(json.dumps(dict(routed=plans,cuts=cuts)));return
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('base','cap','out'):p.add_argument(n,type=Path)
    p.add_argument('--retain-vin',action='store_true');build(p.parse_args())
