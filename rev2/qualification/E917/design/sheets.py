"""Generate the E9.17 KiCad 9 review sheets from the sealed E9.13 hierarchy.

One line per object as in the source. Preserve UUIDs of surviving components,
fields and sheet paths. Only create new symbols and nets inside the ECO.
"""
from pathlib import Path
from lands import patterns
import json, re, uuid, sys, shutil

OLD=Path(__file__).resolve().parents[2]/'E913'
SRC=OLD/'cad'
OUT=Path(sys.argv[1]).resolve()
assert not OUT.exists(), "Use a new scratch project"
shutil.copytree(SRC,OUT)
patterns(OUT)
def uid(key):
    return str(uuid.uuid5(uuid.NAMESPACE_URL,'gr86/e917/'+key))
def quote(s): return json.dumps(s,ensure_ascii=False)
parts=json.loads((OLD/'parts.json').read_text())
removed='R121 R124 C125 C126 U122 R129 R137 C130'.split()
for r in removed: del parts[r]
changed=set()
def setpart(ref,value,drawing,desc,*,copy=None,mpn=None,maker=None,fp=None,height=None,url=None,code=''):
    p=parts.get(ref,{})
    q=parts[ref]=dict(parts[copy] if copy else p)
    q.update(Reference=ref,Value=value,Drawing=drawing,Description=desc,id=p.get('id',uid(ref)),
             Qualification='E9.17 engineering HOLD. Verify exact suffix, allocation, placement, limits and first article.')
    if mpn:
        assert maker and url
        q.update(MPN=mpn,SupplierMPN=mpn,Manufacturer=maker,Datasheet=url,LCSC=code,
                 ProcurementRoute='JLC_LIBRARY_RECHECK' if code else 'JLC_GLOBAL',
                 ProcurementURL=('https://jlcpcb.com/partdetail/'+code if code else
                                 'https://jlcpcb.com/user-center/smtPrivateLibrary/orderParts/?global=1'))
    if fp: q['Footprint']='RevB:'+fp
    if height: q['Height']=str(height)+' mm review envelope'
    changed.add(ref)
def note(ref,desc):
    parts[ref].update(Description=desc)
    changed.add(ref)
ti='https://www.ti.com/lit/ds/symlink/'
tnpu='https://www.vishay.com/docs/28779/tnpue3.pdf'
setpart('U121','LM76002QRNPRQ1','LM76002-Q1  /  FPWM','500 kHz default RT open. VCC drives MODE. BIAS grounded. Ground thermal NC lands and solder EP31.',
        mpn='LM76002QRNPRQ1',maker='Texas Instruments',fp='E917_RNP0030',height=0.8,url=ti+'lm76002-q1.pdf',code='C2868071')
setpart('L121','18u /20% WE-HCI','18u  /  HCI 1365','7443551181. Confirm delayed current limit against hot differential L and fault saturation.',
        mpn='7443551181',maker='Würth Elektronik',fp='E917_WE_HCI1365',height=6.5,url='https://www.we-online.com/components/products/datasheet/7443551181.pdf')
setpart('C124','470n /16V X7R','470n 16V','Connect BOOT to SW at pins 6 and 5.',copy='C1101')
setpart('C137','2.2u /10V X7R','2.2u 10V','VCC bypass. Place at pin 8 with direct return.',copy='C168')
setpart('C138','22n /50V C0G 5%','22n C0G','External soft start. Check minimum discharge time and interrupted restarts.',copy='C123',
        mpn='C0805X223J5GECAUTO',maker='KEMET',url='https://jlcpcb.com/partdetail/KEMET-C0805X223J5GECAUTO/C2242693',code='C2242693',height=1.45)
setpart('R123','10k /0.05% 5ppm','10k 0.05%','Upper leg from local Kelvin sense. Separate from SW.',mpn='TNPU060310K0AZEN00',maker='Vishay',fp='R_0603_1608Metric',height=0.6,url=tnpu)
setpart('R122','2.49k /0.05% 5ppm','2.49k 0.05%','Lower leg in series with R138. Return to quiet AGND.',mpn='TNPU08052K49AZEN00',maker='Vishay',fp='R_0805_2012Metric',height=0.65,url=tnpu,code='C4006011')
setpart('R138','15R /0.1% 25ppm','15R 0.1%','Fixed series term in lower leg. Kelvin AGND.',copy='R126',mpn='RNCF0603BKE15R0',maker='SEI(Stackpole Elec)',url='https://jlcpcb.com/partdetail/SEI_Stackpole_Elec-RNCF0603BKE15R0/C2512384',code='C2512384',height=0.65)
setpart('R139','4.7k /1% 0.5W','4.7k 0.5W','Surge feed for U123 and OUTA pullup. Keep R133 upstream.',copy='R105',mpn='ESR18EZPF4701',maker='ROHM',url='https://jlcpcb.com/partdetail/C3994590',code='C3994590',height=0.75)
setpart('D122','24V Zener /SOD123F','24V','U123 bias clamp. Cathode at protected VDD. Verify surge waveform and lead inductance.',copy='D104',height=1.3,mpn='BZT52H-C24-QX',maker='Nexperia',url='https://www.nexperia.com/product/BZT52H-C24-Q')
for r,d in {'R132':'OUTA pullup from 5V_SUP_BIAS. Verify delayed input release.',
 'U123':'R139 and D122 protect VDD and OUTA bias. Sense 5V_VIN directly through R133.',
 'C133':'Protected supervisor bias bypass. Measure bias lag under fast input rises.',
 'D121':'Cathode to SW. Check capacitance, loss and ringing for FPWM.',
 'R169':'Top bulk divider. Q154 qualifies EN using RUN through R159.',
 'C127':'5V_SOURCE local ceramic pair with C128. Retain controlled lands.',
 'C128':'5V_SOURCE local ceramic pair with C127. Retain controlled lands.',
 'R412':'Series backup feed to PA1616D pin 4. Measure current in both directions.',
 'R401':'Isolates U403 only. U405 charges from switched 3V3_VIN.'}.items():note(r,d)
