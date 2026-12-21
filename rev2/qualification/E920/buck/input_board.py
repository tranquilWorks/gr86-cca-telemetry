"""Relate PWM hypotheses to native PVIN and return geometry, without CAD writes."""
from collections import defaultdict
import csv
from heapq import heappop,heappush
import json
from math import acosh,atan,dist,hypot,log,log1p,sqrt
import os
from pathlib import Path
import subprocess
import sys
import tempfile

import numpy as np
import shapely as sh
from shapely.geometry import Point,LineString,box
from inlet import HERE,require,write
from input_edges import PATHS,IND
from vin_route import PORT,TREE
sys.path.insert(0,str(HERE.parent/'thermal'))
import artwork
import foil

FAST='E920_U121_FAST_BYPASS'
WIDTH=.90
MESH=(('nominal',25,'nominal',.05,.08,0.),
      ('process',125,'7628B',.05,.08,0.),
      ('fine',125,'7628B',.04,.065,.25))


def self_per_mm(h,w):
    # Magnetostatic image of an infinitesimally thin strip carrying a
    # uniform sheet current over an ideal infinitely wide reference.
    # Integrate 0.2 * (1-x)*ln(1+(2h/w/x)^2) from x=0..1, nH/mm.
    q=2*h/w
    return .2*(.5*(1-q*q)*log1p(q*q)+2*q*atan(1/q)+q*q*log(q))


def cross_section(line,metal,h,pitch):
    # Width of the uninterrupted local cross-section perpendicular to
    # the straight center path. Cap credit for remote copper at 4 mm.
    path=np.array(line.coords)
    direction=(path[1]-path[0])/line.length
    normal=np.array([-direction[1],direction[0]])
    widths=[]
    for j in range(pitch):
        pos=path[0]+direction*line.length*(j+.5)/pitch
        cut=metal.intersection(LineString([pos-2*normal,pos+2*normal]))
        segment=[p.length for p in sh.get_parts(cut) if p.distance(Point(pos))<1e-7]
        require(bool(segment) and max(segment)>0,'open straight input connection')
        widths.append(max(segment))
    return min(widths),max(widths),sum(self_per_mm(h,w) for w in widths)*line.length/pitch


def surface(b,net,l,corner):
    pieces=[]
    for p in b['p']:
        if p['n']==net and l in p['l']:
            pieces.append(foil.shape(p['poly']).buffer(-.015 if corner else 0.))
    for t in b['t']:
        if t['n']==net and t['l']==l:
            pieces.append(LineString([t['a'],t['b']]).buffer(t['w']*(WIDTH/2 if corner else .5)))
    for v in b['v']:
        if v['n']==net:
            pieces.append(Point(v['xy']).buffer(v['w']/2-(.015 if corner else 0.)))
    fills=[foil.shape(z['fill']) for z in b['z'] if z['n']==net and
           z['l']==l and not z['keep'] and z['fill']]
    if fills:pieces.append(sh.union_all(fills).buffer(-.05 if corner else 0.))
    return sh.union_all(pieces)


def leads(b,variant):
    pads={p['ref']+'.'+p['num']:p for p in b['p']}
    for stack,corner in (('nominal',False),('7628B',True)):
        h=foil.STACKS[stack][1]
        g=surface(b,'GND',1,corner)
        for name,port,net in (('C123.1','U121.21','5V_VIN'),('C123.2','U121.24','GND')):
            metal=surface(b,net,0,corner).intersection(box(40,23,49,30))
            line=LineString([pads[name]['xy'],pads[port]['xy']])
            for steps in (64,256):
                low,high,est=cross_section(line,metal,h,steps)
                yield dict(variant=variant,stack=stack,source=name,port=port,steps=steps,
                    height_mm=h,length_mm=line.length,center_break_mm=line.difference(metal).length,
                    reference_break_mm=line.difference(g).length,
                    minimum_mm=low,maximum_mm=high,image_nH=est,
                    narrow_nH=self_per_mm(h,low)*line.length,wide_nH=self_per_mm(h,high)*line.length)


