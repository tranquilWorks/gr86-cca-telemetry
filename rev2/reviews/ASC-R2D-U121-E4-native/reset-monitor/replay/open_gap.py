"""Adjust a via and its connected tracks or bend the nearby track while preserving trace width and endpoints."""
import argparse,json,math
from pathlib import Path
import pcbnew as p
from place_board import point,xy
def run(a):
    b=p.LoadBoard(str(a.source));items=json.load(a.report.open())['violations'][a.issue]['items']
    ids={i['uuid'] for i in items};pair=[t for t in b.GetTracks() if t.m_Uuid.AsString() in ids]
    via=next(t for t in pair if isinstance(t,p.PCB_VIA));line=next(t for t in pair if type(t)==p.PCB_TRACK)
    pt=via.GetPosition();q=xy(pt);s=xy(line.GetStart());e=xy(line.GetEnd());length=math.dist(s,e);u=[(v-c)/length for c,v in zip(s,e)]
    step=max(0,min(length,sum((q[i]-s[i])*u[i] for i in (0,1))));closest=[s[i]+step*u[i] for i in (0,1)];dist=math.dist(closest,q)
    if not dist:raise ValueError('ambiguous normal direction')
    direction=[(q[i]-closest[i])/dist for i in (0,1)]
    if a.shift or a.slide:
        new=point(*(q[i]+direction[i]*a.shift+u[i]*a.slide for i in (0,1)))
        for t in b.GetTracks():
            if t.GetNetname()!=via.GetNetname() or isinstance(t,p.PCB_VIA):continue
            if t.GetStart()==pt:t.SetStart(new)
            if t.GetEnd()==pt:t.SetEnd(new)
        via.SetPosition(new)
    if a.bend:
        points=[s]
        for delta,w in ((-.8,0),(-.36,1),(.36,1),(.8,0)):
            d=step+delta
            if .04<d<length-.04:points.append(tuple(s[i]+d*u[i]-direction[i]*a.bend*w for i in (0,1)))
        points.append(e);line.SetEnd(point(*points[1]))
        for v,w in zip(points[1:-1],points[2:]):
            t=p.PCB_TRACK(b);t.SetWidth(line.GetWidth());t.SetLayer(line.GetLayer());t.SetNet(line.GetNet());t.SetStart(point(*v));t.SetEnd(point(*w));b.Add(t)
    p.ZONE_FILLER(b).Fill(b.Zones());p.SaveBoard(str(a.out),b)
if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    for k in ('source','report','out'):ap.add_argument(k,type=Path)
    ap.add_argument('--issue',type=int,default=0);ap.add_argument('--bend',type=float,default=0);ap.add_argument('--slide',type=float,default=0);ap.add_argument('--shift',type=float,default=0);run(ap.parse_args())
