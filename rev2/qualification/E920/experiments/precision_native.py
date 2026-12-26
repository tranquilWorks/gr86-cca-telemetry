"""R415 thin film and manufacturer reflow geometry. Scratch build only."""
from pathlib import Path
import sys
import native as N

IDENTITY='2ecf97e2d19e2fa0d376e706878047230ca20ae0a0be51637e8ad88ba548cf64'
NAME='PRECISION 3R3'
NETS=EXTRA=ALLOWED=REWIRE=()
PART='TNPW08053R30DEEA'
FOOT='E920_TNPW_0805'
FAMILY=('R414','R911','R921','R931')
BASE=ALL=BACK=('R415',)+FAMILY
DRAW=dict(R415='3R3 0.5%',**{r:'1M 0.1%' for r in FAMILY})
POSITION={'R921':(66.7125,63.25,90)}


def trial_sheet():
    N.scratch()
    root=Path('cad/libraries/RevB.pretty')
    # Keep the larger generic 0805 review envelope on all five parts.
    land=(root/'E920_CRCW0805HP.kicad_mod').read_text()
    land=N.one(land,'REVIEW_E920_CRCW0805HP.step','REVIEW_E920_R_0805_2012Metric.step')
    land=N.one(land,'Vishay 20043 page 9 CRCW0805-HP e3 reflow.',
               'Vishay 28950 TNPW 0805 IPC reflow. Unfitted.')
    land=land.replace('E920_CRCW0805HP',FOOT)
    assert land.count('0.975 0)')==land.count('size 0.95 1.45')==2
    land=land.replace('0.975 0)','0.95 0)').replace('size 0.95 1.45','size 0.9 1.45')
    (root/(FOOT+'.kicad_mod')).write_text(land)
    seen=[]
    for sheet in ('GPS','Analog_Acquisition'):
        path=Path('cad')/(sheet+'.kicad_sch')
        lines=path.read_text().splitlines()
        for i,s in enumerate(lines):
            if not s.startswith('(symbol '):
                continue
            p=N.props(s)
            r=p.get('Reference')
            if r not in ALL:
                continue
            seen.append(r)
            update=dict(Footprint='RevB:'+FOOT)
            if r=='R415':
                assert p['MPN']=='CRCW08053R30FKEAHP'
                update.update(Value='3R3 /0.5%',MPN=PART,SupplierMPN=PART,LCSC='C3956729',
                              ProcurementURL='https://jlcpcb.com/partdetail/C3956729',
                              Datasheet='https://www.vishay.com/docs/28758/tnpw_e3.pdf',
                              Height='0.55 mm maximum',
                              Qualification='Unfitted HOLD. Confirm repetitive pulses, reflow, drift and film temperature.')
                s=N.one(s,'(property private "Drawing" "3R3 1% HP"',
                        '(property private "Drawing" "3R3 0.5%"')
            else:
                assert p['MPN']=='TNPW08051M00BEEA'
            lines[i]=N.fields(s,update)
        path.write_text('\n'.join(lines)+'\n')
    assert sorted(seen)==sorted(ALL)


def clear(b,k,vec,xy):
    cut=0
    for track in list(b.GetTracks()):
        if track.GetNetname()=='AUX2_SIGNAL_RAW' and xy(track.GetStart())==(66.75,64.1625):
            assert xy(track.GetEnd())==(66.7125,64.20)
            b.Delete(track)
            cut+=1
        elif track.GetNetname()=='AUX2_FILTER' and xy(track.GetEnd())==(66.75,62.3375):
            assert xy(track.GetStart())==(65.3075,60.895)
            track.SetEnd(vec(66.7125,62.30))
            cut+=1
    assert cut==2
    assert b.FindFootprintByReference('R415').GetFPIDAsString()=='RevB:'+FOOT


if __name__=='__main__':
    N.scratch()
    if sys.argv[1:]==['sheet']:
        trial_sheet()
    elif sys.argv[1:]==['board']:
        N.build_board('native.xml',sys.modules[__name__],[])
    else:
        raise SystemExit('Use the isolated precision replay')