setpart('Q154','DMN2056U /RUN INTERLOCK','DMN2056U','Gate from RUN after R159. Drain at R169, source at U153 EN. R170 holds EN low when off.',copy='Q153')
setpart('C407','470mF /5.4V EDLC','470mF 5.4V','Factory rear install after SMT. Lead 1 positive to GPS_STORE. Confirm height, retention, vent, insertion and shipping.',mpn='PHV-5R4V474-R',maker='Eaton',fp='E917_PHV474',height=14.5,url='https://www.eaton.com/content/dam/eaton/products/electronic-components/resources/data-sheet/eaton-phv-supercapacitors-cylindrical-pack-data-sheet.pdf')
setpart('U405','TPS70936DBVR','TPS70936DBVR','3.6 V GNSS charger from 3V3_VIN. EN shared with U151. Check reverse leakage to the isolated feed.',copy='U403',mpn='TPS70936DBVR',maker='Texas Instruments',url=ti+'tps709.pdf',code='C92247')
setpart('C408','1u /16V X7R','1u 16V','Local input at U405.1.',copy='C153')
setpart('C409','4.7u /25V X7R','4.7u 25V','Local output at U405.5. Check effective capacitance and ESR.',copy='C402')
setpart('R413','180R /1% 0.25W','180R 0.25W','Charge limit for C407. Check startup, reverse current, fault temperature and duty.',copy='R105',mpn='RC1206FR-07180RL',maker='Yageo',url='https://www.yageogroup.com/component-documentation/download/specsheet/RC1206FR-07180RL',code='C137380',height=0.75)
for ref in ['C132','C134']:
    setpart(ref,'470p /50V C0G 5%','470p C0G','Fast undervoltage response. Check filtering and EN tracking on abrupt losses.',copy='C135')
setpart('C135','22p /50V C0G 5%','22p C0G','Fast hysteresis feedforward for R135. Verify sense noise.',copy='C132',
        height=1.0,mpn='GRM1885C1H220JA01D',maker='Murata',url='https://www.lcsc.com/product-detail/C77031.html',code='C77031')
setpart('C139','22p /50V C0G 5%','22p C0G','Loop feedforward across upper feedback resistor. Require measured phase and gain margin.',copy='C135')
parts['C407']['LCSC']='C2620686'
parts['C407']['ProcurementURL']='https://item.szlcsc.com/2712583.html'
parts['C407']['ProcurementRoute']='JLC_INTAKE_UNCONFIRMED'
for p in parts.values():
    for field in ['Qualification','Description']:
        if field in p:p[field]=p[field].replace('E9.13 engineering','E9.17 engineering')
lib={}
base={}
for path in SRC.glob('*.kicad_sch'):
    for line in path.read_text().splitlines():
        if line.startswith('(symbol "'):lib[line.split('"')[1]]=line
        if line.startswith('(symbol (lib_id'):
            base[re.search('Reference" "([^"]+)',line)[1]]=line
def make_ic(name,hx,hy,pins):
    key='H2:'+name
    header=f'(symbol "{key}" (pin_names (offset 1.27)) (in_bom yes) (on_board yes) '
    for n,v in [('Reference',name[0] if name.startswith('Q') else 'U'),('Value',name),('Footprint',''),('Datasheet','')]:
        header+=f'(property "{n}" "{v}" (at 0 0 0) (effects (font (size 1.524 1.524)) (hide yes))) '
    header+=f'(symbol "{name}_0_1" (rectangle (start {-hx} {hy}) (end {hx} {-hy}) (stroke (width 0.29) (type default)) (fill (type background)))) (symbol "{name}_1_1" '
    for num,side,dy,label,role in pins:
        header+=f'(pin {role} line (at {round(side*(hx+5.08),4)} {round(dy,4)} {0 if side<0 else 180}) (length 5.08) (name "{label}" (effects (font (size 1.47 1.47)))) (number "{num}" (effects (font (size 1.25 1.25))))) '
    lib[key]=header+'))'
    return key
