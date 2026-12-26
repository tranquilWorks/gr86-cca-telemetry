"""Same oil topology using TE RU73X lands for the upper resistors only."""
from native import P, fields, one, props, scratch
import oil

NAME='OIL TE'
BODY='OIL_TRIAL_RU73X'
MPN='RU73X2A20KLTDF'
CODE='C4047073'
DOC='https://www.mouser.com/datasheet/3/2640/1/ENG_DS_1773270-1_A1.pdf'
EXTRA,ALL,NETS,REWIRE,BACK,POSITION,ALLOWED=(oil.EXTRA,oil.ALL,oil.NETS,
                                             oil.REWIRE,oil.BACK,oil.POSITION,oil.ALLOWED)
POSITION=dict(POSITION,R521=(74.87,39.3,0))
DRAW=oil.DRAW.copy()
clear=oil.clear


def trial_sheet():
    scratch()
    oil.trial_sheet()
    lib=P.parent/'libraries/RevB.pretty'
    first=lib/(oil.BODY+'.kicad_mod')
    doc=one(first.read_text(),'(footprint "'+oil.BODY+'"','(footprint "'+BODY+'"')
    doc=one(doc,'P2TC0805 trial. Vishay 53080 p2. 2.76 outer, 0.74 gap, 1.40 transverse',
            'RU73X2A trial. TE 1773270-1 A1. 3.00 outer, 1.00 gap, 1.35 transverse')
    assert doc.count('0.875 0) (size 1.01 1.4)')==2
    doc=doc.replace('0.875 0) (size 1.01 1.4)','1 0) (size 1 1.35)')
    (lib/(BODY+'.kicad_mod')).write_text(doc)
    sch=P.parent/'Oil_Pressure.kicad_sch'
    raw=sch.read_text()
    found=set()
    for line in raw.splitlines():
        if not line.startswith('(symbol (lib_id '):
            continue
        ref=props(line)['Reference']
        if ref not in oil.HI:
            continue
        found.add(ref)
        d=dict(MPN=MPN,SupplierMPN=MPN,LCSC=CODE,Manufacturer='TE Connectivity',
               Footprint='RevB:'+BODY,Datasheet=DOC,Height='0.65 mm maximum',
               ProcurementURL='https://jlcpcb.com/partdetail/'+CODE,
               Qualification='Unfitted oil input trial. Verify all drift and assembly limits.')
        raw=one(raw,line,fields(line,d))
    assert found==set(oil.HI)
    sch.write_text(raw)
