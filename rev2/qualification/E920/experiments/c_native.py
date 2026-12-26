"""Independent cold-stack trial with a restored 1210 at the card and host."""
from pathlib import Path
import re
import sys
import native as N
import k_native as K
import b_native as D

NAME='KEMET REMOTE'
IDENTITY='13c36c864015b5f8819378dded7a99e27172f5dc14b98ff8d17bbe63ad9a3218'
NETS,REWIRE=D.NETS,D.REWIRE
SMALL=D.SMALL
MID='E920_KEMET_1210'
AUX='C0805C475J4RACAUTO'
HOST='C1210C335K5RACAUTO'
BASE,EXTRA,ALL,BACK=D.BASE,D.EXTRA,D.ALL,D.BACK
POSITION={**D.POSITION,'C801':(87.4,66.47,0)}
DRAW={**D.DRAW,'C185':'4u7 16V','C216':'3u3 50V','C801':'3u3 50V'}
SECTIONS=D.SECTIONS
ALLOWED=D.ALLOWED
CHANGES={'C185':(AUX,'C2182222','4u7 /16V X7R 5%'),
         'C801':(HOST,'C3855810','3u3 /50V X7R 10%'),
         'C216':(HOST,'C3855810','3u3 /50V X7R 10%')}


def change(symbol,ref):
    pn,code,value=CHANGES[ref]
    assert N.props(symbol)['MPN']==('C0805C106J8RACAUTO' if ref=='C801' else K.PART)
    small=ref=='C185'
    symbol=N.fields(symbol,dict(Value=value,Footprint='RevB:'+(SMALL if small else MID),
              MPN=pn,SupplierMPN=pn,Manufacturer='KEMET',LCSC=code,
              Height='1.40 mm review envelope' if small else '1.90 mm review envelope',
              Datasheet='https://search.kemet.com/component-documentation/download/specsheet/'+pn,
              ProcurementRoute='JLC_LIBRARY_RECHECK',ProcurementURL='https://jlcpcb.com/partdetail/'+code,
              Qualification='Unfitted bank, confirm installed differential response. HOLD.',
              Description='Distributed MLCC for the independent cold response check.'))
    symbol,n=re.subn(r'\(property private "Drawing" "[^"]*"',
             '(property private "Drawing" "'+DRAW[ref]+'"',symbol)
    assert n==1
    return symbol


def clear(b,k,vec,xy):
    D.clear(b,k,vec,xy)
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
    routes=D.copper()
    edits=0
    for r in routes:
        if r.get('l')==5 and r['a'][1]==r['b'][1]==-.1:
            if r['n']=='+3V3':
                r['b'][0]=79.70
            else:
                assert r['n']=='GND'
                r['a'][0]=82.70
            edits+=1
    assert edits==2
    routes.append(dict(n='GND',l=5,w=.48,a=(88.90,66.47),b=(88.9,64.52)))
    return routes


if __name__=='__main__':
    N.scratch()
    if sys.argv[1:]==['sheet']:
        D.sheet(change,[('Power_3V3','8 x 10u + 4u7'),('ESP32','5 x 10u + 3u3'),('Storage','2 x 10u / IN 3u3')])
    elif sys.argv[1:]==['board']:
        N.build_board('native.xml',sys.modules[__name__],copper())
    else:
        raise SystemExit('Use the isolated replay')
