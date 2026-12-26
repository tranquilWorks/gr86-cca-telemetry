"""Unfitted U155 + U156 interlock. Split R125 and use the release divider as an inhibit."""
from pathlib import Path
import re
import sys

import parts as base
from parts import N

NAME='EARLY RELEASE'
MR='ISO_PERMIT'
SENSE='UV_TAP'
LOCAL='/Power_5V/'
MEASURE='UV_LEG'
NEW=('U156','R141','R142','C142')
SPLIT=('R125',*NEW)
ALL=base.ALL+SPLIT
DRAW=dict(base.DRAW,U156='TPS3710-Q1',R125='16k 0.01%',R141='3k09 0.1%',R142='53k6 0.1%',C142='100n X7R')
EXPECTED=dict(base.EXPECTED,U155=base.EXPECTED['U155'][:-1]+(MR,),
              U156=('GND','+5V','GND',LOCAL+MEASURE,'GND',MR),
              R142=(LOCAL+SENSE,LOCAL+MEASURE),R125=('5V_UV_RELEASE',LOCAL+SENSE),R141=(LOCAL+SENSE,'GND'),C142=('+5V','GND'))
PLAN={
    'U156':('U202','U202',509.27,215.9,'Monitor a divided 5V_UV_RELEASE. Drive only U155 MR. Verify propagation and brownout.'),
    'C142':('C1414','C138',444.5,220.98,'Local U156 supply bypass.'),
    'R125':('R523','R125',162.56,205.74,'Upper section of the original 19.1 kΩ release shunt. Verify the series limit with R141.'),
    'R142':('R808','R128',468.63,215.9,'Limit unpowered U156 sense current and preserve U123 release. Verify powered leakage and delay.'),
    'R141':('R183','R132',162.56,228.6,'U156 sense return. Keep the Kelvin return near the U123 reference.'),
}

def identity(ref,syms):
    part,_,x,y,note=PLAN[ref]
    data=N.props(syms[part])
    if ref=='C142':
        data['Height']='1.0 mm review envelope'
    if ref=='U156':
        data.update(base.supplier('TPS3710QDSERQ1','C2863756',
                 'https://www.ti.com/lit/ds/symlink/tps3710-q1.pdf','TPS3710-Q1 /0.4V'))
    if ref=='R141':
        data.update(base.supplier('RT0603BRD073K09L','C861371',
                 'https://www.lcsc.com/product-detail/C861371.html','3.09k /0.1% 25ppm'))
    data.update(Description=note,Reference=ref,
                Qualification='Unfitted U156. Engineering HOLD. Verify source, response and limits.')
    return data


