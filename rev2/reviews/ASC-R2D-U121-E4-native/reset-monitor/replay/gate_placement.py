"""Place gate-network lands near Q122, avoiding fixed copper, component courtyards and keepouts."""
import argparse,json
from pathlib import Path
import numpy as np
import shapely as sh
from grid_route import area

def run(base,trial):
    d=json.loads((base/'geometry.json').read_text());p=json.loads((base/'pads.json').read_text())
    lands=json.loads((trial/'lands.json').read_text());spec=json.loads((trial/'contract.json').read_text())
    gate='5V_LO_GATE';drive='5V_LO';source='5V_LS_SENSE';anchor={}
    def terminal(ref,num):return next(v for v in p[ref]['pads'] if v[0]==num)
    for net,ref,num in [(gate,'Q122','4'),(drive,'U121','13'),(source,'Q122','3')]:anchor[net]=[(*terminal(ref,num)[3],3)]
    pin_id=terminal('Q122','4')[1];bounds=sh.box(37,17,67,46)
    obstacles={i:[] for i in (0,3)};courts={i:[] for i in (0,3)}
    for k,v in p.items():
        shape=sh.box(*v['box']).buffer(.055,join_style='mitre')
        if shape.intersects(bounds):
            for l in (0,3):
                if v['hole'] or v['layer']==l:courts[l].append(shape)
    for layers,wire,via,zz in d['rules']:
        if wire or via:
            for l in (0,3):
                if l in layers:courts[l].append(area(zz))
    for net,ll,k,r,raw,uid in d['metal']:
        if net==drive and k=='line':continue
        if uid==pin_id:net=gate
        if k=='line':b=sh.LineString(raw).buffer(r)
        elif k=='via':b=sh.Point(raw[0]).buffer(r)
        else:b=area(raw)
        if not b.intersects(bounds):continue
        gap=max(.26,d['net_clearance_mm'].get(net,0)+.01)
        if k=='via':gap=max(gap,.35)
        for l in (0,3):
            if l in ll:obstacles[l].append((net,b.buffer(gap,quad_segs=4)))
    for net,at,r,npth in d['holes']:
        q=sh.Point(at).buffer(r+.27)
        if q.intersects(bounds):
            for l in (0,3):obstacles[l].append((None,q))
    x,y=np.meshgrid(np.arange(39,65,.1),np.arange(18,45,.1));x=x.ravel();y=y.ravel()
    def rect(b,x,y):return sh.box(x+b[0],y+b[1],x+b[2],y+b[3])
    selected={}
    for ref in ('C185','D127','R186'):
        best=None
        for h in lands[ref]:
            l=h['layer'];body=h['body'];ok=np.ones(len(x),bool)
            ok[sh.STRtree(courts[l]).query(rect(body,x,y),predicate='intersects')[0]]=False
            cx=x[ok];cy=y[ok];score=0
            for num,v in h['pads'].items():
                net=spec[ref]['pins'][num];obs=sh.STRtree([g for n,g in obstacles[l] if n!=net]);ok=np.ones(len(cx),bool)
                ok[obs.query(rect(v['box'],cx,cy),predicate='intersects')[0]]=False;cx=cx[ok];cy=cy[ok]
            if not len(cx):continue
            score=np.zeros(len(cx))
            for num,v in h['pads'].items():
                n=spec[ref]['pins'][num];dx,dy=v['at'];score+=np.min([np.hypot(cx+dx-ax,cy+dy-ay)+(0 if l==al else 3) for ax,ay,al in anchor[n]],axis=0)
            score+=.2*np.hypot(cx-51.325,cy-31.255)
            i=score.argmin();item=(score[i],cx[i],cy[i],h)
            if best is None or item[0]<best[0]:best=item
        if best is None:raise ValueError(ref+' no clear position')
        _,xx,yy,h=best;l=h['layer'];selected[ref]=dict(x=round(xx,4),y=round(yy,4),layer=l,angle=h['angle']);courts[l].append(rect(h['body'],xx,yy).buffer(.055))
        for num,v in h['pads'].items():
            n=spec[ref]['pins'][num];dx,dy=v['at'];anchor[n].append((xx+dx,yy+dy,l));obstacles[l].append((n,rect(v['box'],xx,yy).buffer(.26)))
    (trial/'selection.json').write_text(json.dumps(selected,indent=2)+'\n');print(selected)
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('base',type=Path);p.add_argument('trial',type=Path);run(**vars(p.parse_args()))
