"""Separate, unissued placement and escape for the U156 option. Units in mm."""
import sys
import tap as p
import board as a
from parts import N

NAME=p.NAME
NETS=(*a.p.NETS,p.MR,p.LOCAL+p.SENSE,p.LOCAL+p.MEASURE)
ALLOWED=(*a.ALLOWED,*NETS,'5V_UV_RELEASE')
EXTRA=(*a.EXTRA,*p.NEW)
ALL=(*a.ALL,'R125','R141','R142','C142')
BACK=a.BACK
DRAW=p.DRAW
REWIRE=a.REWIRE|{('R125','1'),('R125','2')}
POSITION=dict(a.POSITION,R125=(44.3,33.1,-90),R141=(45.53,35.70,0),
              R142=(46.92,33.45,0),U156=(49.8,34.31,180),C142=(51.97,34.38,-90))

def clear(b,k,vec,xy):
    a.clear(b,k,vec,xy,p)
    a.device(b,k,vec,p,'U156',POSITION)
    for t in list(b.GetTracks()):
        if t.GetNetname()=='5V_UV_RELEASE' and not isinstance(t,k.PCB_VIA) and t.GetLayer()==k.F_Cu:
            if xy(t.GetStart())==(44.3,32.3375):
                assert xy(t.GetEnd())==(44.3,32.)
                b.Delete(t)


def route(control='split'):
    out=a.route()
    def path(n,*pts,w=.18,l=0):
        for start,end in zip(pts,pts[1:]):
            dx,dy=[abs(i-j) for i,j in zip(start,end)]
            assert max(dx,dy)>1e-6 and (min(dx,dy)==0 or abs(dx-dy)<1e-6),(n,start,end)
            out.append(dict(n=n,l=l,a=start,b=end,w=w))
    def via(n,x,y):
        out.append(dict(n=n,xy=(x,y),w=.6,d=.3))
    path('5V_UV_RELEASE',(44.30,32.),(44.30,32.1875))
    path(p.LOCAL+p.SENSE,(44.30,34.0125),(45.11,34.0125),(45.6725,33.45),(46.12,33.45))
    path(p.LOCAL+p.SENSE,(44.30,34.0125),(44.30,35.295),(44.705,35.7))
    path(p.LOCAL+p.MEASURE,(47.72,33.45),(48.4,33.45),(48.76,33.81),(49.20,33.81))
    path('GND',(46.355,35.7),(47.32,35.7),(47.6,35.98),(48.45,35.98))
    path('GND',(49.20,34.31),(48.83,34.31),(48.74,34.22),(47.78,34.22),(47.32,34.68),(47.32,35.7))
    path('GND',(50.35,34.825),(50.35,35.155),(51.97,35.155))
    path('GND',(50.35,35.155),(50.35,35.66),(50.03,35.98),(48.45,35.98))
    path('GND',(50.40,33.795),(50.40,33.52),(51.08,32.84),(52.555,32.84))
    via('GND',52.555,32.84)
    via('GND',48.45,35.98)
    path('+5V',(50.40,34.31),(51.035,34.31),(51.64,33.705),(51.97,33.705),(52.735,33.705),(52.90,33.87))
    via('+5V',52.90,33.87)
    path(p.MR,(49.20,34.81),(48.42,34.81))
    via(p.MR,48.42,34.81)
    path(p.MR,(29.33,-2.075),(28.69,-2.075))
    via(p.MR,28.69,-2.075)
    path('+5V',(52.90,33.87),(53.15,33.62),(53.15,32.49),(54.19,31.45),(56.10,31.45),(58.75,28.80),l=3)
    via('+5V',58.75,28.80)
    path(p.MR,(48.42,34.81),(48.42,31.625),l=3)
    via(p.MR,48.42,31.625)
    path(p.MR,(48.42,31.625),(48.42,30.955),(43.09,25.625),(41.69,25.625),l=2)
    via(p.MR,41.69,25.625)
    path(p.MR,(41.69,25.625),(43.89,23.425),l=5)
    via(p.MR,43.89,23.425)
    path(p.MR,(43.89,23.425),(41.84,21.375),(41.84,16.125),(39.14,13.425),
         (33.99,13.425),(31.04,10.475),(31.04,7.575),l=2)
    via(p.MR,31.04,7.575)
    path(p.MR,(31.04,7.575),(31.04,.275),(28.69,-2.075),l=5)
    # Route directly to the In2 X polygon. A B.Cu pickup here connects the
    # separate feeds to R401 and R151 and breaks the mutual-drop allocation.
    if control in ('bridge','stitch'):
        path('+5V',(58.75,28.80),(62.2084,28.80),l=5)
    if control=='stitch':
        path('+5V',(52.47,19.0616),(52.47,20.40),l=5,w=.75)
        via('+5V',52.47,20.40)
    return out


if __name__=='__main__':
    N.scratch()
    mode=sys.argv[1] if len(sys.argv)>1 else 'split'
    assert len(sys.argv)<=2 and mode in ('split','bridge','stitch')
    N.build_board('new.xml',sys.modules[__name__],route(mode))