left=[(20,76.2,'PVIN','power_in'),(21,81.28,'PVIN','power_in'),(22,86.36,'PVIN','power_in'),
 (8,106.68,'VCC','power_out'),(17,114.3,'SYNC/MODE','input'),(11,139.7,'SS/TRK','passive'),(10,160.02,'RT','passive'),
 (9,172.72,'BIAS','passive'),(18,195.58,'EN','input'),(24,210.82,'PGND','power_in'),(25,217.17,'PGND','power_in'),(26,223.52,'PGND','power_in')]
right=[(6,60.96,'BOOT','passive')]+[(i,81.28+i*5.08,'SW','passive') for i in range(1,6)]
right+=[(i,116.84+j*5.08,'NC / GND','passive')for j,i in enumerate([7,19,23,27,28,29,30])]
right+=[(12,172.72,'FB','input'),(13,187.96,'AGND','power_in'),(14,194.31,'AGND','power_in'),(15,200.66,'AGND','power_in'),(31,207.01,'EP / GND','power_in'),(16,223.52,'PGOOD','open_collector')]
assert sorted([v[0] for v in left+right])==list(range(1,32))
buck=make_ic('LM76002_RNP_E917',30.48,86.36,[(i,s,142.24-y,l,r) for s,rows in ((-1,left),(1,right)) for i,y,l,r in rows])
ldo='H2:TPS70936_E917'
lib[ldo]=lib['H2:TPS70933_E912'].replace('TPS70933_E912','TPS70936_E917')
newlibs=[buck,ldo]
def num(x):return str(round(x,5))
def ref_of(line):return re.search('Reference" "([^"]+)',line)[1]
def xy(line):
    return [tuple(map(float,m)) for m in re.findall(r'\((?:xy|at) ([-.\d]+) ([-.\d]+)',line)]
def add(line): extra.append(line)
def wire(x,y,a,b):
    assert (x==a) != (y==b),(x,y,a,b)
    add(f'(wire (pts (xy {x} {y}) (xy {a} {b})) (stroke (width 0.23) (type default)) (uuid "{uid(sheet+str((x,y,a,b)))}"))')
def junction(x,y):
    add(f'(junction (at {x} {y}) (diameter 1.02) (color 0 0 0 0) (uuid "{uid(sheet+"junction"+str((x,y)))}"))')
def nc(x,y):add(f'(no_connect (at {x} {y}) (uuid "{uid(sheet+"nc"+str((x,y)))}"))')
def label(s,x,y,local=False,reverse=False):
    typ='label' if local else 'global_label'
    shape='' if local else ' (shape bidirectional)'
    add(f'({typ} "{s}"{shape} (at {x} {y} {180 if reverse else 0}) (effects (font (size 1.2446 1.2446)) (justify {"right" if reverse else "left"})) (uuid "{uid(sheet+s+str((x,y)))}"))')
def text(s,x,y,title=False,size=None):
    sz=size or (2.65 if title else 1.87)
    color='0 99 93' if title else '22 49 65'
    add(f'(text {quote(s)} (at {x} {y} 0) (effects (font (size {sz} {sz}) {"(bold yes)" if title else ""} (color {color} 1)) (justify left)) (uuid "{uid(sheet+"text"+str((x,y)))}"))')
def mark(src,ref,x,y):
    line=base[src]
    a,b=xy(line)[0]
    line=re.sub(r'\(at ([-.\d]+) ([-.\d]+) ',lambda m:f'(at {num(x+float(m[1])-a)} {num(y+float(m[2])-b)} ',line)
    line=re.sub(r'\(uuid "([^"]+)"',lambda m:'(uuid "'+uid(ref+m[1])+'"',line)
    add(line.replace('"'+src+'"','"'+ref+'"'))
def ground(n,x,y):mark(power_ref,'#PWR'+str(page)+'8'+str(n).zfill(2),x,y)
def instance(r,key,x,y,style='v',dy=0,dx=0):
    p=parts[r]
    libs.add(key)
    s=f'(symbol (lib_id "{key}") (at {x} {y} 0) (unit 1) (in_bom yes) (on_board yes) (dnp no) (uuid "{p["id"]}") '
    off,offset,align={'v':(2.65,0,'(justify left)'), 'vl':(-2.65,0,'(justify right)'), 'h':(0,-4.6,''), 'ic':(0,-90.15,''),'ldo':(0,-24.7,''),'fet':(0,-18.6,'')}[style]
    for n in ['Reference','Value','Drawing','Footprint','Datasheet','MPN','Manufacturer','Height','Assembly','SupplierMPN','LCSC','ProcurementRoute','ProcurementURL','Description','Qualification']:
        if n not in p: continue
        k='private ' if n=='Drawing' else ''
        if n in ['Reference','Drawing']:
            xp=num(x+off+dx);yp=num(y+offset+dy+(-1.66 if n=='Reference' else 1.66))
            spec='(size 1.8669 1.8669) (bold yes)' if n=='Reference' else '(size 1.59 1.59)'
            s+=f'(property {k}"{n}" {quote(p[n])} (at {xp} {yp} 0) (effects (font {spec} (color 22 49 65 1)) {align})) '
        else:s+=f'(property "{n}" {quote(p[n])} (at {x} {y} 0) (effects (font (size 1.524 1.524)) (hide yes))) '
    for i in re.findall(r'\(number "(\d+)"',lib[key]):
        s+=f'(pin "{i}" (uuid "{uid(r+"."+i)}")) '
    add(s+f'(instances (project "GR86_Rev1" (path "{path_id}" (reference "{r}") (unit 1)))))')
