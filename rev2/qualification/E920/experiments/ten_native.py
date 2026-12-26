"""Generate the unfitted high-retention bank on a private copy of issue 256."""
from pathlib import Path
from hashlib import sha256
import json
import re
import sys
import native as N

NAME='MIXED 1210'
NETS=()
FOOT='E920_TY_3225_TEN'
PART='MCAST32MSB7106KPNA01'
SOURCE='https://ds.yuden.co.jp/TYCOMPAS/ap/detail?pn='+PART+'&u=M'
EXTRA=('C180','C181','C182','C183','C213','C214','C215','C216','C817')
BASE=('C155','C156','C179','C201','C204','C803')
ALL=(*BASE,*EXTRA,'TP305')
BACK=('C155','C156','C182','C183','C215','C216','TP305')
POSITION={
 'C180':(21.515,20.10,0),'C181':(16.675,20.10,180),
 'C182':(20.04,18.635,90),'C183':(16.70,18.635,90),
 'C213':(81.20,-3.6,0),'C214':(81.20,-.1,0),
 'C215':(81.20,-3.6,0),'C216':(81.20,-.1,0),
 'C817':(74.70,73.5,-90),'TP305':(13.76,15.16,0)}
DRAW={r:'10u 25V' for r in (*BASE,*EXTRA)}
ALLOWED=('3V3_SOURCE','+3V3','SD_3V3','GND','OIL_EFUSE_OUT')
REWIRE=()
SECTIONS=[
 ('Power_3V3','3V3_SOURCE',BASE[:3],EXTRA[:4],213.36,365.76),
 ('ESP32','+3V3',BASE[3:5],EXTRA[4:8],29.21,364.49),
 ('Storage','SD_3V3',BASE[5:],EXTRA[8:],29.21,364.49),
]


def pattern():
    # Recreate the two symmetric factory DXF lands locally. Keep the
    # issued Fab, courtyard and body model. The paste is a hypothesis.
    root=Path('cad/libraries/RevB.pretty')
    base='C_1210_3225Metric'
    s=(root/(base+'.kicad_mod')).read_text()
    assert s.count('1.475 0) (size 1.15 2.7)')==2
    s=s.replace('"'+base+'"','"'+FOOT+'"')
    s=s.replace('1.475 0) (size 1.15 2.7)','1.50 0) (size 1 2.5)')
    s=s.replace('smd roundrect','smd rect').replace('(roundrect_rratio 0.217391)','(solder_mask_margin 0.05)')
    s=re.sub(r'  \(descr .*','  (descr "Taiyo Yuden 3225 trial, 2 mm gap and 1 x 2.5 mm terminals")',s,count=1)
    assert s.count('(solder_mask_margin 0.05)')==2
    (root/(FOOT+'.kicad_mod')).write_text(s)


def part(symbol):
    assert N.props(symbol)['MPN']=='MCAST32MSB7226KPNA01'
    d=dict(Value='10u /25V X7R 10%',Footprint='RevB:'+FOOT,MPN=PART,SupplierMPN=PART,LCSC='',Datasheet=SOURCE,
           ProcurementRoute='GLOBAL_UNCONFIRMED',ProcurementURL='',
           Qualification='Unfitted bank trial. No stock, allocation or release. HOLD.',
           Description='High-retention 1210 trial. Verify DC bias, dynamic impedance and aging.')
    s=N.fields(symbol,d)
    s,n=re.subn(r'\(property private "Drawing" "[^"]*"',
                '(property private "Drawing" "10u 25V"',s)
    assert n==1 and 'C5372271' not in s
    return s


def net_label(sheet,name,x,y):
    return (f'(global_label "{name}" (shape bidirectional) (at {x} {y} 0) '
            f'(effects (font (size 1.2446 1.2446)) (justify left)) '
            f'(uuid "{N.uid(sheet+str((name,x,y)))}"))')


