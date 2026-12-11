"""Place a power-sheet component at checked native coordinates and connect its proposed short branches."""
import argparse,json,math
from pathlib import Path
from types import SimpleNamespace
import pcbnew as p
from place_board import xy,point
from routing_io import apply
def run(a):
    plan=json.load(a.plan.open());b=p.LoadBoard(str(a.source));ref=plan['ref'];fp=next(f for f in b.GetFootprints() if f.GetReference()==ref)
    if fp.GetSheetfile()!='Power_5V.kicad_sch' or len([q for q in fp.Pads() if q.GetNumber()])<2:raise ValueError(ref)
    if (plan['layer']==3)!=fp.IsFlipped():fp.Flip(fp.GetPosition(),p.FLIP_DIRECTION_LEFT_RIGHT)
    fp.SetOrientationDegrees(plan['angle']);fp.SetPosition(point(*plan['xy']))
    for net,lines in plan['routed']:
        starts=[xy(q.GetPosition()) for q in fp.Pads() if q.GetNetname()==net]
        if not starts or min(math.dist(lines[0][1],p) for p in starts)>.00001:raise ValueError('mismatched orientation '+ref)
    p.SaveBoard(str(a.output),b);apply(SimpleNamespace(board=a.output,out=a.output,paths=a.plan))
if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    for k in ('source','plan','output'):ap.add_argument(k,type=Path)
    run(ap.parse_args())