def trunk(x,piny,ys):
    for i,y in enumerate(ys):
        wire(x,y,piny,y)
        if i:wire(x,ys[i-1],x,y)
        if 0<i<len(ys)-1:junction(x,y)
def cap(r,x,y,style='v'):instance(r,'H2:C_c0ebb9c',x,y,style)
def res(r,x,y,style='v'):instance(r,'H2:R_e1a86e8' if style=='h' else 'H2:R_5d114dc',x,y,style)
def field(line,name,val):
    return re.sub(r'(\(property (?:private )?"'+name+r'" )"[^"]*"',lambda m:m[1]+quote(val),line)

pm='H2:DMG2305UX_E917'
ps=lib['H2:DMN2056U_E912'].replace('DMN2056U_E912','DMG2305UX_E917')
ps=ps.replace('(xy 2.54 -3.175) (xy 2.54 0)','(xy 2.54 3.175) (xy 2.54 0)')
ps=ps.replace('(xy 1.143 0.8128) (xy -0.381 0) (xy 1.143 -0.8128) (xy 1.143 0.8128)','(xy -0.381 0.8128) (xy 1.143 0) (xy -0.381 -0.8128) (xy -0.381 0.8128)')
for a,b in [('"D"','"S"'),('"2"','"3"')]:
    ps=ps.replace(a,'_TEMP_').replace(b,a).replace('_TEMP_',b)
lib[pm]=ps
newlibs.append(pm)
setpart('Q155','DMG2305UX-7 /CHARGE BYPASS','DMG2305UX', 'P-channel charge bypass. Source 2 at damped input. Gate 1 driven by U155 and R172. Body diode returns charge from C206 toward R158.',copy='Q153',mpn='DMG2305UX-7',maker='Diodes Incorporated',url='https://www.diodes.com/datasheet/download/DMG2305UX.pdf',code='C150470')
setpart('R158','4.7R /1% BULK DAMPING','4.7R 1%','Current observation and startup damping. Measure both ends of R158. See E917 traffic tests.',copy='R165')
setpart('R171','330R /1%','330R','Series recharge limit after precharge. Require 20 ms dwell and no traffic excursions.',copy='R166',mpn='CRCW0603330RFKEA',maker='Vishay',url='https://www.vishay.com/docs/20035/dcrcwe3.pdf',code='C844926')
setpart('R412','330R /1%','330R 1%','PA1616D backup feed. Confirm retention with 330 ohm limiting the pin-short load.',copy='R171',fp='R_0603_1608Metric')
setpart('R172','100k /1%','100k','Open-drain pullup for U155. Keep gate high after precharge.',copy='R407')
setpart('Q156','DMN2056U /RESERVOIR RESET','DMN2056U','Switched C206 discharge on PG loss. Verify Q152 timing with shared gate, no overlap and dwell on rapid restart.',copy='Q153')
setpart('R173','4.7R /1% RESET DUMP','4.7R 1%','Pulse load on Q156 drain to discharge the reservoir on shutdown. Confirm pulse rating and stuck-on fault.',copy='R165')
setpart('U155','TPS3808E-Q1 3.07V RESET','TPS3808E-Q1','Independent precharge qualification. CT open, SENSE at R158. U202 reset remains independent.',copy='U202')
setpart('C169','100n /50V X7R','100n 50V','Local VDD bypass for the bulk-charge supervisor U155.',copy='C158')
note('R168','Bleed on damped side of R171. Verify residual voltage across both nodes.')
note('C206','Positive terminal at 3V3_BULK_RESERVOIR after R171 and Q155.')
note('U153','RUN-qualified reservoir switch. Verify reverse cutoff after EN falls, CT reset and partial restarts.')

