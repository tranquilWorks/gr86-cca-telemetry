"""Merge routed additions onto the repaired layout without replacing retained board copper."""
import argparse,collections,json,math
from pathlib import Path
import pcbnew as p


def xy(point):
    return (point.x,point.y)


def key(track):
    if isinstance(track,p.PCB_VIA):
        return (track.GetNetname(),'via',track.GetDrillValue())
    return (track.GetNetname(),track.GetLayer(),track.GetWidth())


def ends(t):
    return tuple(sorted([xy(t.GetStart()),xy(t.GetEnd())]))


def contained(old,new,tolerance=1200):
    a,b=old; dx,dy=b[0]-a[0],b[1]-a[1];norm=dx*dx+dy*dy
    if norm==0:return math.dist(a,new[0])<=tolerance and math.dist(a,new[1])<=tolerance
    for x,y in new:
        k=max(0,min(1,((x-a[0])*dx+(y-a[1])*dy)/norm))
        if math.hypot(a[0]+k*dx-x,a[1]+k*dy-y)>tolerance:return False
    return True


def run(a):
    src=p.LoadBoard(str(a.source));returned=p.LoadBoard(str(a.returned));dest=p.LoadBoard(str(a.repaired))
    # SES can return retained traces split into shorter segments or rounded to the DSN resolution.
    prior=collections.defaultdict(list);bycell=collections.defaultdict(set)
    def cells(seg):
        (x0,y0),(x1,y1)=seg;s=3_000_000
        for i in range((min(x0,x1)-1200)//s,(max(x0,x1)+1200)//s+1):
            for j in range((min(y0,y1)-1200)//s,(max(y0,y1)+1200)//s+1):yield i,j
    for t in src.GetTracks():
        k=key(t);s=ends(t);idx=len(prior[k]);prior[k].append(s)
        for cell in cells(s):bycell[k,cell].add(idx)
    before={t.m_Uuid.AsString():(key(t),ends(t)) for t in dest.GetTracks()}
    added=collections.Counter()
    for t in returned.GetTracks():
        k=key(t);seg=ends(t);candidates=set().union(*(bycell[k,c] for c in cells(seg)))
        if any(contained(prior[k][i],seg) for i in candidates):continue
        net=dest.FindNet(t.GetNetname())
        if net is None:raise ValueError('unknown net '+t.GetNetname())
        new=t.Duplicate();new.SetNet(net);new.SetLocked(False);dest.Add(new);added[t.GetNetname()]+=1
    after={t.m_Uuid.AsString():(key(t),ends(t)) for t in dest.GetTracks()}
    if not before.items()<=after.items():raise ValueError('retained copper changed')
    p.ZONE_FILLER(dest).Fill(dest.Zones());p.SaveBoard(str(a.output),dest)
    a.stats.write_text(json.dumps({'retained_copper_verified':len(before),'new_copper_items':sum(added.values()),'by_net':dict(sorted(added.items()))},indent=2)+'\n')

if __name__=='__main__':
    app=argparse.ArgumentParser(description=__doc__)
    for name in ('source','returned','repaired','output','stats'):app.add_argument(name,type=Path)
    run(app.parse_args())
