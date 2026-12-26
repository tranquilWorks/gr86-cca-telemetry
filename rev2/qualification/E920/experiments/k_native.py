"""Build only the independent KEMET 10 uF population from the issue 256 board."""
import json
from pathlib import Path
import re
import sys
import native as N
import ten_native as T

NAME='KEMET 1210'
IDENTITY='74ca37d4febb81e9584c5853210e2f4968c6ea3e2ab37c91927af7b1b2831e31'
NETS=REWIRE=()
FOOT='E920_KEMET_J3'
PART='C1210C106J3RACAUTO'
SOURCE='https://search.kemet.com/component-documentation/download/specsheet/'+PART
EXTRA=tuple(k for k in T.EXTRA if k!='C216')
BASE=(*T.BASE,'C157')
ALL=(*BASE,*EXTRA,'TP305')
BACK=tuple(k for k in T.BACK if k!='C216')+('C157',)
POSITION={k:v for k,v in T.POSITION.items() if k!='C216'}
DRAW={r:'10u 25V' for r in (*BASE,*EXTRA)}
ALLOWED=T.ALLOWED
SECTIONS=[(sheet,n,tuple(prior)+(('C157',) if n=='3V3_SOURCE' else ()),
           tuple(k for k in more if k!='C216'),x,y) for sheet,n,prior,more,x,y in T.SECTIONS]


def pattern():
    lib=Path('cad/libraries/RevB.pretty')
    common='E920_KEMET_1210'
    template=(lib/(common+'.kicad_mod')).read_text()
    # B median density including the full 4.70 x 3.20 placement courtyard.
    block=template.replace(common,FOOT).replace('2.325 ','2.35 ')
    assert block.count('1.5 0) (size 1.15 2.7)')==2 and block.count('2.35 ')==2
    (lib/(FOOT+'.kicad_mod')).write_text(block)
    root=Path('cad/models')
    old=(root/('REVIEW_'+common+'.step')).read_text()
    body=old.replace(common,FOOT).replace('1.35000','1.36000').replace('2.70000','2.80000')
    assert body.count('1.36000')==8 and body.count('2.80000')==4
    (root/('REVIEW_'+FOOT+'.step')).write_text(body)


def part(symbol):
    s=T.part(symbol)
    if 'Height' not in N.props(s):
        assert N.props(s)['Reference']=='C803'
        s=N.one(s,'(property "Description"', '(property "Height" "2.8 mm review envelope" '
              '(at 292.1 101.6 0) (effects (font (size 1.524 1.524)) (hide yes))) (property "Description"')
    return N.fields(s,dict(Value='10u /25V X7R 5%',Footprint='RevB:'+FOOT,MPN=PART,
         SupplierMPN=PART,Manufacturer='KEMET',LCSC='C1893295',Datasheet=SOURCE,
         Height='2.8 mm review envelope',ProcurementRoute='JLC_LIBRARY_RECHECK',
         ProcurementURL='https://jlcpcb.com/partdetail/C1893295',
         Qualification='Alternative, no stock or allocation. HOLD.',
         Description='Y-SIM joint and independent response controls. Unfitted.'))


def clear(b,k,vec,xy):
    T.clear(b,k,vec,xy)


def copper():
    routes=json.loads(Path(__file__).with_name('ten-routes.json').read_text())
    kept=[]
    for r in routes:
        if r.get('l')==5 and r['a'][1]==r['b'][1]==-.1:
            assert r['n'] in ('GND','+3V3')
            continue
        kept.append(r)
    assert len(kept)==len(routes)-2
    return kept


if __name__=='__main__':
    N.scratch()
    if sys.argv[1:]==['sheet']:
        T.trial_sheet(pattern,part,SECTIONS)
    elif sys.argv[1:]==['board']:
        N.build_board('native.xml',sys.modules[__name__],copper())
    else:
        raise SystemExit('Use the isolated replay')