def trial_sheet():
    base.trial_sheet()
    folder=Path('cad')
    pg3=folder/'Power_3V3.kicad_sch'
    pg5=folder/'Power_5V.kicad_sch'
    rows=pg5.read_text().splitlines()
    syms={N.props(line)['Reference']:line for path in folder.glob('*.kicad_sch')
          for line in path.read_text().splitlines() if line.startswith('(symbol (lib_id')}
    assert not set(NEW)&set(syms)
    root=re.search(r'\(path "([^"]+)"',syms['R125'])[1]
    proto=rows[86]
    assert proto.startswith('(global_label "5V_UV_RELEASE"')
    def global_permit(x,y,left=False):
        text=N.at(proto,x,y).replace('5V_UV_RELEASE',MR)
        text=re.sub(r'\(uuid "[^"]+"',f'(uuid "{N.uid(str((x,y,MR)))}"',text)
        if left:
            text=N.one(text,f'(global_label "{MR}" (shape bidirectional) (at {x} {y} 0)',
                       f'(global_label "{MR}" (shape bidirectional) (at {x} {y} 180)')
            text=text.replace('justify left','justify right')
        return text
    nc=f'(no_connect (at 82.55 255.27) (uuid "{N.uid("MR-U155")}"))'
    new=N.one(pg3.read_text(),nc,N.wire(82.55,255.27,80.01,255.27)+'\n'+global_permit(80.01,255.27,True))
    new=N.one(new,'Leave MR open.','U156 gates MR.')
    new=N.one(new,'MR uses the internal pull-up.','MR uses the internal pull-up and U156.')
    # KiCad cannot model the integrated bias with an input-only pin.
    # Show the passive pull-up at the receiver, retaining U156 OUT as OD.
    # Table 6-1 and §8.3.5 apply even when the drain is high impedance.
    # Independently require the exact receiver, driver and topology.
    def biased(s):
        a='(pin input line (at -25.4 -7.62 0) (length 5.08) (name "~{MR}"'
        b='(pin passive line (at -25.4 -7.62 0) (length 5.08) (name "~{MR} (internal pull-up)"'
        return N.one(s,a,b)
    new=biased(new)
    pg3.write_text(new)
    # TPS3710-Q1 pin functions, table 4-1. All three GND leads connected.
    src=(folder/'Sensor_Recovery.kicad_sch').read_text().splitlines()
    lib,=[line for line in src if line.startswith('(symbol "H2:E920_U202"')]
    codes={'4':'2','1':'4','3':'1','6':'6','5':'3','2':'5'}
    lib=re.sub(r'\(number "([1-6])"',lambda m:'(number "'+codes[m[1]]+'"',
               lib.replace('E920_U202','E920_U156'))
    lib=lib.replace('(pin input line (at -25.4 -7.62','(pin power_in line (at -25.4 -7.62')
    lib=lib.replace('(pin passive line (at 25.4 0.0','(pin power_in line (at 25.4 0.0')
    for pin in ('~{MR}','CT'):
        lib=N.one(lib,f'(name "{pin}"','(name "GND"')
    lib=N.one(lib,'(name "~{RESET}"','(name "OUT"')
    assert lib.count('(pin power_in line')==4 and lib.count('(name "GND"')==3
    hp=folder/'libraries/H2.kicad_sym'
    head,key,tail=hp.read_text().rstrip().partition('(symbol "E920_U155"')
    assert key
    text=head+key+biased(tail)
    assert text.endswith(')') and 'E920_U156' not in text
    hp.write_text(text[:-1]+lib.replace('"H2:E920_U156"','"E920_U156"')+'\n)\n')
    add=[]
    for ref in SPLIT:
        _,other,x,y,_=PLAN[ref]
        if ref=='R125':
            s=N.at(syms[ref],x,y)
            s=N.one(s,'(property "Footprint"',f'(property "Height" "" (at {x} {y} 0) (effects (font (size 1 1)) (hide yes))) (property "Footprint"')
        else:
            s=N.copy_symbol(syms[other],ref,x,y)
            if ref=='U156':
                s=re.sub(r'\(path "[^"]+"','(path "'+root+'"',s.replace('E920_U202','E920_U156'))
        d=identity(ref,syms)
        assert set(N.props(s))==set(d),(ref,set(N.props(s))^set(d))
        s=N.fields(s,d)
        s=re.sub(r'\(property private "Drawing" "[^"]+"','(property private "Drawing" "'+DRAW[ref]+'"',s)
        add.append(s)
    def label(name,x,y,orient=0):
        side='left' if orient==0 else 'right'
        add.append(f'(label "{name}" (at {x} {y} {orient}) (effects (font (size 1.2446 1.2446)) (justify {side} bottom)) (uuid "{N.uid(str((name,x,y)))}"))')
    def segment(*nodes):
        for a,b in zip(nodes,nodes[1:]):
            assert (a[0]==b[0])!=(a[1]==b[1])
            add.append(N.wire(*a,*b))
    def gnd(tag,x,y):
        g=next(l for l in rows if l.startswith('(symbol (lib_id "H2:Rail_GND"'))
        new='#PWR049'+tag
        assert new not in syms
        add.append(N.copy_symbol(g,new,x,y))
    segment((162.56,195.58),(162.56,200.66))
    segment((162.56,210.82),(162.56,217.17),(162.56,223.52))
    label(SENSE,162.56,217.17)
    segment((162.56,233.68),(162.56,236.22))
    add.append(global_permit(444.5,208.28,True).replace(MR,'+5V'))
    segment((444.5,215.9),(444.5,208.28),(483.87,208.28))
    segment((483.87,215.9),(473.71,215.9))
    label(MEASURE,483.87,215.9,180)
    segment((463.55,215.9),(458.47,215.9))
    label(SENSE,458.47,215.9,180)
    segment((483.87,223.52),(478.79,223.52),(478.79,233.68))
    segment((534.67,208.28),(544.83,208.28))
    add.append(global_permit(544.83,208.28))
    segment((534.67,215.9),(539.75,215.9),(539.75,223.52),(539.75,233.68))
    segment((534.67,223.52),(539.75,223.52))
    segment((444.5,226.06),(444.5,233.68),(478.79,233.68),(539.75,233.68))
    segment((478.79,233.68),(478.79,236.22))
    gnd('1',478.79,236.22)
    for point in [(539.75,223.52),(478.79,233.68)]:
        add.append(N.dot(*point))
    assert rows[412].startswith('(wire (pts (xy 162.56 195.58) (xy 162.56 207.01)')
    assert rows[413].startswith('(wire (pts (xy 162.56 217.17) (xy 162.56 236.22)')
    assert rows[-1]==')' and rows[57].startswith('(text "Output return"')
    for i,y,note in [(57,178.435,'U156   /   Early shutdown trial   /   DO NOT BUILD'),
                     (58,184.785,'Sense the release divider before waiting for X to fall.'),
                     (59,188.722,'R125 and R141 replace the single shunt. Verify the two ground references.'),
                     (60,247.65,'Retain both 47 mΩ returns at C131 and C136. Use TP123 as the local reference.'),
                     (61,251.587,'Check X, both supervisor outputs and reverse current during shutdown.')]:
        rows[i]=re.sub(r'^\(text "[^"]+"','(text "'+note+'"',N.at(rows[i],454.66,y))
    out=[]
    for i,line in enumerate(rows[:-1]):
        if i in (412,413) or N.props(line).get('Reference')=='R125':
            continue
        out.append(line)
        if line=='(lib_symbols':
            out.append(lib)
    pg5.write_text('\n'.join(out+add+[')'])+'\n')
    root=folder/'GR86_Rev1.kicad_sch'
    root.write_text(N.one(root.read_text(),'(rev "U155 TRIAL / DO NOT BUILD")',
                          '(rev "U155 AND U156 TRIAL / DO NOT BUILD")'))


if __name__=='__main__':
    if sys.argv[1:]==['sheet']:
        trial_sheet()
    else:
        raise SystemExit('Use the interlock trial driver.')
