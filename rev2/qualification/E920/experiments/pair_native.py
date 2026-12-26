"""Second unfitted overlay. Apply only after the 21bc9228 mixed replay."""
from pathlib import Path
import json
import re
import sys
import native as N
import ten_native as T

IDENTITY='89a84d14fd86bf647f798fb77999c92c6d7bb5b17695e871160036bf6642ceb1'
NAME='GNSS CHARGE AND MIXED 1210'
NETS=()
PART='CGA4J1X7R1E335K125AC'
SOURCE='https://product.tdk.com/en/search/capacitor/ceramic/mlcc/info?part_no='+PART
EXTRA=('C184','C412')
BASE=('C151','C408')
ALL=(*BASE,*EXTRA,'C409')
BACK=(*BASE,'C409')
POSITION={'C184':(35.936,12.875,180),'C412':(41.915,-8.11,180)}
DRAW={r:'10u 25V' for r in (*BASE,*EXTRA)}
DRAW.update(C409='3u3 25V')
ALLOWED=('3V3_VIN','GPS_VIN','GND','+5V','3V3_BUCK_ENABLE','3V3_ISO_ENABLE')
REWIRE=()
SECTIONS=[('Power_3V3','3V3_VIN','C151','C184',29.21,365.76),
          ('GPS','GPS_VIN','C408','C412',29.21,364.49)]


def part(symbol):
    assert N.props(symbol)['MPN']=='CS2012X7R475K250NRE'
    d=dict(Value='3.3u /25V X7R 10%',Footprint='RevB:E920_CGA4',Manufacturer='TDK',
           MPN=PART,SupplierMPN=PART,LCSC='C3853302',Datasheet=SOURCE,
           ProcurementRoute='JLC_LIBRARY_RECHECK',ProcurementURL='https://jlcpcb.com/partdetail/C3853302',
           Qualification='Unfitted C409 trial. No allocation or release. HOLD.',
           Description='Verify mounted 1.5 to 5.148 uF, ESR, charge and disable tail at U405.5.')
    s=N.fields(symbol,d)
    s,n=re.subn(r'\(property private "Drawing" "[^"]*"',
                '(property private "Drawing" "3u3 25V"',s)
    assert n==1 and 'C513766' not in s
    return s


def trial_sheet():
    N.scratch()
    for sheet,net,prior,extra,x,y in SECTIONS:
        dest=Path('cad')/(sheet+'.kicad_sch')
        lines=dest.read_text().splitlines()
        source=None
        assert lines.pop()==')'
        for j,s in enumerate(lines):
            if s.startswith('(symbol '):
                ref=N.props(s).get('Reference')
                if ref==prior:
                    lines[j]=source=T.part(s)
                elif ref=='C409':
                    lines[j]=part(s)
                assert ref not in EXTRA
        assert source
        lines.append(N.copy_symbol(source,extra,x,y))
        for sg,n in ((-1,net),(1,'GND')):
            v=round(y+sg*10.16,2)
            lines.extend((N.wire(x,round(y+sg*5.08,2),x,v),T.net_label(sheet,n,x,v)))
        title=f'Unfitted {net} pair  /  {prior} + {extra}  /  HOLD'
        lines.append(f'(text "{title}" (at {round(x+24.13,3)} {y} 0) '
                     f'(effects (font (size 1.87 1.87) (bold yes) (color 0 99 93 1)) '
                     f'(justify left)) (uuid "{N.uid(sheet+title)}"))')
        dest.write_text('\n'.join(lines)+ '\n)\n')


def clear(b,k,vec,xy):
    f=b.FindFootprintByReference('R167')
    assert xy(f.GetPosition())==(39.,-8.)
    f.SetPosition(vec(37.965,-8.0))
    for r,p in (('C411',(37.895,-4.77)),('R163',(34.48,-5.605))):
        b.FindFootprintByReference(r).SetPosition(vec(*p))
    for g in list(b.GetDrawings()):
        if hasattr(g,'GetText') and g.GetText()=='405' and g.GetLayer()==k.F_SilkS:
            g.SetPosition(vec(38.53,9.03))
        if hasattr(g,'GetText') and g.GetText()=='+' and xy(g.GetPosition())==(44.5,-7.4):
            g.SetPosition(vec(45.01,-7.42))
    old={
        '+5V':[(37.78,10.655),(37.78,12.6),(38.015,12.835)],
        '3V3_BUCK_ENABLE':[(38.175,-8.)],
        '3V3_ISO_ENABLE':[(34.,-4.95)],
        'GND':[(39.825,-8.125),(37.4,-3.295)],
        'GPS_VIN':[(38.835,-6.53),(43.405,-6.53)],
    }
    vias={(36.645,-4.05):('GND',(36.365,-4.49)),
          (44.3207,-6.9744):('GND',(44.382,-6.982)),
          (40.50,-8.80):('GND',(39.414,-8.88)),
          (44.0258,-8.8195):('GND',(44.403,-8.940))}
    moved=[]
    removed=[]
    for t in list(b.GetTracks()):
        start,end=xy(t.GetStart()),xy(t.GetEnd())
        n=t.GetNetname()
        if isinstance(t,k.PCB_VIA):
            if start in vias:
                assert n==vias[start][0]
                t.SetPosition(vec(*vias[start][1]))
                moved.append(start)
        elif t.GetLayer()==k.F_Cu and (start in old.get(n,[]) or end in old.get(n,[])):
            removed.append(n)
            b.Delete(t)
    from collections import Counter
    assert len(moved)==4 and Counter(removed)==Counter({'+5V':4,'3V3_BUCK_ENABLE':1,
              '3V3_ISO_ENABLE':2,'GND':3,'GPS_VIN':3}),removed


if __name__=='__main__':
    N.scratch()
    if sys.argv[1:]==['sheet']:
        trial_sheet()
    elif sys.argv[1:]==['board']:
        tracks=json.loads(Path(__file__).with_name('pair-routes.json').read_text())
        N.build_board('native.xml',sys.modules[__name__],tracks)
    else:
        raise SystemExit('Use the isolated paired bypass replay')