def path_graph(b,stack,corner,net='5V_VIN',start='U121.21'):
    # Only drawn trace centerlines, pad spreading and actual vias.
    # Planes and parallel high-frequency return routes are excluded.
    z=foil.STACKS[stack]
    points=defaultdict(set); graph=defaultdict(list)
    def edge(a,b,length,ind,via):
        graph[a].append((b,length,ind,via))
        graph[b].append((a,length,ind,via))
    def track(a,b,l,w):
        d=dist(a,b)
        if d<1e-6:return
        h=min(abs(z[k]-z[l])for k in (1,4))
        ind=self_per_mm(h,w)*d
        edge((l,*a),(l,*b),d,ind,0.)
    pads={p['ref']+'.'+p['num']:p for p in b['p'] if p['n']==net}
    for t in b['t']:
        if t['n']==net:
            points[t['l']].update([tuple(t['a']),tuple(t['b'])])
            track(t['a'],t['b'],t['l'],t['w']*(WIDTH if corner else 1.))
    for p in pads.values():
        metal=foil.shape(p['poly']) if p['ref']!='via' else Point(p['xy'])
        for l in p['l']:
            center=tuple(p['xy'])
            for pt in points[l]:
                if metal.distance(Point(pt))<.001:
                    track(center,pt,l,min(p['size'])-(.03 if corner else 0.))
            points[l].add(center)
    for v in b['v']:
        if v['n']!=net:continue
        gnd=min(dist(v['xy'],g['xy']) for g in b['v'] if g['n']=='GND')
        layers=[l for l in points if tuple(v['xy']) in points[l]]
        for a,l in enumerate(layers):
            for k in layers[a+1:]:
                length=abs(z[k]-z[l])
                via=.4*length*acosh(gnd/(v['d']*(.9 if corner else 1.)))
                edge((k,*v['xy']),(l,*v['xy']),length,0.,via)
    key=lambda p:(p['l'][0],*p['xy'])
    todo=[(0.,key(pads[start]),0.,0.,0.)]
    costs={}
    while todo:
        d,node,route,lead,via=heappop(todo)
        if node in costs:continue
        costs[node]=(d,route,lead,via)
        for n,h,r,t in graph[node]:
            if n not in costs:heappush(todo,(d+r+t,n,route+h,lead+r,via+t))
    return {ref:costs[key(p)]for ref,p in pads.items()if key(p) in costs}


def supervisor(b):
    # Direct drawn return and the independent return via L5 copper.
    prox=lambda p:abs(p[0]-59.)<5 and abs(p[1]-37.)<4
    patch=dict(t=[t for t in b['t']if t['l']==5 and prox(t['a'])and prox(t['b'])],
               p=[p for p in b['p']if 5 in p['l']and prox(p['xy'])],v=[])
    land={p['ref']+'.'+p['num']:p['xy']for p in patch['p']}
    vs=[v for v in b['v']if v['n']=='GND'and prox(v['xy'])]
    for stack,corner in (('nominal',False),('7628B',True)):
        z=foil.STACKS[stack]
        h=z[5]-z[4]
        src=path_graph(b,stack,corner,'5V_VIN','Q121.3')['R139.1']
        feed=path_graph(b,stack,corner,'5V_SUP_BIAS','C133.1')
        raw=path_graph(patch,stack,corner,'GND','C133.2')
        line=LineString([land['U123.5'],land['C133.1']])
        metal=surface(b,'5V_SUP_BIAS',5,corner)
        low,high,pos=cross_section(line,metal,h,256)
        ref=surface(b,'GND',4,corner)
        a,c=[min(vs,key=lambda item:dist(item['xy'],land[key]))for key in ('C133.2','U123.2')]
        span=dist(a['xy'],c['xy'])
        barrel=.4*h*acosh(span/(min(a['d'],c['d'])*(.9 if corner else 1.)))
        traces=[]
        for via,key in ((a,'C133.2'),(c,'U123.2')):
            # Physical via center, with no credit for its finite pad.
            sub=dict(p=patch['p']+[dict(ref='via',num='1',n='GND',l=[5],xy=via['xy'],size=[0.,0.])],
                     t=patch['t'],v=[])
            trace=path_graph(sub,stack,corner,'GND',key)
            traces.append(trace['via.1'][0])
        yield dict(stack=stack,source_mm=src[1],source_nH=src[0],
              from_R139_mm=feed['R139.2'][1],from_R139_nH=feed['R139.2'][0],
              VDD_mm=line.length,VDD_min_width_mm=low,VDD_nH=pos,
              reference_break_mm=line.difference(ref).length,
              direct_return_mm=raw['U123.2'][1],direct_return_nH=raw['U123.2'][0],
              INB_return_mm=raw['U123.4'][1],INB_return_nH=raw['U123.4'][0],
              via_span_mm=span,barrel_nH=barrel,return_tracks_nH=sum(traces),
              GND_break_mm=LineString([a['xy'],c['xy']]).difference(ref).length,
              package_excluded_native_nH=pos+raw['U123.2'][0])


