"""Find local copper obstructions to remaining traces and measure the minimum displacement for each trial."""
import argparse,json,math,sys
from pathlib import Path
from types import SimpleNamespace
from collections import Counter
from shapely import Point,LineString,STRtree
from grid_route import area,main as router
from island_route import endpoints

def run(a):
    d=json.loads(a.geometry.read_text());d=d if a.ground else endpoints(d);metal=d['metal'];gs=[];ids=[]
    for n,l,k,r,raw,u in metal:
        gs.append(area(raw) if k=='pad' else Point(raw[0]).buffer(r) if k=='via' else LineString(raw).buffer(r));ids.append(u)
    if getattr(a,'sense_source',None):
        from itertools import product
        pads=json.loads(a.sense_source.read_text())
        tap=next(q for q in pads['TP122']['pads'] if q[0]=='1')
        output=next(q for q in pads['R142']['pads'] if q[0]=='4')
        surfaces=[v[5] for n,left,right in d['links'] if n=='5V_SOURCE' for v in (left,right)]
        groups=[next(g for g in surfaces if any(x[4]==p[1] for x in g)) for p in (tap,output)]
        if a.sense_radius:groups[1]=[x for x in groups[1] if math.dist(x[:2],output[3])<=a.sense_radius]
        start,end=min(product(*groups),key=lambda xy:math.dist(xy[0][:2],xy[1][:2]))
        d['links']=[['5V_SOURCE',start[:5]+[groups[0]],end[:5]+[groups[1]]]]
    tree=STRtree(gs);a.out.mkdir(parents=True,exist_ok=True);results=[]
    for pos,(net,start,end) in enumerate(d['links']):
        if a.start>pos or pos>=a.stop or (net in ('GND','+3V3','+5V') and not a.ground):continue
        if a.power_pins and net=='5V_SW':
            pinset={m[-1] for m in metal if m[0]==net and (m[2]=='via' or (m[2]=='line' and m[3]>=.22))}
            pinset.update(a.power_pins)
            start=[*start[:5],[v for v in start[5] if v[4] in pinset]]
            end=[*end[:5],[v for v in end[5] if v[4] in pinset]]
            if not start[5] or not end[5]:raise ValueError('missing switch power terminal')
        links=[(net,start,end)];displace=set()
        probes=[(Point(pt[:2]),a.halo) for pt in (start,end)]
        if a.corridor:
            probes.append((LineString([start[:2],end[:2]]),a.corridor))
        for shape,span in probes:
            for i in tree.query(shape,predicate='dwithin',distance=span):
                other,layers,kind,_,_,uid=metal[i]
                if uid.startswith('virtual-'):continue
                if a.movable and other not in a.movable:continue
                if other==net or kind not in ('line','via'):continue
                if a.input_branch and other=='5V_VIN_BLOCKED' and kind=='line' and metal[i][3]<=.155:
                    displace.add(i)
                elif other not in ('5V_HO','5V_LO','5V_SW','5V_VIN_BLOCKED') and d['classes'].get(other)!='HV100':
                    displace.add(i)
        if not displace:continue
        vias={(metal[i][0],*metal[i][4][0]) for i in displace if metal[i][2]=='via'}
        view={**d,'links':links,'metal':[m for i,m in enumerate(metal) if i not in displace],
              'holes':[h for h in d['holes'] if (h[0],*h[1]) not in vias]}
        if a.weighted:view['displaceable']=[(metal[i][0],metal[i][1],gs[i]) for i in displace]
        file=a.out/f'{pos:02}.json'
        opt=SimpleNamespace(out=file,kernel=a.kernel,multi=a.multi,pitch=a.pitch,margin=a.margin,limit=None,narrow=a.narrow,guard=a.guard,trace_width=a.sense_width if a.sense_source else getattr(a,'width',None))
        router(opt,view);paths=json.loads(file.read_text())['routed']
        if not paths:continue
        crossed=set()
        for _,items in paths:
            for layer,v,w,width in items:
                g=Point(w).buffer(.30) if layer==-1 else LineString([v,w]).buffer(width/2)
                for i in tree.query(g,predicate='dwithin',distance=.70):
                    if i not in displace:continue
                    n,ls,kind,r,raw,uid=metal[i]
                    clearance=max(.15,d['net_clearance_mm'].get(n,0),d['net_clearance_mm'].get(net,0))
                    if (layer==-1 or layer in ls) and g.distance(gs[i])<clearance+.025:crossed.add(i)
                    if layer==-1 and kind=='via' and Point(w).distance(Point(raw[0]))<.56:crossed.add(i)
        cut=[(metal[i][0],metal[i][2],ids[i]) for i in sorted(crossed)]
        item={'link':pos,'net':net,'cuts':cut,'routed':paths,'length_mm':sum(math.dist(v,w) for _,steps in paths for _,v,w,_ in steps)}
        retained=[]
        if a.local_cuts:
            for i in crossed:
                other,ls,kind,radius,raw,uid=metal[i]
                if kind!='line':continue
                line=LineString(raw)
                gaps=[]
                for _,items in paths:
                    for lay,u,v,w in items:
                        if lay!=-1 and lay not in ls:continue
                        body=Point(u).buffer(.30) if lay==-1 else LineString([u,v]).buffer(w/2)
                        gap=max(.15,d['net_clearance_mm'].get(net,0),d['net_clearance_mm'].get(other,0))
                        section=line.intersection(body.buffer(radius+gap+.40))
                        for piece in getattr(section,'geoms',[section]):
                            if piece.is_empty or piece.geom_type!='LineString':continue
                            ta,tb=(line.project(Point(x)) for x in (piece.coords[0],piece.coords[-1]))
                            gaps.append((min(ta,tb),max(ta,tb)))
                if not gaps:continue
                gaps.sort();t=0;tracks=[]
                for first,last in gaps+[(line.length,line.length)]:
                    if first-t>.45:
                        tracks.append([ls[0],list(line.interpolate(t).coords[0]),list(line.interpolate(first).coords[0]),radius*2])
                    t=max(t,last)
                if tracks:retained.append([other,tracks])
        item['retained']=retained
        results.append(item);file.write_text(json.dumps(item,separators=(',',':')))
        print('candidate',net,len(cut),[x[0] for x in cut],flush=True)
    (a.out/'summary.json').write_text(json.dumps(sorted(results,key=lambda r:(len(r['cuts']),r['length_mm'])),indent=2)+'\n')
if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    for k in ('geometry','kernel','multi','out'):ap.add_argument(k,type=Path)
    ap.add_argument('--width',type=float,help='Required finished design width for the proposed branch in millimetres')
    ap.add_argument('--sense-source',type=Path,help='Route only the 22 kohm / 10 nF test-point sense branch to the shunt output');ap.add_argument('--sense-radius',type=float,default=0);ap.add_argument('--sense-width',type=float,default=.22);ap.add_argument('--input-branch',action='store_true',help='Permit displacement of the 0.30 mm controller input branch only');ap.add_argument('--power-pins',nargs='+');ap.add_argument('--movable',nargs='+');ap.add_argument('--corridor',type=float,default=0);ap.add_argument('--pitch',type=float,default=.09);ap.add_argument('--margin',type=float,default=8);ap.add_argument('--guard',type=float,default=.025);ap.add_argument('--narrow',action='store_true');ap.add_argument('--ground',action='store_true');ap.add_argument('--local-cuts',action='store_true');ap.add_argument('--weighted',action='store_true');ap.add_argument('--halo',type=float,default=2.2);ap.add_argument('--start',type=int,default=0);ap.add_argument('--stop',type=int,default=1000);run(ap.parse_args())
