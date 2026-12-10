"""Bridge the sharp interior notch between two traces of the same net, then refill the native board."""
import argparse,json,math
from pathlib import Path
import pcbnew as p
from place_board import xy,point
def project(q,track):
    u=xy(track.GetStart());v=xy(track.GetEnd());dx,dy=v[0]-u[0],v[1]-u[1]
    t=max(0,min(1,((q[0]-u[0])*dx+(q[1]-u[1])*dy)/(dx*dx+dy*dy)))
    return [u[0]+t*dx,u[1]+t*dy]
def run(a):
    board=p.LoadBoard(str(a.board));tracks={x.m_Uuid.AsString():x for x in board.GetTracks()}
    ids=[['5V_CLK3V3','7e18e27c-012c-4d7a-8adc-6517ddf350ed','db54471a-e140-493b-97b9-d925b2b68ea6',[54.7637,38.19267],[.20,-.98]],
         ['I2C_SCL','1d4c0adb-90cd-4c2e-9964-90915c508fd5','79486f0d-7fbf-4fc0-87bd-47c8d224855b',[65.829095,30.012325],[-.65,.76]]]
    def split_at(track,q):
        pt=point(*q);last=track.GetEnd()
        if pt==track.GetStart() or pt==last:return
        extension=p.PCB_TRACK(board);extension.SetLayer(track.GetLayer());extension.SetNet(track.GetNet());extension.SetWidth(track.GetWidth())
        extension.SetStart(pt);extension.SetEnd(last);track.SetEnd(pt);board.Add(extension)
    added=[]
    for net,first,second,tip,direction in ids:
        if first not in tracks or second not in tracks:continue
        left,right=tracks[first],tracks[second]
        if net!=left.GetNetname() or net!=right.GetNetname() or left.GetLayer()!=right.GetLayer():raise ValueError(net)
        cross=[tip[i]+.55*direction[i] for i in (0,1)]
        u,v=project(cross,left),project(cross,right);t=p.PCB_TRACK(board);t.SetLayer(left.GetLayer());t.SetNet(left.GetNet());t.SetWidth(left.GetWidth())
        if any(not isinstance(other,p.PCB_VIA) and other.GetLayer()==t.GetLayer() and other.GetNetCode()==t.GetNetCode()
               and {tuple(other.GetStart()),tuple(other.GetEnd())}=={tuple(point(*u)),tuple(point(*v))} for other in board.GetTracks()):continue
        split_at(left,u);split_at(right,v)
        t.SetStart(point(*u));t.SetEnd(point(*v));board.Add(t);added.append([net,u,v])
    p.ZONE_FILLER(board).Fill(board.Zones());p.SaveBoard(str(a.out),board);a.log.write_text(json.dumps(added,indent=2)+'\n')
if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    for k in ('board','out','log'):ap.add_argument(k,type=Path)
    run(ap.parse_args())