def positive_paths(b):
    paths={'drive':set()}
    for a,node,_ in TREE:
        paths[node]=paths[a]|{node}
    for stack,corner in (('nominal',False),('7628B',True)):
        available=path_graph(b,stack,corner)
        for key,port in PORT.items():
            if key in ('U121.21','C123.1'):continue
            require(key in available,'missing drawn route '+key)
            estimate,length,track,via=available[key]
            model=sum(IND[i]for i in sorted(paths[port]^paths['vin5']))
            yield dict(stack=stack,pin=key,length_mm=length,image_track_nH=track,
                 nearest_via_nH=via,total_nH=estimate,middle_nH=model,short_nH=.3*model,
                 long_nH=2*model,relative=estimate/model,
                 eps2p5_delay_ns=length*sqrt(2.5)/299.792458,
                 eps4p5_delay_ns=length*sqrt(4.5)/299.792458,
                 eps2p5_pF=length**2*2.5*1000/(299.792458**2*estimate),
                 eps4p5_pF=length**2*4.5*1000/(299.792458**2*estimate))


def resistance(*args,**kwargs):
    if WIDTH!=.90:kwargs['track_width']=WIDTH
    return foil.resistance(*args,**kwargs)


def matrices(b,solver):
    positive=list(PORT)
    negative=['C121.2','C122.2','C123.2','C129.2','U121.19','U121.23']
    with (HERE/'vin-copper-HOLD.csv').open()as f:
        old={(r['port1'],r['port2']):float(r['mOhm'])for r in csv.DictReader(f)}
    for label,temp,stack,h,back,offset in MESH:
        corner=temp==125
        for ground,drive,pins,pitch in ((False,'R110.2',positive,h),(True,'U121.24',negative,back)):
            net='GND' if ground else '5V_VIN'
            window=box(35,16,52,35) if ground else None
            R,details=resistance(solver,b,net,drive,pins,h=pitch,temp=temp,
                        corner=corner,stack=stack,offset=offset,clip=window)
            for i,a in enumerate(pins):
                for j,c in enumerate(pins):
                    v=R[i,j]
                    ref=old.get((a,c))
                    yield dict(case=label,stack=stack,temperature_C=temp,pitch_mm=pitch,offset=offset,
                         source=drive,A=a,B=c,mOhm=v,between_mOhm=R[i,i]+R[j,j]-2*v,
                         prior_hot_mOhm=ref if ref is not None else '',
                         scale=v/ref if ref is not None else '',
                         iterations=int(details[i,0]),residual_A=details[i,1])


def seam(b):
    # Cut at a filled location inside the C162 thermal extension. Copper
    # artwork is contiguous even where KiCad changed polygon ownership.
    segment=LineString([(50,-2),(50,1)])
    for layer in (1,4):
        fills=[foil.shape(z['fill'])for z in b['z'] if z['l']==layer and
               z['n']=='GND' and z['fill'] and not z['keep']]
        continuous=sh.union_all(fills)
        separate=sh.union_all([p.buffer(-.05)for p in fills])
        joined=continuous.buffer(-.05)
        yield dict(layer=layer+1,x_mm=50,y0_mm=-2,y1_mm=1,
                native_gap_mm=segment.difference(continuous).length,
                individual_erosion_gap_mm=segment.difference(separate).length,
                joined_erosion_gap_mm=segment.difference(joined).length)


def run(board,dest):
    artwork.toolcheck()
    b=json.loads(board.read_bytes())
    signature=artwork.signature(b)
    write(dest/'pwm-native-HOLD.csv',[dict(geometry=signature,width=WIDTH,fast_zones=sum(z['name']==FAST for z in b['z']))])
    plain=dict(b,z=[z for z in b['z']if z['name']!=FAST])
    write(dest/'pwm-seam-HOLD.csv',list(seam(b)))
    samples=list(leads(b,'native'))+list(leads(plain,'omit-fast-zone'))
    write(dest/'pwm-c123-HOLD.csv',samples)
    write(dest/'pwm-supervisor-HOLD.csv',list(supervisor(b)))
    routes=list(positive_paths(b))
    write(dest/'pwm-routes-HOLD.csv',routes)
    with tempfile.TemporaryDirectory()as folder:
        solver=Path(folder)/'input'
        subprocess.run([os.environ.get('CXX','g++'),'-O3','-std=c++17','-ffp-contract=off',
                    str(HERE.parent/'design'/'foil.cpp'),'-o',solver],check=True)
        matrix=list(matrices(b,solver))
        write(dest/'pwm-mesh-HOLD.csv',matrix)
        print(len(matrix),'input and return matrix entries')


if __name__=='__main__':
    WIDTH=float(sys.argv[3]) if len(sys.argv)>3 else .90
    require(WIDTH in (.8,.9),'etch treatment')
    run(Path(sys.argv[1]),Path(sys.argv[2]))