def rail5(lines):
    for l in lines:
        if l.startswith('(symbol (lib_id') and ref_of(l) in removed+['U121','C124','L121','R122','R123','C132','C134','C135','#PWR04006','#PWR04009']:continue
        if l.startswith('(global_label') and any('"' +k+ '"' in l for k in ['5V_RON','5V_RIPPLE','5V_SHUNT_ANODE']):continue
        if l.startswith('(global_label "5V_SOURCE"') and xy(l)[0][0]==439.42:continue
        if l.startswith('(no_connect') and xy(l)[0][0]>300:continue
        if l.startswith(('(wire','(junction')):
            pts=xy(l);x,y=pts[0]
            if (x,y) in [(200.66,124.46),(200.66,152.4),(208.28,124.46)]:continue
            if l.startswith('(wire'):
                if (x,y) in [(63.5,142.24),(152.4,142.24),(35.56,142.24)]:continue
                if (x,y)==(302.26,86.36) and pts[1][0]==314.96:continue
                if (x,y) in [(167.64,86.36),(299.72,86.36)] and pts[1][0] in (228.6,302.26): continue
                if (x,y) in [(220.98,210.82),(220.98,223.52)] and pts[1][0]==220.98 and y==210.82:continue
                if (x,y) in [(63.5,142.24),(66.04,142.24),(35.56,142.24)] and pts[1][1]==142.24:continue
                if (x,y)==(314.96,172.72) or (x,y)==(314.96,220.98):continue
                if (x,y)==(320.04,86.36) and pts[1][1]==86.36:continue
            elif (x,y) in [(66.04,142.24),(63.5,142.24)]:continue
            if 340<=x<=467.36 and (y>=100 and y<254 or (y==86.36 and x in (340.36,365.76,444.5))):continue
        yield l
    instance('U121',buck,264.16,142.24,'ic')
    instance('L121','H2:L_d9dd250',350.52,86.36,'h')
    cap('C124',320.04,73.66)
    cap('C132',210.82,220.98,'vl')
    cap('C134',58.42,223.52)
    instance('C135','H2:C_af12b1c',114.3,287.02,'h')
    # Input and SW busses. Pins are separate, with explicit dots on the native conductors.
    wire(167.64,86.36,220.98,86.36)
    trunk(220.98,228.6,[76.2,81.28,86.36]);junction(220.98,86.36)
    wire(302.26,86.36,299.72,86.36)
    trunk(307.34,299.72,[91.44,96.52,101.6,106.68])
    wire(307.34,86.36,307.34,91.44);junction(307.34,91.44)
    # Split the existing high-current bus at the new tap.
    wire(302.26,86.36,307.34,86.36);junction(307.34,86.36);wire(307.34,86.36,314.96,86.36)
    wire(320.04,86.36,345.44,86.36)
    wire(355.6,86.36,365.76,86.36);wire(365.76,86.36,411.48,86.36);junction(365.76,86.36)
    wire(411.48,86.36,454.66,86.36);junction(411.48,86.36)
    # MODE is driven by VCC only. Do not source any other load.
    cap('C137',198.12,119.38,'vl')
    wire(198.12,106.68,198.12,114.3);wire(198.12,106.68,215.9,106.68);wire(215.9,106.68,228.6,106.68)
    wire(215.9,106.68,215.9,114.3);wire(215.9,114.3,228.6,114.3);junction(215.9,106.68)
    wire(198.12,106.68,198.12,102.87);junction(198.12,106.68);label('5V_VCC',198.12,102.87)
    ground(1,198.12,127);wire(198.12,124.46,198.12,127)
    cap('C138',193.04,152.4)
    wire(193.04,139.7,193.04,147.32);wire(193.04,139.7,228.6,139.7)
    label('5V_SS',193.04,139.7,reverse=True)
    wire(193.04,157.48,193.04,160.02);ground(2,193.04,160.02)
    nc(228.6,160.02);wire(228.6,172.72,220.98,172.72);wire(220.98,172.72,220.98,175.26);ground(3,220.98,175.26)
    wire(220.98,210.82,220.98,217.17);wire(220.98,217.17,220.98,223.52)
    wire(220.98,217.17,228.6,217.17);junction(220.98,217.17)
    trunk(307.34,299.72,[116.84,121.92,127,132.08,137.16,142.24,147.32])
    wire(307.34,147.32,307.34,149.86);junction(307.34,147.32);ground(4,307.34,149.86)
    trunk(307.34,299.72,[187.96,194.31,200.66,207.01])
    wire(307.34,207.01,307.34,209.55);junction(307.34,207.01);ground(5,307.34,209.55)
    # Independent feed for the monitor. The sense divider stays on the converter input.
    wire(35.56,142.24,66.04,142.24)
    res('R139',49.53,154.94,'h')
    wire(35.56,142.24,35.56,154.94);wire(35.56,154.94,44.45,154.94);junction(35.56,154.94)
    wire(54.61,154.94,63.5,154.94);junction(63.5,154.94)
    wire(35.56,154.94,35.56,162.56)
    wire(63.5,154.94,63.5,162.56)
    wire(63.5,154.94,63.5,149.86)
    wire(63.5,149.86,83.82,149.86);wire(83.82,149.86,152.4,149.86)
    wire(152.4,149.86,152.4,162.56)
    instance('D122','H2:D_Zener_cbaf02f',175.26,167.64)
    wire(152.4,149.86,175.26,149.86);junction(152.4,149.86);wire(175.26,149.86,175.26,162.56)
    ground(6,175.26,175.26);wire(175.26,172.72,175.26,175.26)
    label('5V_SUP_BIAS',83.82,146.05);wire(83.82,146.05,83.82,149.86);junction(83.82,149.86)
    mark('#FLG2','#FLG401',152.4,149.86)
    # Low impedance Kelvin sense, split lower leg and compensation.
    cap('C139',365.76,134.62)
    res('R123',411.48,134.62)
    for x in [365.76,411.48]:
        wire(x,86.36,x,129.54);wire(x,139.7,x,172.72);junction(x,172.72)
    wire(314.96,172.72,365.76,172.72);wire(365.76,172.72,411.48,172.72)
    res('R122',411.48,198.12);res('R138',411.48,231.14)
    wire(411.48,172.72,411.48,193.04);wire(411.48,203.2,411.48,215.9)
    wire(411.48,215.9,411.48,226.06);wire(411.48,215.9,419.1,215.9);junction(411.48,215.9)
    label('5V_FB_TRIM',419.1,215.9)
    wire(411.48,236.22,411.48,238.76);ground(7,411.48,238.76)
    text('Control and startup',203.2,45.72,True)
    text('Sense before R128',370.84,100.33,size=1.75)
    text('C139 shapes the loop.',339.09,194.31)
    text('Keep FB clear of SW and BOOT.',339.09,199.39)
    text('Return R138 to AGND.',339.09,204.47)
    text('Pin 10 open  /  500 kHz',176.53,181.61)
    text('Capture VCC, SS and EN together.',176.53,186.69)
    text('U123 bias and OUTA pull-up',78.74,135.89,True)
    text('Verify 36 V operating ceiling at pin 5.',78.74,140.97)

