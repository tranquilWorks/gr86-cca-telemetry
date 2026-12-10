"""Clear the launch between the high-side gate and driver, then recheck the displaced EN connection."""
import argparse,json,re
from pathlib import Path
from place_board import point
import pcbnew as p

def run(a):
    name='3057d847-5185-4c7d-8178-a7313e83701d'
    doc=a.board.read_text()
    def drop(match):
        block=match.group()
        return '' if name in block else block
    doc,count=re.subn(r'^\t\(via\n.*?^\t\)\n',drop,doc,flags=re.M|re.S)
    assert name in a.board.read_text() and name not in doc
    a.out.write_text(doc)
    b=p.LoadBoard(str(a.out));net=b.FindNet('5V_HO')
    points=[(51.325,26.655),(53.0325,27.8925),(53.54,27.93)]
    for u,v in zip(points,points[1:]):
        t=p.PCB_TRACK(b);t.SetNet(net);t.SetLayer(p.B_Cu);t.SetWidth(200000);t.SetStart(point(*u));t.SetEnd(point(*v));b.Add(t)
    p.ZONE_FILLER(b).Fill(b.Zones());p.SaveBoard(str(a.out),b)
if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    for k in ('board','out'):ap.add_argument(k,type=Path)
    run(ap.parse_args())
