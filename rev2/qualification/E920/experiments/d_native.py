"""Independent 10-year challenge with a 50 V, 1000 h rated 1210 spread."""
from pathlib import Path
import json
import ten_native as T
import re
import sys
import native as N
import k_native as K
import b_native as D

NAME='KEMET AGED'
NETS,REWIRE=D.NETS,D.REWIRE
IDENTITY='365334c3afe555e92db82cdd769598f22c709c247db29095e37f5fcb8d796031'
FULL_SIZE=True
SMALL=K.FOOT
MID='E920_KEMET_1210'
AUX='C1210C475J5RACAUTO'
HOST='C1210C225K5RACAUTO'
BASE,EXTRA,ALL=D.BASE,D.EXTRA,D.ALL
BACK=tuple(x for x in D.BACK if x!='C185')
POSITION={**D.POSITION,'C185':(24.38,11.315,180),'C801':(87.4,66.47,0)}
DRAW={**D.DRAW,'C185':'4u7 50V','C216':'2u2 50V','C801':'4u7 50V'}
SECTIONS=D.SECTIONS
ALLOWED=(*T.ALLOWED,'+3V3')
CHANGES={'C185':(AUX,'C1864363','4u7 /50V X7R 5%'),
         'C801':(AUX,'C1864363','4u7 /50V X7R 5%'),
         'C216':(HOST,'C129678','2u2 /50V X7R 10%')}


def change(symbol,ref):
    pn,code,value=CHANGES[ref]
    assert N.props(symbol)['MPN']==('C0805C106J8RACAUTO' if ref=='C801' else K.PART)
    thick=ref!='C216'
    symbol=N.fields(symbol,dict(Value=value,Footprint='RevB:'+(K.FOOT if thick else MID),
              MPN=pn,SupplierMPN=pn,Manufacturer='KEMET',LCSC=code,
              Height='2.8 mm review envelope' if thick else '1.90 mm review envelope',
              Datasheet='https://search.kemet.com/component-documentation/download/specsheet/'+pn,
              ProcurementRoute='JLC_LIBRARY_RECHECK',ProcurementURL='https://jlcpcb.com/partdetail/'+code,
              Qualification='Unfitted bank, confirm installed differential response. HOLD.',
              Description='Distributed MLCC for the independent cold response check.'))
    symbol,n=re.subn(r'\(property private "Drawing" "[^"]*"',
             '(property private "Drawing" "'+DRAW[ref]+'"',symbol)
    assert n==1
    return symbol


def clear(b,k,vec,xy):
    T.clear(b,k,vec,xy)
    label,=[d for d in b.GetDrawings() if isinstance(d,k.PCB_TEXT) and d.GetText()=='510']
    assert xy(label.GetPosition())==(23.7,12.3)
    label.SetPosition(vec(26.38,14.5))
    shield=(23.124313,11.349313)
    delta=[]
    for t in list(b.GetTracks()):
        if t.GetNetname()!='+3V3':
            continue
        a,z=xy(t.GetStart()),xy(t.GetEnd())
        if isinstance(t,k.PCB_VIA) and a==shield:
            t.SetPosition(vec(23.2,9.05))
            delta.append('via')
        elif shield in (a,z) or {a,z}=={(21.776719,12.696907),(16.424994,12.696907)}:
            delta.append('trace')
            b.Delete(t)
    assert sorted(delta)==4*['trace']+['via'],delta
    changes=[]
    for t in list(b.GetTracks()):
        if t.GetNetname()!='GND':
            continue
        a,z=xy(t.GetStart()),xy(t.GetEnd())
        if isinstance(t,k.PCB_VIA) and a==(88.7775,67.01):
            t.SetPosition(vec(88.9,64.52))
            changes.append('via')
        elif {a,z}=={(87.7275,67.01),(88.7775,67.01)}:
            b.Delete(t)
            changes.append('link')
    assert sorted(changes)==['link','via']


def copper():
    routes=json.loads(Path(__file__).with_name('ten-routes.json').read_text())
    def join(n,l,w,*pts):
        for a,b in zip(pts,pts[1:]):
            routes.append(dict(n=n,l=l,w=w,a=a,b=b))
    routes.append(dict(n='+3V3',xy=[20.95,12.18],w=.60,d=.20))
    join('+3V3',0,.30,(25.90,9.40),(25.90,8.69),(25.40,8.19),(24.06,8.19),(23.20,9.05))
    join('+3V3',5,.60,(23.20,9.05),(23.20,10.055),(23.345,10.20))
    join('+3V3',2,.36,(23.20,9.05),(23.20,9.93),(20.95,12.18))
    join('+3V3',0,.30,(20.95,12.18),(20.433093,12.696907),(16.424994,12.696907))
    join('GND',0,.58,(22.88,11.315),(24.275,9.92),(24.275,8.865))
    routes.append(dict(n='GND',l=5,w=.48,a=(88.90,66.47),b=(88.9,64.52)))
    return routes


if __name__=='__main__':
    N.scratch()
    if sys.argv[1:]==['sheet']:
        D.sheet(change,[('Power_3V3','8 x 10u + 4u7'),('ESP32','5 x 10u + 2u2'),('Storage','2 x 10u / IN 4u7')])
    elif sys.argv[1:]==['board']:
        N.build_board('native.xml',sys.modules[__name__],copper())
    else:
        raise SystemExit('Use the isolated replay')