def rail3(lines):
    for l in lines:
        if l.startswith('(symbol (lib_id') and ref_of(l) in ['R169','R158','R168','C206','#PWR05020']:continue
        if l.startswith('(text ') and xy(l)[0][0]==490.22:continue
        if l.startswith('(text ') and xy(l)[0][0]==25.4 and 230<xy(l)[0][1]<275:
            l=re.sub(r'\(at 25.4 ([0-9.]+) ',lambda m:'(at 25.4 '+num(float(m[1])+96.52)+' ',l)
        if l.startswith('(rectangle (start 17.78 287.02)'):continue
        if l.startswith('(text ') and xy(l)[0][0]==25.4 and 298<xy(l)[0][1]<335:
            l=re.sub(r'\(at 25.4 ([0-9.]+) ',lambda m:'(at 25.4 '+num(float(m[1])-8)+' ',l)
        if l.startswith('(global_label "3V3_BULK_DAMPED"'):continue
        if l.startswith(('(wire','(junction')):
            p=xy(l);x,y=p[0]
            if x==358.14 and (y==281.94 or (y==256.54 and len(p)==2 and p[1][0]==358.14)):continue
            if x>=528 and y>=250:continue
        yield l
    # Discharge the retained reservoir on a loss of PG, separately from Q152.
    instance('Q156','H2:DMN2056U_E912',170.18,214.63,'fet',dy=10.2,dx=-7)
    res('R173',182.88,194.31,'vl')
    label('3V3_BULK_RESERVOIR',182.88,187.96,reverse=True)
    wire(182.88,187.96,182.88,189.23)
    wire(182.88,199.39,182.88,201.93);wire(182.88,201.93,182.88,204.47)
    wire(182.88,201.93,153.67,201.93);junction(182.88,201.93)
    label('3V3_BULK_DISCHARGE',153.67,201.93,reverse=True)
    label('3V3_DISCHARGE_GATE',157.48,214.63,reverse=True)
    wire(182.88,224.79,182.88,227.33);ground(6,182.88,227.33)
    text('Verify that Q156 discharges C206 before U153 restarts.',25.4,354.33)
    res('R169',358.14,264.16)
    wire(358.14,256.54,358.14,259.08);wire(358.14,269.24,358.14,270.51)
    wire(358.14,270.51,358.14,271.78);wire(358.14,270.51,363.22,270.51);junction(358.14,270.51)
    label('3V3_BULK_ARM',363.22,270.51)
    instance('Q154','H2:DMN2056U_E912',345.44,281.94,'fet',dy=1)
    wire(358.14,292.1,358.14,294.64)
    wire(332.74,281.94,332.74,306.07);label('3V3_ENABLE',332.74,306.07,reverse=True)
    # Local precharge detector. Do not use the MCU reset line to drive the gate.
    instance('U155','H2:TPS3808EG33_Q1_9a9519f',101.6,256.54,'ic',dy=59)
    mark('#PWR05012','#PWR05804',36.83,233.68)
    wire(36.83,233.68,36.83,236.22);wire(36.83,236.22,67.31,236.22)
    wire(36.83,236.22,36.83,251.46);junction(36.83,236.22)
    wire(36.83,251.46,67.31,251.46);junction(36.83,251.46)
    cap('C169',36.83,266.7)
    wire(36.83,251.46,36.83,261.62);wire(36.83,271.78,36.83,276.86)
    wire(36.83,276.86,67.31,276.86);junction(36.83,276.86)
    wire(36.83,276.86,36.83,279.4);ground(3,36.83,279.4)
    label('3V3_BULK_DAMPED',64.77,243.84,reverse=True);wire(64.77,243.84,67.31,243.84)
    nc(67.31,264.16)
    wire(135.89,254,140.97,254);label('3V3_BULK_GATE',140.97,254)
    text('CT open',52.07,264.16)
    text('Precharge control',135,232.41,True)
    text('U155 senses R158.2.',133,240.03)
    text('U202 stays independent.',133,245.11)
    res('R158',523.24,256.54,'h')
    wire(528.32,256.54,535.94,256.54);wire(535.94,256.54,551.18,256.54)
    wire(551.18,256.54,568.96,256.54);junction(535.94,256.54);junction(551.18,256.54)
    label('3V3_BULK_DAMPED',535.94,252.73);wire(535.94,256.54,535.94,252.73)
    res('R168',568.96,276.86,'vl');wire(568.96,256.54,568.96,271.78)
    ground(2,568.96,287.02);wire(568.96,281.94,568.96,287.02)
    instance('Q155',pm,523.24,287.02,'fet')
    wire(535.94,256.54,535.94,276.86);wire(535.94,297.18,535.94,304.8)
    res('R171',551.18,287.02,'vl');wire(551.18,256.54,551.18,281.94)
    wire(551.18,292.1,551.18,304.8);wire(535.94,304.8,541.02,304.8);wire(541.02,304.8,551.18,304.8)
    wire(535.94,304.8,535.94,317.5);junction(535.94,304.8)
    label('3V3_BULK_RESERVOIR',541.02,309.88,reverse=False)
    wire(541.02,304.8,541.02,309.88);junction(541.02,304.8)
    instance('C206','H2:C_89076e6',535.94,322.58)
    ground(1,535.94,330.2);wire(535.94,327.66,535.94,330.2)
    res('R172',505.46,287.02,'h')
    wire(500.38,287.02,495.3,287.02);wire(495.3,287.02,495.3,274.32)
    mark('#PWR05012','#PWR05805',495.3,274.32)
    label('3V3_BULK_GATE',510.54,302.26);wire(510.54,287.02,510.54,302.26);junction(510.54,287.02)
    text('Q154 blocks EN when RUN falls. Check both sides of R158 and the voltage at C206.',353.06,241.3)
    text('U155 ends precharge. Check for backfeed.',353.06,246.38)
    text('Traffic limit',360.68,353.06,True)
    text('Allow 20 ms below 5 mA total and 0.5 mA incremental before writing. Both limits apply throughout traffic.',360.68,360.68)
    text('Capture RUN, EN, CT, RESET, the branch current, C206 voltage and the SD bus on one timebase.',360.68,365.76)

