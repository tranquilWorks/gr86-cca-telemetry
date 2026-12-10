"""Bend a neighbor around a new return while keeping its native width, layer and endpoints."""
import argparse,json
from pathlib import Path
import pcbnew as p
from place_board import point,xy
from routing_io import apply
from types import SimpleNamespace
def run(a):
    spec=json.loads(a.plan.read_text())
    board=p.LoadBoard(str(a.board))
    uid=next(c[2] for c in spec['cuts'] if c[1]=='line')
    track=next(t for t in board.GetTracks() if t.m_Uuid.AsString()==uid)
    start,end=xy(track.GetStart()),xy(track.GetEnd());dx=end[0]-start[0];dy=end[1]-start[1]
    pts=[start]+[(start[0]+dx*k+a.dx,start[1]+dy*k+a.dy) for k in (.24,.72)]+[end]
    for v,w in zip(pts,pts[1:]):
        t=p.PCB_TRACK(board);t.SetNet(track.GetNet());t.SetWidth(track.GetWidth());t.SetLayer(track.GetLayer());t.SetStart(point(*v));t.SetEnd(point(*w));board.Add(t)
    board.Remove(track);p.SaveBoard(str(a.out),board);apply(SimpleNamespace(board=a.out,out=a.out,paths=a.plan))
if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    for k in ('board','plan','out'):ap.add_argument(k,type=Path)
    for k in ('dx','dy'):ap.add_argument(k,type=float)
    run(ap.parse_args())
