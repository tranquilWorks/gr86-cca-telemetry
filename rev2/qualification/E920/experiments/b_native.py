"""Three-value KEMET comparison with full 3.3 V bypass and socket isolation."""
from pathlib import Path
import json
import re
import sys
import native as N
import ten_native as T
import k_native as K

NAME='DISTRIBUTED KEMET'
IDENTITY='258be7ad81ee5d2d328d1bc362f60a8706004e2b2e6489d7fbc174270861910e'
NETS=REWIRE=()
SMALL='E920_KEMET_0805'
AUX='C0805C225K4RACAUTO'
HOST='C0805C475K3RACAUTO'
EXTRA=(*T.EXTRA,'C185')
BASE=(*K.BASE,'C801')
ALL=(*BASE,*EXTRA,'TP305')
BACK=(*T.BACK,'C157','C185','C801')
POSITION={**T.POSITION,'C185':(30.35,18.25,90)}
DRAW={**K.DRAW,'C185':'2u2 16V','C216':'4u7 25V','C801':'4u7 25V'}
ALLOWED=(*T.ALLOWED,'CAN_TX_MCU','CORE_RAILS_GOOD')
SECTIONS=[(sheet,n,prior,(*extra,'C185') if n=='3V3_SOURCE' else extra,
            x,y) for (sheet,n,prior,_,x,y),(_,_,_,extra,*_) in zip(K.SECTIONS,T.SECTIONS)]
CHANGES={'C185':(AUX,'C599894','2u2 /16V X7R 10%'),
         'C801':(HOST,'C696371','4u7 /25V X7R 10%'),
         'C216':(HOST,'C696371','4u7 /25V X7R 10%')}


def remap(symbol,ref):
    pn,code,value=CHANGES[ref]
    assert N.props(symbol)['MPN']==('C0805C106J8RACAUTO' if ref=='C801' else K.PART)
    symbol=N.fields(symbol,dict(Value=value,Footprint='RevB:'+SMALL,MPN=pn,SupplierMPN=pn,
              Manufacturer='KEMET',LCSC=code,Height='1.45 mm review envelope',
              Datasheet='https://search.kemet.com/component-documentation/download/specsheet/'+pn,
              ProcurementRoute='JLC_LIBRARY_RECHECK',ProcurementURL='https://jlcpcb.com/partdetail/'+code,
              Qualification='Unfitted bank, confirm installed differential response. HOLD.',
              Description='Balance socket, logic and inductor charge on distributed bank.'))
    symbol,n=re.subn(r'\(property private "Drawing" "[^"]*"',
             '(property private "Drawing" "'+DRAW[ref]+'"',symbol)
    assert n==1
    return symbol


def sheet(change=remap,titles=None):
    T.trial_sheet(K.pattern,K.part,SECTIONS)
    edits=set()
    if titles is None:
        titles=[('Power_3V3','8 x 10u + 2u2'),('ESP32','5 x 10u + 4u7'),('Storage','2 x 10u / IN 4u7')]
    for page,title in titles:
        path=Path('cad')/(page+'.kicad_sch')
        lines=path.read_text().splitlines()
        count=0
        for i,s in enumerate(lines):
            if s.startswith('(symbol '):
                r=N.props(s)['Reference']
                if r in CHANGES:
                    lines[i]=change(s,r)
                    edits.add(r)
            if s.startswith('(text "Unfitted '):
                lines[i],n=re.subn(r'  /  \d+ x 10 uF  /  HOLD','  /  '+title+'  /  HOLD',s)
                count+=n
        assert count==1
        path.write_text('\n'.join(lines)+'\n')
    assert edits==set(CHANGES)


MOVE={'CAN_TX_MCU':((29.8,17.6),(29.05,16.85)),'CORE_RAILS_GOOD':((31.05,16.85),(31.60,17.10))}


def clear(b,k,vec,xy):
    T.clear(b,k,vec,xy)
    changes=[]
    for t in list(b.GetTracks()):
        n=t.GetNetname()
        if n not in MOVE:
            continue
        old,end=MOVE[n]
        start,stop=xy(t.GetStart()),xy(t.GetEnd())
        if isinstance(t,k.PCB_VIA) and start==old:
            t.SetPosition(vec(*end))
            changes.append((n,'via'))
        elif old in (start,stop) or n=='CORE_RAILS_GOOD' and (31.52,16.85) in (start,stop):
            b.Delete(t)
            changes.append((n,'trace'))
    from collections import Counter
    assert Counter(changes)==Counter({('CAN_TX_MCU','via'):1,('CORE_RAILS_GOOD','via'):1,
                                     ('CAN_TX_MCU','trace'):2,('CORE_RAILS_GOOD','trace'):3}),changes


def copper():
    routes=json.loads(Path(__file__).with_name('ten-routes.json').read_text())
    # C216 remains behind C214 with the same polarity and new pad centres.
    inputs=0
    for r in routes:
        if r.get('l')==5 and r['a'][1]==r['b'][1]==-.1:
            if r['n']=='+3V3':
                r['b'][0]=80.30
            else:
                assert r['n']=='GND'
                r['a'][0]=82.10
            inputs+=1
    assert inputs==2
    def join(n,l,w,*pts):
        for a,b in zip(pts,pts[1:]):
            routes.append(dict(n=n,l=l,w=w,a=a,b=b))
    join('3V3_SOURCE',5,.77,(30.35,19.15),(29.6,19.90),(29.6,22.))
    join('GND',5,.55,(28.7336,18.2095),(29.30,18.2095),(30.1595,17.35),(30.35,17.35))
    join('CAN_TX_MCU',2,.17,(29.05,16.85),(29.80,16.10),(29.8,12.55))
    join('CAN_TX_MCU',3,.18,(29.05,16.85),(34.725,22.525))
    join('CORE_RAILS_GOOD',0,.18,(29.44,15.24),(31.30,17.10),(31.60,17.10))
    join('CORE_RAILS_GOOD',3,.18,(31.60,17.10),(31.77,17.10),(32.595,17.925))
    return routes


if __name__=='__main__':
    N.scratch()
    if sys.argv[1:]==['sheet']:
        sheet()
    elif sys.argv[1:]==['board']:
        N.build_board('native.xml',sys.modules[__name__],copper())
    else:
        raise SystemExit('Use the isolated replay')
