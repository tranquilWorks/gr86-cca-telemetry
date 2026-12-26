"""Unfitted U152 precharge qualification branch. No release files."""
from pathlib import Path
import json
import re
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import native as N

NAME='X UNDERVOLTAGE'
RESET='ISO_OK'
SENSE='ISO_SENSE'
TAP='ISO_TRIM'
CT='ISO_DELAY'
LOCAL='/Power_3V3/'
EN='3V3_ISO_ENABLE'
NETS=tuple(LOCAL+n for n in (RESET,SENSE,TAP,CT))
ALLOWED=(*NETS,EN,'+5V','GND')
EXTRA=('R186','R187','R188','R189','U155','C186','C187')
ALL=('R162','R163','C168',*EXTRA)
BACK=()
REWIRE={(r,p)for r in ALL for p in ('1','2')}
DRAW={'U155':'TPS3703E4080-Q1','R162':'53k6 0.1%','R163':'16k 0.01%',
      'R186':'10k 0.01%','R187':'2k 0.01%','R188':'120R 1%','R189':'4k53 0.1%',
      'C186':'100n X7R','C187':'270p C0G','C168':'1n5 C0G'}
EXPECTED={
    'U155':(LOCAL+SENSE,'+5V',LOCAL+CT,LOCAL+RESET,'GND',None),
    'R162':(LOCAL+RESET,EN),'R163':(EN,'GND'),'C168':(LOCAL+SENSE,'GND'),
    'C186':('+5V','GND'),'C187':(LOCAL+CT,'GND'),
    'R186':('+5V',LOCAL+SENSE),'R187':(LOCAL+SENSE,LOCAL+TAP),
    'R188':(LOCAL+TAP,'GND'),'R189':('+5V',LOCAL+RESET),
}
SETTINGS={
    'U155':('U202',107.95,247.65,'X undervoltage detector, E UV-only option. MR uses the internal pull-up. Verify POR and reverse transfer.'),
    'R186':('R185',36.83,233.68,'Sense X independently of U152 input and output.'),
    'R187':('R156',36.83,255.27,'Lower leg of ISO_SENSE. Include R188 and leakage.'),
    'R188':('R1111',36.83,269.24,'Trim the falling X threshold. Keep the ground local.'),
    'R189':('R811',143.51,231.14,'Bias the open-drain RESET output from X.'),
    'R162':('R808',38.1,93.98,'Drive U152.4 from the UV monitor through this leg.'),
    'R163':('R523',38.1,134.62,'Hold U152 off when X is absent. Check EN leakage and startup ambiguity.'),
    'C168':('C132',60.96,259.08,'Filter ISO_SENSE. This site no longer connects to EN.'),
    'C186':('C1414',58.42,231.14,'Local U155 supply bypass.'),
    'C187':('C135',156.21,261.62,'Set U155 reset delay. Verify pin capacitance and leakage.'),
}

def supplier(pn,code,url,value):
    return dict(MPN=pn,LCSC=code,SupplierMPN=pn,Datasheet=url,Value=value,
                ProcurementURL='https://jlcpcb.com/partdetail/'+code,
                ProcurementRoute='JLC_LIBRARY_RECHECK')

def identity(ref,syms):
    other,x,y,desc=SETTINGS[ref]
    data=N.props(syms[other])
    if ref in ('C168','C186'):
        data['Height']='1.0 mm review envelope'
    if ref=='R188':
        data['Height']='0.75 mm review envelope'
    if ref=='U155':
        data.update(supplier('TPS3703E4080DSERQ1','C1849511',
                  'https://www.ti.com/lit/ds/symlink/tps3703-q1.pdf','TPS3703E4080-Q1 /UV ONLY'))
    if ref=='C187':
        data.update(supplier('GCM1885C2A271FA16D','C3011694',
                  'https://www.lcsc.com/product-detail/C3011694.html','270p /100V C0G 1%'))
    data.update(Reference=ref,Description=desc,
                Qualification='Unfitted UV interlock. Engineering HOLD. Verify allocation and electrical limits.')
    return data