def gps(lines):
    for l in lines:
        if l.startswith('(symbol (lib_id') and ref_of(l) in ['C407','R412']:continue
        if l.startswith('(text ') and xy(l)[0][0]==25.4 and 240<xy(l)[0][1]<320:continue
        yield l
    res('R412',165.1,200.66,'h')
    instance('C407','H2:C_Polarized_89076e6',143.51,210.82)
    text('Controlled backup charge',25.4,236.22,True)
    text('Fit C407 on the rear after reflow. Verify polarity and vent clearance.',26.67,306.07)
    text('Measure VBACKUP at C406 and bidirectional current through R412.',26.67,311.15)
    text('Retain time for 1,800 s after 300 s from empty. Check reacquisition.',26.67,316.23)
    text('U401 pin 1 is upper left in the top view.',131,282)
    text('J401, L406 and D402 are factory fitted.',131,287)
    text('Probe TP401 through TP405 from above.',131,292)
    instance('U405',ldo,96.52,271.78,'ldo')
    label('3V3_VIN',31.75,252.73);wire(31.75,252.73,31.75,256.54);wire(31.75,256.54,66.04,256.54)
    cap('C408',31.75,279.4,'vl')
    junction(31.75,256.54);wire(31.75,256.54,31.75,274.32)
    wire(31.75,284.48,31.75,287.02);wire(31.75,287.02,66.04,287.02);junction(31.75,287.02)
    wire(31.75,287.02,31.75,289.56);ground(1,31.75,289.56)
    label('3V3_BUCK_ENABLE',60.96,266.7,reverse=True);wire(60.96,266.7,66.04,266.7)
    nc(127,287.02)
    wire(127,256.54,137.16,256.54);wire(137.16,256.54,162.56,256.54);junction(137.16,256.54)
    cap('C409',137.16,269.24)
    wire(137.16,256.54,137.16,264.16);wire(137.16,274.32,137.16,276.86);ground(2,137.16,276.86)
    label('GPS_CHARGE_3V6',137.16,252.73);wire(137.16,252.73,137.16,256.54)
    res('R413',167.64,256.54,'h')
    wire(172.72,256.54,190.5,256.54);label('GPS_STORE',190.5,256.54,local=True)
    text('R401 does not isolate backup. Verify C407 discharge.',25.4,242.57)