def trial_sheet(pattern=pattern,part=part,SECTIONS=SECTIONS):
    N.scratch()
    pattern()
    for sheet,net,prior,extra,x,y in SECTIONS:
        dest=Path('cad')/(sheet+'.kicad_sch')
        lines=dest.read_text().splitlines()
        positions={}
        assert lines.pop()==')'
        for j,s in enumerate(lines):
            if s.startswith('(symbol '):
                ref=N.props(s).get('Reference')
                if ref in prior:
                    lines[j]=part(s)
                    positions[ref]=lines[j]
                if ref in EXTRA:
                    raise ValueError('reference collision '+ref)
        assert set(positions)==set(prior)
        # All added symbols use the sheet-local library and instance path.
        # Duplicate at a fresh UUID on the 50 mil drawing grid.
        for i,ref in enumerate(extra):
            xi=round(x+24.13*i,2)
            lines.append(N.copy_symbol(positions[prior[0]],ref,xi,y))
            for sg,n in ((-1,net),(1,'GND')):
                v=round(y+sg*10.16,2)
                lines.extend((N.wire(xi,round(y+sg*5.08,2),xi,v),net_label(sheet,n,xi,v)))
        title=f'Unfitted {net} bank  /  {len(prior)+len(extra)} x 10 uF  /  HOLD'
        lines.append(f'(text "{title}" (at {round(x+24.13*len(extra),3)} {y} 0) '
                     f'(effects (font (size 1.87 1.87) (bold yes) (color 0 99 93 1)) '
                     f'(justify left)) (uuid "{N.uid(sheet+title)}"))')
        dest.write_text('\n'.join(lines)+ '\n)\n')


def clear(b,k,vec,xy):
    # Empty schematic strings are encoded as "~" or None in the
    # intermediate XML. Retain the actual blank PCB fields.
    for name in ('Datasheet','Description'):
        b.FindFootprintByReference('TP305').SetField(name,'')
    changes=[]
    for t in list(b.GetTracks()):
        start,end=xy(t.GetStart()),xy(t.GetEnd())
        n=t.GetNetname()
        if isinstance(t,k.PCB_VIA):
            for a,z,q in [((18.5,17.52),(18.37,17.16),'GND'),((21.6,17.),(21.6,15.85),'OIL_EFUSE_OUT')]:
                if start==a:
                    assert n==q
                    t.SetPosition(vec(*z))
                    changes.append(q)
            continue
        layer=t.GetLayer()
        if layer==k.In2_Cu and n=='OIL_EFUSE_OUT' and (21.6,15.95) in (start,end):
            (t.SetStart if start==(21.6,15.95) else t.SetEnd)(vec(21.6,15.85))
            changes.append('resize')
        remove=None
        if layer==k.B_Cu and n=='GND':
            if {start,end} in ({(18.,19.5),(18.,18.02)},{(18.,18.02),(18.5,17.52)}):
                remove='TP305'
            elif all(77<x<81.1 and -7<y<.5 for x,y in (start,end)):
                remove='GND ear'
        elif n=='OIL_EFUSE_OUT' and layer==k.F_Cu and (21.6,16.6375) in (start,end):
            remove='output'
        elif n=='+3V3' and layer==k.In3_Cu and (78.88,.12) in (start,end):
            remove='ear'
        if remove:
            b.Delete(t)
            changes.append(remove)
    from collections import Counter
    assert Counter(changes)==Counter({'GND':1,'OIL_EFUSE_OUT':1,'TP305':2,'GND ear':12,'ear':2,'output':2,'resize':2}),changes
    for g in b.GetDrawings():
        if hasattr(g,'GetText') and g.GetText()=='305' and g.GetLayer()==k.B_SilkS:
            g.SetPosition(vec(13.91,17.12))
    for r,x,y in (('R307',18.70,15.44),('R806',75.10,67.23)):
        label=b.FindFootprintByReference(r).Reference()
        label.SetPosition(vec(x,y))
        label.SetTextAngle(k.EDA_ANGLE(0,k.DEGREES_T))


if __name__=='__main__':
    N.scratch()
    if sys.argv[1:]==['sheet']:
        trial_sheet()
    elif sys.argv[1:]==['board']:
        tracks=json.loads(Path(__file__).with_name('ten-routes.json').read_text())
        N.build_board('native.xml',sys.modules[__name__],tracks)
    else:
        raise SystemExit('Use the isolated bank replay')