def trial_sheet():
    N.scratch()
    folder=Path('cad')
    sheet=folder/'Power_3V3.kicad_sch'
    rows=sheet.read_text().splitlines()
    assert rows[-1]==')'
    syms={N.props(line)['Reference']:line for p in folder.glob('*.kicad_sch')
          for line in p.read_text().splitlines() if line.startswith('(symbol (lib_id')}
    assert not set(EXTRA)&set(syms)
    root=re.search(r'\(path "([^"]+)"',syms['R162'])[1]
    # Match the existing drawing style. Reassign all pins by number from
    # TI SBVS344D table 6-1. The shared DSE footprint has no exposed pad.
    src=(folder/'Sensor_Recovery.kicad_sch').read_text().splitlines()
    lib,=[line for line in src if line.startswith('(symbol "H2:E920_U202"')]
    codes={'1':'1','2':'5','3':'6','4':'2','5':'3','6':'4'}
    lib=re.sub(r'\(number "([1-6])"',lambda m:'(number "'+codes[m[1]]+'"',
               lib.replace('E920_U202','E920_U155'))
    assert len(re.findall(r'\(number "[1-6]"',lib))==6
    hp=folder/'libraries/H2.kicad_sym'
    text=hp.read_text().rstrip()
    assert text.endswith(')') and 'E920_U155' not in text
    hp.write_text(text[:-1]+lib.replace('"H2:E920_U155"','"E920_U155"')+'\n)\n')
    add=[]
    for ref in ALL:
        other,x,y,_=SETTINGS[ref]
        if ref=='U155':
            s=N.copy_symbol(syms[other],ref,x,y).replace('E920_U202','E920_U155')
            s=re.sub(r'\(path "[^"]+"','(path "'+root+'"',s)
        elif ref in ('R162','R163','C168'):
            s=N.at(syms[ref],x,y)
        else:
            s=N.copy_symbol(syms['R162' if ref.startswith('R') else 'C168'],ref,x,y)
        ds=identity(ref,syms)
        if ref=='R163':
            s=N.one(s,'(property "Footprint"',f'(property "Height" "" (at {x} {y} 0) (effects (font (size 1 1)) (hide yes))) (property "Footprint"')
        assert set(N.props(s))==set(ds),(ref,set(N.props(s))^set(ds))
        s=N.fields(s,ds)
        s=re.sub(r'\(property private "Drawing" "[^"]+"','(property private "Drawing" "'+DRAW[ref]+'"',s)
        add.append(s)
    def label(name,x,y):
        add.append(f'(label "{name}" (at {x} {y} 0) (effects (font (size 1.2446 1.2446)) (justify left bottom)) (uuid "{N.uid(str((name,x,y)))}"))')
    def segment(*nodes):
        for p,q in zip(nodes,nodes[1:]):
            assert (p[0]==q[0])!=(p[1]==q[1])
            add.append(N.wire(*p,*q))
    def gnd(tag,x,y):
        g=next(l for l in rows if l.startswith('(symbol (lib_id "H2:Rail_GND"'))
        new='#PWR059'+tag
        assert new not in syms
        add.append(N.copy_symbol(g,new,x,y))
    # Retain the existing +5V input before R151 and the TP154 branch.
    # The bottom terminal of R162 stays on U152.4. Reuse the now free
    # C168 reference on the sense filter, never as another EN capacitor.
    segment((38.1,71.12),(38.1,76.2),(20.32,76.2),(20.32,222.25),
            (36.83,222.25),(58.42,222.25),(76.2,222.25),(143.51,222.25))
    segment((38.1,82.55),(38.1,88.9))
    label(RESET,38.1,82.55)
    segment((38.1,139.7),(38.1,142.24))
    segment((45.72,116.84),(76.2,116.84))
    segment((36.83,222.25),(36.83,228.6))
    segment((58.42,222.25),(58.42,226.06))
    segment((76.2,222.25),(76.2,240.03),(82.55,240.03))
    segment((58.42,236.22),(58.42,238.76))
    gnd('1',58.42,238.76)
    segment((143.51,222.25),(143.51,226.06))
    segment((143.51,236.22),(143.51,240.03))
    segment((133.35,240.03),(143.51,240.03),(153.67,240.03))
    label(RESET,153.67,240.03)
    segment((36.83,238.76),(36.83,247.65),(36.83,250.19))
    segment((36.83,247.65),(60.96,247.65),(82.55,247.65))
    label(SENSE,36.83,247.65)
    segment((60.96,247.65),(60.96,254.0))
    segment((36.83,260.35),(36.83,264.16))
    label(TAP,36.83,264.16)
    segment((133.35,247.65),(156.21,247.65),(156.21,256.54))
    label(CT,156.21,247.65)
    add.append(f'(no_connect (at 82.55 255.27) (uuid "{N.uid("MR-U155")}"))')
    segment((133.35,255.27),(140.97,255.27),(140.97,276.86))
    segment((36.83,274.32),(36.83,276.86),(60.96,276.86),(140.97,276.86),
            (156.21,276.86),(156.21,266.7))
    segment((60.96,264.16),(60.96,276.86),(60.96,279.4))
    gnd('2',60.96,279.4)
    for p in [(36.83,222.25),(58.42,222.25),(76.2,222.25),(143.51,240.03),
              (36.83,247.65),(60.96,247.65),(60.96,276.86),(140.97,276.86)]:
        add.append(N.dot(*p))
    remove={138,142,143,144,145,146,257,258,259,260}
    assert all(rows[i].startswith(('(wire ','(junction ')) for i in remove)
    assert rows[138].startswith('(wire (pts (xy 38.1 71.12) (xy 38.1 88.9)')
    # Relocate review notes to leave the new network in the main view.
    lines={
        86:(25.4,198.12,'X qualification before enabling U152   /   Unfitted trial'),
        87:(25.4,205.74,'U155 monitors +5V before R151. Leave MR open. C187 sets the delay.'),
        88:(25.4,209.677,'C159 ramps C162. Confirm X, Y, U152 EN, SNS and both current directions.'),
        89:(25.4,213.614,'U154 waits 140–560 ms after 3V3_ISO_IN and ISO_PG recover.'),
        90:(25.4,217.551,'R159, R166 and R167 set the gate and EN levels. Q153 then pulls down the Q152 gate.'),
        102:(204.47,331.47,None),103:(204.47,335.407,None),
        374:(204.47,344.17,None)}
    for i in range(375,380):
        lines[i]=(204.47,round(350.52+3.937*(i-375),3),None)
    for i,(x,y,note) in lines.items():
        assert rows[i].startswith('(text ')
        rows[i]=N.at(rows[i],x,y)
        if note:
            rows[i]=re.sub(r'^\(text "[^"]+"','(text "'+note+'"',rows[i])
    base=[]
    for i,line in enumerate(rows[:-1]):
        if i in remove or N.props(line).get('Reference') in ALL:
            continue
        if line=='(lib_symbols':
            base.extend((line,lib))
            continue
        base.append(line.replace('Main 3.3 V supply and controlled discharge',
                                 'Main 3.3 V supply   /   UV trial   /   DO NOT BUILD'))
    sheet.write_text('\n'.join(base+add+[')'])+'\n')
    root=folder/'GR86_Rev1.kicad_sch'
    root.write_text(N.one(root.read_text(),'(rev "B3-E9.20 / HOLD")',
                          '(rev "U155 TRIAL / DO NOT BUILD")'))

if __name__=='__main__':
    if sys.argv[1:]==['sheet']:
        trial_sheet()
    else:
        raise SystemExit('Use the UV trial driver.')
