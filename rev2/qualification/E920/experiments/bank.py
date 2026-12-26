"""Isolated automotive 400 nF array trial with identical 1206 parts."""
from pathlib import Path
import re
import launch
from native import P, copy_symbol, dot, fields, one, props, scratch, wire

NAME='FOUR C0G SITES'
BODY='GCM31_100n_TRIAL'
EXTRA=launch.EXTRA+('C1417','C1418')
ALL=launch.ALL+('C1417','C1418')
NETS=launch.NETS
REWIRE=launch.REWIRE
BACK=('C1409','C1416','C1417','C1418')
DRAW=dict(launch.DRAW,**{r:'100n 1%' for r in BACK})
ALLOWED=launch.ALLOWED
POSITION=dict(launch.POSITION,C1409=(40.80,69.38,0),C1416=(40.48,71.63,0),
              C1417=(40.48,73.88,0),C1418=(45.45,68.15,180))
MPN='GCM31C5C1H104FA16L'
CODE='C1864297'
DOC='https://www.mouser.com/datasheet/2/281/1/GCM31C5C1H104FA16_01A-3146160.pdf'


def library():
    scratch()
    lib=P.parent/'libraries/RevB.pretty'
    base='E912_TDK_C3216_683'
    item=(lib/(base+'.kicad_mod')).read_text()
    new='ENVELOPE_'+BODY
    model=P.parent/'models'
    box=(model/('ENVELOPE_'+base+'.step')).read_text()
    box=box.replace(base,BODY).replace('1.80000','1.70000').replace('0.95000','0.90000').replace('1.90000','1.80000')
    assert box.count('1.70000')==box.count('0.90000')==8 and box.count('1.80000')==4
    (model/(new+'.step')).write_text(box)
    # Pin 1 remains on the negative X side. The model is an upper envelope.
    for a,b in [('(at -1.6 0)','(at -1.5 0)'),('(at 1.6 0)','(at 1.5 0)'),
                ('(start -2.35 -1.2)','(start -2.25 -1.1)'),
                ('(end 2.35 1.2)','(end 2.25 1.1)')]:
        item=one(item,a,b)
    assert item.count('(size 1.1 1.45)')==2
    item=item.replace('(size 1.1 1.45)','(size 1.1 1.6)').replace(base,BODY)
    item=re.sub(r'\(descr .*','(descr "Murata GCM31 trial gap 1.9 mm. Lands 1.1 x 1.6 mm. Pin 1 at local -X.")',item)
    item=re.sub(r'\(tags .*','(tags "UNFITTED GCM31 C0G 1206")',item)
    (lib/(BODY+'.kicad_mod')).write_text(item)


def part(symbol):
    d=dict(Value='100n /50V C0G 1%',Manufacturer='Murata',Footprint='RevB:'+BODY,
           MPN=MPN,SupplierMPN=MPN,LCSC=CODE,Datasheet=DOC,Height='1.80 mm maximum',
           ProcurementRoute='JLC_LIBRARY_RECHECK',
           ProcurementURL='https://jlcpcb.com/partdetail/'+CODE,
           Description='One of four parallel feedforward capacitors. Check loop response and mounting.')
    return re.sub(r'\(property private "Drawing" "[^"]*"',
                  '(property private "Drawing" "100n 1%"',fields(symbol,d))


def trial_sheet():
    launch.trial_sheet()
    library()
    supply=P.parent/'Sensor_Supply.kicad_sch'
    a=supply.read_text()
    src={props(l)['Reference']:l for l in a.splitlines() if l.startswith('(symbol (lib_id ')}
    for r in BACK[:2]:
        a=one(a,src[r],part(src[r]))
    a=one(a,'C1409 and C1416 bypass the upper pair at high frequency.',
            'Four 100 nF C0G parts bypass the upper pair.')
    a=one(a,'(xy 365.76 124.46) (xy 401.32 124.46)','(xy 365.76 124.46) (xy 381 124.46)')
    extra=[wire(381,124.46,397.51,124.46),wire(397.51,124.46,401.32,124.46),
           wire(365.76,213.36,381,213.36),wire(381,213.36,397.51,213.36),dot(381,213.36)]
    for r,x in zip(BACK[2:],(381,397.51)):
        extra.extend([dot(x,124.46),wire(x,124.46,x,165.1),wire(x,175.26,x,213.36),
                      part(copy_symbol(src['C1409'],r,x,170.18))])
    assert a.endswith('\n)\n')
    supply.write_text(a[:-2]+'\n'.join(extra)+'\n)\n')
    recovery=P.parent/'Sensor_Recovery.kicad_sch'
    recovery.write_text(one(recovery.read_text(),'both feedforward capacitors','the feedforward bank'))


def clear(b,k,vec,xy):
    launch.clear(b,k,vec,xy)