updates={
 'U121      U122      U123':'U121     U123     D122',
 'U401    PA1616D':'U401    PA1616D  /  U405',
 'U121.1':'U121.24','U121.6':'U121.16',
 'TP101, TP102 and U121 pin 2 under load. Check TP122':'TP101, TP102 and U121 pin 20 under load. Check TP122',
 'The variable input 5V_VIN feeds U121 and U123. TP122 is the regulated output before the 20 mOhm R128. TP121 is the distributed +5V rail.':'TP122 monitors the local output. TP121 is after R128. R139 and D122 protect U123 separately from the 60 V converter.',
 'R124 and C125 derive ripple for C126 to inject at FB.':'Pin 17 follows VCC for forced PWM. RT stays open.',
 'U122 offsets the output by 4.096 V. R137 biases its anode.':'Check C139 compensation and the R122 + R138 return.',
 'Fit both 0.1% parts. Verify R122 and R123 before power.':'PGOOD at pin 16 shares the rail monitor with U151.',
 'Require 4.90 to 5.10 V while regulating. Check for':'Require 4.9005 to 5.0995 V in regulation. Check for',
 'At 8.260 V battery, 0.99 A load and 0.25 ohm loop,':'Record 5V_VIN at U121 and 5V_SUP_BIAS at U123.',
 'check both approach directions and the new trip band.':'Check disconnect, ringing and both trip directions.',
 'Open R401 to isolate the GNSS feed for bench work. U403 waits for 3V3_VIN.':'R401 isolates U403. U405 waits for the U151 enable signal.',
 'This allows C206 on sheet 05 to charge. Leave C203 open.':'Verify Q155 cutoff and C206 dwell on sheet 05. Leave C203 open.',
}
def translate(l):
    l=l.replace('E9.13 engineering','E9.17 engineering').replace('B3-E9.13','B3-E9.17').replace('2026-12-19','2026-12-20')
    if l.startswith('(text '):
        for a,b in updates.items():l=l.replace('"'+a+'"','"'+b+'"')
    if l.startswith('(symbol (lib_id'):
        r=ref_of(l)
        if r in changed:l=field(l,'Description',parts[r]['Description'])
    return l
for path in sorted(SRC.glob('*.kicad_sch')):
    sheet=path.stem
    lines=path.read_text().splitlines()
    extra=[];libs=set()
    if sheet in ['Power_5V','Power_3V3','GPS']:
        page,power_ref,conv={'Power_5V':('04','#PWR04001',rail5),'Power_3V3':('05','#PWR05001',rail3),'GPS':('09','#PWR09002',gps)}[sheet]
        path_id=re.search(r'\(path "([^"]+)"',next(l for l in lines if l.startswith('(symbol (lib_id')))[1]
        lines=list(conv(lines))
        assert lines[-1].strip()==')'
        lines[-1:]=extra+[')']
        for l in lines:
            if l.startswith('(symbol (lib_id'):libs.add(l.split('"')[1])
        lines=[l for l in lines if not l.startswith('(symbol "')]
        ix=lines.index('(lib_symbols')+1
        lines[ix:ix]=[lib[k] for k in sorted(libs)]
    (OUT/path.name).write_text('\n'.join(translate(l).rstrip() for l in lines)+'\n')
fp=OUT/'libraries/H2.kicad_sym'
fp.write_text(fp.read_text().rstrip()[:-1]+''.join(lib[k].replace('"H2:','"')+'\n' for k in newlibs)+')\n')
# Apply the protected-net rule to the new supervisor supply. All old rules survive.
pr=OUT/'GR86_Rev1.kicad_pro'
s=pr.read_text()
pat='''      {
        "netclass": "PROTECTED",
        "pattern": "5V_VIN"
      },'''
assert pat in s
pr.write_text(s.replace(pat,pat+'\n'+pat.replace('5V_VIN','5V_SUP_BIAS')))
rule=OUT/'GR86_Rev1.kicad_dru'
s=rule.read_text()
for obj in 'AB':
    t=f"{obj}.NetName == '5V_VIN'"
    s=s.replace(t,t+" || "+t.replace('5V_VIN','5V_SUP_BIAS'))
rule.write_text(s)
(OUT.parent/'parts.json').write_text(json.dumps(parts,ensure_ascii=False,indent=1)+'\n')
print('E917 sheets',len(list(OUT.glob('*.kicad_sch'))),'records',len(parts), 'HOLD')
