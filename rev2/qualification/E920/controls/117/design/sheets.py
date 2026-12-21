"""Build the E9.20 native KiCad hierarchy from sealed E9.19. Only fresh outputs."""
from pathlib import Path

import json,re,uuid,shutil,sys

OLD=Path(__file__).resolve().parents[2]/'E919'
SRC=OLD/'cad'
OUT=Path(sys.argv[1]).resolve()
assert __debug__ and not OUT.exists(), "Use a new scratch project with assertions"
shutil.copytree(SRC,OUT)

def uid(key):
    return str(uuid.uuid5(uuid.NAMESPACE_URL,'gr86/e920/'+key))
def quote(s):return json.dumps(s,ensure_ascii=False)
parts=json.loads((OLD/'parts.json').read_text())
changed=set()
def setpart(r,value,drawing,desc,mpn=None,maker=None,code=None,url=None,copy=None,footprint=None):
    old=parts.get(r,{})
    p=parts[r]=dict(parts[copy] if copy else old)
    p.update(Reference=r,id=old.get('id',uid(r)),Description=desc,Value=value,Drawing=drawing,
             Qualification='E9.20 engineering HOLD. Verify exact grade, intake, placement, limits and first article.')
    if footprint:p['Footprint']='RevB:'+footprint
    if mpn:
        assert maker and url and code
        p.update(MPN=mpn,SupplierMPN=mpn,Manufacturer=maker,LCSC=code,Datasheet=url,
                 ProcurementRoute='JLC_LIBRARY_RECHECK',ProcurementURL='https://jlcpcb.com/partdetail/'+code)
    changed.add(r)
for p in parts.values():
    for k in ('Qualification','Description'):
        if k in p:p[k]=p[k].replace('E9.19 engineering','E9.20 engineering')
lib={}
base={}
for path in SRC.glob('*.kicad_sch'):
    for line in path.read_text().splitlines():
        if line.startswith('(symbol "'):lib[line.split('"')[1]]=line
        if line.startswith('(symbol (lib_id'):
            base[re.search('Reference" "([^"]+)',line)[1]]=line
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
    off,offset,align={'v':(2.65,0,'(justify left)'), 'vl':(-2.65,0,'(justify right)'), 'h':(0,-4.6,''), 'ic':(0,-90.15,''),'ldo':(0,-24.7,''),'fet':(0,-18.6,''),'gate':(0,0,'')}[style]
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

# The archived hot corner remains a stress input. A published +105 °C
# listing cannot establish service to the +125 °C challenge temperature.
parts['C162'].update(Capacitance_Condition='Ceff >= 210.56 uF through 125 C is a stress assumption. Limit installed part to 105 C or the lower confirmed rating.',
    Description='PXTE010M477E040STU / 470u 10V input. Verify manufacturer temperature, ESR and ripple limits before release.')
changed.add('C162')

# Board population. Duplicate exact controlled parts where their terminal sizes agree.
def repeat(r,old,desc,value=None,drawing=None):
    o=parts[old]
    setpart(r,value or o['Value'],drawing or o.get('Drawing',o['Value'].split(' ')[0]),desc,copy=old)
repeat('R414','R174','Bleed disabled charger output upstream of R413. Include reverse drain in total leakage.')
setpart('R175','25.5k /0.1%','25.5k','U151 RT. 25 ppm/K. Keep the analog return short and away from SW.',
        'RT0603BRD0725K5L','YAGEO','C861257',parts['R501']['Datasheet'],copy='R501')
repeat('C175','C151','Additional damped Y bypass. Qualify differential capacitance and impedance at U151.')
repeat('R176','R131','Series ESR for C175 only. Return to the local U151 input ground.')
repeat('R177','R176','Additional 33 milliohms in series after R153. Probe the shunts separately.')
repeat('C170','C170','Feedforward across R155. Sense the regulated rail ahead of R153 and R177.')
setpart('R126','2k /1%','2k 1%','EN pull-down. Test independent collapse and gate tolerances.',
        'CRCW06032K00FKEA','Vishay','C844924','https://www.vishay.com/docs/20035/dcrcwe3.pdf')
setpart('R128','39m /1% 5V ISOLATION','39m 1%','Measure signed displacement, cycle mean and absolute peak before the X bank.',
        'WSL1206R0390FEA','Vishay','C4307268','https://www.vishay.com/docs/30100/wsl.pdf')
for cap_id in ('C131','C136'):
    repeat(cap_id,cap_id,parts[cap_id]['Description'].replace('33 milliohm','47 milliohm'))
for arm in ('R131','R136'):
    setpart(arm,'47m /1%','47m 1%','U121 polymer damping. Qualify arm impedance over frequency, temperature and age.',
            'WSLP0603R0470FEA','Vishay','C4023968','https://www.vishay.com/docs/30122/wslp.pdf')
setpart('C139','39p /50V C0G 5%','39p C0G','U121 feedforward across R123. Check loop gain with all three X branches and actual damping.',
        'CGA3E2C0G1H390JT0Y0N','TDK','C445758','https://product.tdk.com/en/search/capacitor/ceramic/mlcc/info?part_no=CGA3E2C0G1H390J080AA')
setpart('L121','22u /20% WE-HCI','22u 20%','U121 output. Qualify hot incremental inductance, DCR, saturation and assembly.')
parts['L121'].update(MPN='7443551221',SupplierMPN='7443551221',Datasheet='https://www.we-online.com/components/products/datasheet/7443551221.pdf',
                     ProcurementURL='https://www.we-online.com/components/products/datasheet/7443551221.pdf',ProcurementRoute='JLC_GLOBAL_RECHECK')
for ref in ('C802','C805'):
    repeat(ref,ref,'U801 CT to VIN. Combined 9.4 nF. Wait at least 110 ms and qualify the stable socket rail.')
for r,old,role in [
    ('R808','R509','Hold the GPIO42 request low through reset.'),
    ('R810','R164','Keep U801 off if the series authorization channel is open.'),
    ('R811','R508','Pull up bus authorization from the qualified enable. U804B can veto.'),
    ('R812','R133','Sense the local buck input ahead of U121.'),
    ('R813','R123','Input warning divider return.'),
    ('R814','R503','Ratiometric comparator reference upper arm.'),
    ('R815','R155','Ratiometric comparator reference lower arm.'),
    ('R816','R503','Sense actual socket power downstream of U801.'),
    ('R818','R509','Define the isolated card clock low when U802 disconnects. Check leakage and capacitive feedthrough.'),
    ('R817','R162','Socket voltage divider return.'),
    ('C806','C406','U802 local logic supply bypass.'),
    ('C807','C406','U803 local logic supply bypass.'),
    ('C809','C406','U805 local buffer supply bypass.'),
    ('C808','C406','U804 local comparator supply bypass.')]:
    repeat(r,old,role)
setpart('R812','182k /0.1% 25ppm','182k 0.1%',parts['R812']['Description'],
        'TNPW0603182KBEEA','Vishay','C1870352','https://www.vishay.com/docs/28758/tnpw_e3.pdf')
for r in ('R814','R816'):
    setpart(r,'36.5k /0.1% 25ppm','36k5 0.1%',parts[r]['Description'],
            'TNPW060336K5BEEA','Vishay','C2089518','https://www.vishay.com/docs/28758/tnpw_e3.pdf')
repeat('R809','R512','Precision socket bleed. Include worst-case hold leakage and transient load in the host budget.')
for r,mpn,fp,maker,code,url,role,height in [
    ('D802','BAV170,215','SOT-23','Nexperia','C109309','https://assets.nexperia.com/documents/data-sheet/BAV170.pdf',
     'Common cathode steering. Keep U802 supplied while either controller or socket retains charge.','1.1'),
    ('U805','SN74LVC2G17DBVR','TPS3808_DBV0006A','Texas Instruments','C10429','https://www.ti.com/lit/ds/symlink/sn74lvc2g17.pdf',
     'Schmitt receivers limit reset and clock transition times at U803. Confirm slowest edges.','1.45'),
    ('U802','TMUX1511PWR','E920_PW0014A','Texas Instruments','C2866750','https://www.ti.com/lit/ds/symlink/tmux1511.pdf',
     'Bidirectional CLK, CMD and DAT0 isolation. Channel 4 gates socket power.','1.2'),
    ('U803','74LVC1G175GV,125','TPS3808_DBV0006A','Nexperia','C548290','https://assets.nexperia.com/documents/data-sheet/74LVC1G175.pdf',
     'Asynchronous low clear on loss. Only a fresh rising request can restore permission.','1.45'),
    ('U804','TLV9022QDRQ1','SOIC-8_3.9x4.9mm_P1.27mm','Texas Instruments','C3658791','https://www.ti.com/lit/ds/symlink/tlv9022-q1.pdf',
     'Open drains. A holds rail-good low during input loss. B blocks I/O until socket voltage tracks +3V3.','1.75')]:
    setpart(r,mpn,mpn,role,mpn,maker,code,url,copy='U801',footprint=fp)
    parts[r]['Height']=height+' mm review envelope'

# The oscillator draws from the switched and damped Y input, before
# the 3.3 V buck. Use the legacy RT setting as the free-running control.
setpart('U156','LTC6990HS6#TRMPBF','LTC6990HS6','620 kHz SYNC source for U151, OE tied high and DIV tied to ground.',
        'LTC6990HS6#TRMPBF','Analog Devices','C689907',
        'https://www.analog.com/media/en/technical-documentation/data-sheets/ltc6990.pdf',
        copy='U801',footprint='E920_S6_TSOT23_6')
parts['U156']['Height']='1.00 mm review envelope'
setpart('R178','80.6k /0.1% 25ppm','80k6 0.1%','Clock SET resistor to quiet ground at U156.',
        'AT0603BRD0780K6L','Yageo','C855970',
        'https://www.yageogroup.com/content/Resource%20Library/Datasheet/PYU-AT_51_ROHS_L.pdf',copy='R175')
repeat('R179','R901','SYNC source damping and level divider. Fit at U156 pin 6.')
repeat('R180','R903','SYNC divider return to ground. Verify at U151 pin 7.')
repeat('R181','R412','Decouple U156 from Y through an RC filter.')
repeat('R182','R1206','Weak bias at SYNC to retain low-level margin at the remote ground reference.')
repeat('C176','C809','Local CLOCK_VIN bypass. Qualify 35 to 156 nF differential range.')
repeat('U1402','U202','Delay sensor excitation until the 3.3 V source has started. Reset immediately on a falling warning.')
repeat('R1406','R133','Hold U1401 EN low below the supervisor power-on guarantee.')
repeat('R1405','R133','Feed U1401 EN from CORE through the U1402 open-drain inhibit.')
repeat('C1410','C809','Local U1402 bypass. Keep both pins close to U1402.')
def clock_land():
    # ADI LTC6990 Rev D p28. S6 at 0.95 pitch, rows 2.62 apart,
    # 3.84 span, 1.40 heel gap, width 0.60 mm. Origin on body center.
    name='E920_S6_TSOT23_6'
    lines=[f'(footprint "{name}" (version 20241229) (generator pcbnew) (layer "F.Cu")',
           '(descr "ADI S6 TSOT-23-6, 05-08-1636. Pin 1 OE.") (attr smd)']
    for field,value,yy in [('Reference','REF**',-2.3),('Value',name,2.3)]:
        lines.append(f'(property "{field}" "{value}" (at 0 {yy}) (layer "F.Fab") (effects (font (size 0.7 0.7) (thickness 0.1))))')
    for i in range(6):
        x=-1.31 if i<3 else 1.31
        y=((i if i<3 else 5-i)-1)*.95
        lines.append(f'(pad "{i+1}" smd roundrect (at {x} {y}) (size 1.22 0.6) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.13))')
    for x,y,layer,w in [(2.20,1.81,'CrtYd',.05),(.875,1.45,'Fab',.10)]:
        lines.append(f'(fp_rect (start {-x} {-y}) (end {x} {y}) (stroke (width {w}) (type solid)) (fill none) (layer "F.{layer}"))')
    lines.append('(fp_circle (center -0.5 -1.02) (end -0.30 -1.02) (stroke (width 0.1) (type solid)) (fill solid) (layer "F.Fab"))')
    lines.append('(fp_circle (center -1.45 -1.65) (end -1.33 -1.65) (stroke (width 0.15) (type solid)) (fill solid) (layer "F.SilkS"))')
    lines.append('(model "${KIPRJMOD}/models/TSOT-23-6.step" (offset (xyz 0 0 0)) (scale (xyz 1 1 1)) (rotate (xyz 0 0 0)))')
    (OUT/'libraries/RevB.pretty'/(name+'.kicad_mod')).write_text(chr(10).join(lines+[')'])+chr(10))
clock_land()

def pw_land():
    """TI PW0014A recommended non-solder-mask-defined layout in mm."""
    name='E920_PW0014A'
    lines=[f'(footprint "{name}" (version 20241229) (generator pcbnew) (layer "F.Cu")',
           '(descr "TMUX1511PWR 5.8 mm rows, 0.65 pitch. TI PW0014A.") (attr smd)']
    for field,value,yy in [('Reference','REF**',-3.5),('Value',name,3.5)]:
        lines.append(f'(property "{field}" "{value}" (at 0 {yy}) (layer "F.Fab") (effects (font (size 0.7 0.7) (thickness 0.1))))')
    for i in range(14):
        x=-2.9 if i<7 else 2.9
        y=round(((i if i<7 else 13-i)-3)*.65,3)
        lines.append(f'(pad "{i+1}" smd roundrect (at {x} {y}) (size 1.5 0.45) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.11))')
    for x,y,layer,w in [(3.92,2.82,'CrtYd',.05),(2.2,2.5,'Fab',.1)]:
        lines.append(f'(fp_rect (start {-x} {-y}) (end {x} {y}) (stroke (width {w}) (type solid)) (fill none) (layer "F.{layer}"))')
    lines.append('(fp_circle (center -1.6 -1.95) (end -1.42 -1.95) (stroke (width 0.15) (type solid)) (fill solid) (layer "F.Fab"))')
    lines.append('(fp_circle (center -2.9 -2.56) (end -2.76 -2.56) (stroke (width 0.12) (type solid)) (fill solid) (layer "F.SilkS"))')
    (OUT/'libraries/RevB.pretty'/(name+'.kicad_mod')).write_text('\n'.join(lines+[')'])+'\n')
    coil=OUT/'libraries/RevB.pretty/E917_WE_HCI1365.kicad_mod'
    coil.write_text(coil.read_text().replace('7443551181','7443551221'))
pw_land()

# Pin and graphic locations are relative to the coaxial axis. In the
# previous library only the review model had the nominal 0.475 mm offset.
def coax_origin():
    from decimal import Decimal
    path=OUT/'libraries/RevB.pretty/Hirose_UFL_R_SMT_1_80_RevB.kicad_mod'
    original=path.read_text()
    assert original.count('(offset (xyz 0.4749999928 0 0)')==1
    def shifted(match):
        x=Decimal(match[2])-Decimal('0.475')
        return match[1]+('0' if x==0 else format(x.normalize(),'f'))
    changed=re.sub(r'(\((?:at|start|end|mid|center|xy) )(-?[0-9.]+)',shifted,original)
    assert '(at -1.525 0)' in changed and '(at 0 1.475)' in changed
    path.write_text(changed.replace('(offset (xyz 0.4749999928 0 0)','(offset (xyz 0 0 0)'))
coax_origin()

# New sheet shares the original Storage sheet's visual frame and subassembly.
def vertical(r,x,y,top,bottom):
    (cap if r[0]=='C' else res)(r,x,y)
    for j,net in enumerate((top,bottom)):
        dy=1 if j else -1
        a,b=num(y+dy*5.08),num(y+dy*10.16)
        wire(x,a,x,b)
        label(net,x,b)
def chip(r,x,y,left,right):
    name='E920_'+r
    key='H2:'+name
    height=round(max(len(left),len(right))*3.81+2.54,2)
    s=f'(symbol "{key}" (pin_names (offset 1.27)) (in_bom yes) (on_board yes) '
    for prop,value in [('Reference',r[0]),('Value',name),('Footprint',''),('Datasheet','')]:
        s+=f'(property "{prop}" "{value}" (at 0 0 0) (effects (font (size 1.27 1.27)) (hide yes))) '
    s+=f'(symbol "{name}_0_1" (rectangle (start -20.32 {height}) (end 20.32 -{height}) (stroke (width 0.32) (type default)) (fill (type background)))) '
    s+=f'(symbol "{name}_1_1" '
    for sign,pins in [(-1,left),(1,right)]:
        for i,(number,pin,kind,node) in enumerate(pins):
            yy=round((len(pins)-1-2*i)*3.81,3)
            xx=25.4*sign
            s+=f'(pin {kind} line (at {xx} {yy} {0 if sign<0 else 180}) (length 5.08) (name "{pin}" (effects (font (size 1.4 1.4)))) (number "{number}" (effects (font (size 1.27 1.27))))) '
            a=num(x+xx);b=num(x+xx+sign*7.62);cy=num(y-yy)
            wire(a,cy,b,cy)
            label(node,b,cy,reverse=sign<0)
    lib[key]=s+'))'
    instance(r,key,x,y,'gate',dy=-height-5.08)

def interlock():
    global sheet,path_id,extra,libs
    sheet='SD_Interlock'
    extra=[];libs=set()
    path_id+='/'+uid('guard')
    text('01    Input warning and socket sense',33.02,49.53,True)
    for col,upper,lower,source,node in [(40.64,'R812','R813','5V_VIN','INPUT_MON'),
                                        (91.44,'R814','R815','+3V3','SD_REF'),
                                        (142.24,'R816','R817','SD_3V3','CARD_MON')]:
        y=95.25
        res(upper,col,82.55)
        res(lower,col,107.95)
        for a,b in [(69.85,77.47),(87.63,y),(y,102.87),(113.03,120.65)]:wire(col,a,col,b)
        label(source,col,69.85);label('GND',col,120.65)
        wire(col,y,num(col+5.08),y);junction(col,y);label(node,num(col+5.08),y)
    chip('U804',271.78,96.52,
        [(3,'IN1+','input','INPUT_MON'),(2,'IN1−','input','SD_REF'),(5,'IN2+','input','CARD_MON'),(6,'IN2−','input','SD_REF')],
        [(8,'V+','power_in','+3V3'),(1,'OUT1','open_collector','CORE_RAILS_GOOD'),(7,'OUT2','open_collector','SD_BUS_ON'),(4,'V−','power_in','GND')])
    text('02    Asynchronous trip memory',386.08,49.53,True)
    chip('U803',472.44,96.52,
         [(1,'CP','input','SD_CLOCK_REQ'),(3,'D','input','+3V3'),(6,'~{MR}','input','SD_CLEAR_N')],
         [(5,'VCC','power_in','+3V3'),(4,'Q','output','SD_ARM'),(2,'GND','power_in','GND')])
    text('Assert low at the source before U121 drops out. Confirm timing on the assembled board.',33.02,140.97)
    text('GPIO48 and U803 share the same trip. A returning rail cannot clock the latch.',386.08,140.97)
    text('03    Supply request and bidirectional isolation',33.02,172.72,True)
    chip('U802',116.84,232.41,
         [(2,'S1','bidirectional','SD_CLK_LINK'),(5,'S2','bidirectional','SD_CMD'),(9,'S3','bidirectional','SD_DAT0'),
          (12,'S4','bidirectional','SD_ARM'),(1,'SEL1','input','SD_BUS_ON'),(4,'SEL2','input','SD_BUS_ON'),(10,'SEL3','input','SD_BUS_ON')],
         [(3,'D1','bidirectional','SD_CLK'),(6,'D2','bidirectional','SD_CMD_CARD'),(8,'D3','bidirectional','SD_DAT0_CARD'),
          (11,'D4','bidirectional','SD_SWITCH_ON'),(13,'SEL4','input','SD_POWER_EN'),(14,'VDD','power_in','SD_MUX_VDD'),(7,'GND','power_in','GND')])
    vertical('R818',205.74,252.73,'SD_CLK','GND')
    vertical('R810',243.84,224.79,'SD_SWITCH_ON','GND')
    vertical('R811',299.72,224.79,'SD_SWITCH_ON','SD_BUS_ON')
    text('04    Power steering and edge conditioning',350.52,172.72,True)
    chip('D802',396.24,204.47,
         [(1,'A1','passive','+3V3'),(2,'A2','passive','SD_3V3')],[(3,'K','power_out','SD_MUX_VDD')])
    chip('U805',513.08,204.47,
         [(1,'1A','input','CORE_RAILS_GOOD'),(3,'2A','input','SD_POWER_EN'),(2,'GND','power_in','GND')],
         [(6,'1Y','output','SD_CLEAR_N'),(4,'2Y','output','SD_CLOCK_REQ'),(5,'VCC','power_in','+3V3')])
    for x,part,target in [(363.22,'C806','U802.14'),(419.1,'C807','U803.5'),(469.9,'C808','U804.8'),(520.7,'C809','U805.5')]:
        vertical(part,x,254.0,'SD_MUX_VDD' if part=='C806' else '+3V3','GND')
        text(target,x,271.78)
    for x,title,rows in [(33.02,'05    Enable sequence',[
        'GPIO42 requests power on a fresh rising edge. U803 captures high only while qualified.',
        'Channel 4 passes the permission to U801. R810 holds ON low when the channel opens.',
        'U804 holds the bus isolated until SD_3V3 tracks the controller supply.',
        'R818 holds CLK low during isolation. Verify dwell and 80 startup clocks at J801.']),
        (309.88,'06    Loss and retry',[
        'A low warning clears U803 even while the processor is busy. Isolate all three lines.',
        'The latch does not finish an in-flight card operation. Invalidate that generation.',
        'Require a full low request, discharge, healthy contacts and fresh dwell before retry.',
        'Confirm both signal directions and partial power on actual cards. Both lots on HOLD.'])]:
        text(title,x,299.72,True)
        for j,line in enumerate(rows):text(line,x,316.23+j*8.89)
    ref=(SRC/'Storage.kicad_sch').read_text().splitlines()
    header=ref[0].replace('0ebf89b7-93fc-5261-b284-f0cf3abed689',uid('guard-sch'))
    title=ref[1].replace('microSD socket, switched supply and signal protection','SD early warning and hardware interlock')
    frame=[]
    for line in ref[13:25]:
        line=re.sub(r'\(uuid "([^"]+)"',lambda m:'(uuid "'+uid('frame'+m[1])+'"',line)
        line=line.replace('"13"','"22"').replace('13    /    21','22    /    22')
        if 'The ESP32-S3 uses single-bit' in line:
            line=re.sub(r'^\(text "[^"]+"','(text "The hardware path can interrupt access without waiting for firmware. See sheet 13 for card bias, ESD and the socket."',line)
        frame.append(line.replace('microSD socket, switched supply and signal protection','SD early warning and hardware interlock'))
    body=[header,title,'(lib_symbols',*(lib[k] for k in sorted(libs)),')',*frame,*extra,')']
    (OUT/(sheet+'.kicad_sch')).write_text(('\n'.join(body)+'\n').replace('E9.19','E9.20'))
    path=OUT/'libraries/H2.kicad_sym'
    orig=path.read_text().rstrip()
    assert orig.endswith(')')
    path.write_text(orig[:-1]+''.join(lib[k].replace('"H2:','"')+'\n' for k in sorted(lib) if k.startswith('H2:E920_'))+')\n')

def translate(line):
    line=line.replace('E9.19','E9.20').replace('/    21"','/    22"')
    if line.startswith('(symbol (lib_id'):
        r=ref_of(line)
        if r in changed:
            for k,v in parts[r].items():
                if k not in ('id','dnp'):line=field(line,k,v)
    if line.startswith('(text '):
        total=sum(p.get('Assembly') in ('FACTORY_SMT','FACTORY_THT') and not p['dnp'] for p in parts.values())
        line=line.replace('366 factory placements.',f'{total} factory placements.').replace('Keep both 33 mΩ returns','Keep both 47 mΩ returns')
        line=line.replace('GPIO48 reads the enable state through R510.', 'GPIO48 senses CORE_RAILS_GOOD via R510.')
        line=line.replace('PGOOD at pin 16 shares the rail monitor with U151.', 'U121, U151 and U804 share CORE_RAILS_GOOD.')
        line=line.replace('with U121 PGOOD. A low at TP153 alone','with U121 and U804. TP153 alone').replace('cannot identify which rail lost regulation.', 'cannot identify which input tripped.')
        line=line.replace('Screen sold separately.', 'Use the 28141 display.').replace('J705 and display supply fitted. Screen optional.', 'J705 powers the 28141 display on sheet 16.')
        line=line.replace('13    microSD"', '13    microSD  /  22 interlock"')
        line=line.replace('Regulated output and hold-up capacitance','Regulated output and damped storage')
        line=line.replace('R153 separates','R153 and R177 separate').replace('Keep R153 in the load path.','Keep R153 and R177 in series.')
        line=line.replace('on the distributed side of R153.','on the distributed side of R177.').replace('at both ends of R153.','at R153.1, R153.2 and R177.2.')
        line=line.replace('GPIO42 drives ON.','GPIO42 requests ON.').replace('controls the socket supply at U801.','requests the interlock on sheet 22.')
        line=line.replace('and GPIO41 connect to CMD and DAT0.','and GPIO41 reach CMD and DAT0 via U802.')
    return line

def storage(lines):
    # Cut the three controller links, retain the socket-side ESD and bias.
    def remove(l):
        if l.startswith('(wire ') and any(snippet in l for snippet in (
            '(xy 83.82 124.46) (xy 127 124.46)','(xy 76.2 187.96) (xy 302.26 187.96)',
            '(xy 76.2 208.28) (xy 327.66 208.28)','(xy 137.16 167.64) (xy 200.66 167.64)')):
            return True
        if l.startswith('(junction ') and any(snippet in l for snippet in ('at 83.82 124.46','at 200.66 167.64')):return True
        return l.startswith('(text ') and any(a in l for a in ('Mount and recovery clocks','Request 20 MHz','the firmware powers down','a 10 MHz retry'))
    result=[l for l in lines if not remove(l)]
    assert len(lines)-len(result)==10
    wire(116.84,124.46,127,124.46);label('SD_SWITCH_ON',116.84,124.46,reverse=True)
    wire(137.16,167.64,147.32,167.64);label('SD_CLK_LINK',147.32,167.64)
    for y,x,node in [(187.96,302.26,'SD_CMD'),(208.28,327.66,'SD_DAT0')]:
        wire(76.2,y,91.44,y);label(node,91.44,y)
        wire(x,y,251.46,y);label(node+'_CARD',251.46,y,reverse=True)
    # Explicit local request connection to the child interlock through sheet 01.
    wire(83.82,124.46,83.82,116.84);junction(83.82,124.46);label('SD_POWER_EN',83.82,116.84)
    add(f'(sheet (at 297.18 314.96) (size 137.16 35.56) (stroke (width 0.254) (type default)) (fill (color 0 0 0 0)) (uuid "{uid("guard")}") (property "Sheetname" "SD_Interlock" (at 297.18 312.42 0) (effects (font (size 1.524 1.524)) (hide yes))) (property "Sheetfile" "SD_Interlock.kicad_sch" (at 297.18 355.6 0) (effects (font (size 1.524 1.524)) (hide yes))) (instances (project "GR86_Rev1" (path "{path_id}" (page "22")))))')
    text('22    SD power interlock',304.8,322.58,True)
    text('U804 senses the input and socket rails.',304.8,332.74)
    text('U803 and U802 isolate data and power.',304.8,337.82)
    text('20 MHz first attempt  /  10 MHz retry',304.8,342.9)
    return result

def sensor(lines):
    # Leave CT open for the qualified 12 to 28 ms delay. CORE is a
    # hard inhibit via R1405 as well as a manual reset for the timer.
    remove=('Enable and switching mode','CORE_RAILS_GOOD drives EN directly.',
        'share this signal with the sensor','PS/SYNC is tied','VSEL is low.')
    result=[l for l in lines if not ((l.startswith('(text ') and any(t in l for t in remove))
        or (l.startswith('(wire ') and '(xy 132.08 200.66) (xy 210.82 200.66)' in l))]
    assert len(lines)-len(result)==6
    wire(132.08,200.66,146.05,200.66)
    res('R1405',151.13,200.66,'h')
    wire(156.21,200.66,161.29,200.66);junction(161.29,200.66)
    wire(161.29,200.66,173.99,200.66);junction(173.99,200.66)
    wire(173.99,200.66,210.82,200.66)
    wire(173.99,200.66,173.99,208.28);res('R1406',173.99,213.36)
    wire(173.99,218.44,173.99,222.25);label('GND',173.99,222.25)
    wire(161.29,200.66,161.29,209.55);junction(161.29,209.55)
    wire(161.29,209.55,161.29,246.38);wire(161.29,246.38,151.13,246.38)
    wire(161.29,209.55,153.67,209.55);label('SENSOR_ENABLE',153.67,209.55,reverse=True)
    instance('U1402','H2:TPS3808EG33_Q1_9a9519f',116.84,248.92,'gate',dy=-30)
    wire(82.55,228.6,74.93,228.6);label('+3V3',74.93,228.6,reverse=True)
    wire(82.55,236.22,74.93,236.22);label('+3V3',74.93,236.22,reverse=True)
    wire(82.55,243.84,74.93,243.84);label('CORE_RAILS_GOOD',74.93,243.84,reverse=True)
    nc(82.55,256.54)
    wire(82.55,269.24,74.93,269.24);label('GND',74.93,269.24,reverse=True)
    vertical('C1410',29.21,247.65,'+3V3','GND')
    text('Delayed sensor enable',20.32,214.63,True)
    for i,line in enumerate((
        'CT is open. U1402 holds EN low for 12 to 28 ms after MR and SENSE qualify.',
        'Scope the first excitation load after U151 locks. Check short interruptions.',
        'PS/SYNC low selects fixed PWM. VSEL is low. PG and FB2 are unused.')):
        text(line,20.32,284.48+5.08*i)
    return result

def logic(lines):
    result=[l for l in lines if not (l.startswith(('(wire ','(junction ')) and '281.94 104.14' in l)]
    assert len(lines)-len(result)==4
    result=[l for l in result if '(xy 543.56 71.12) (xy 558.8 71.12)' not in l]
    assert len(lines)-len(result)==5
    # Dedicate a net to SYNC/MODE. Keep VCC feeding C153 only.
    result=[l for l in result if not (l.startswith(('(wire ','(junction ')) and '281.94 111.76' in l)]
    assert len(lines)-len(result)==8
    wire(281.94,96.52,281.94,121.92)
    wire(304.8,104.14,299.72,104.14);label('3V3_RT',299.72,104.14,reverse=True)
    wire(304.8,111.76,299.72,111.76);label('3V3_SYNC',299.72,111.76,reverse=True)
    result=[l.replace('538.48 ','529.59 ') if l.startswith('(symbol (lib') and ref_of(l)=='R153'
            else l.replace('(xy 533.4 71.12)','(xy 524.51 71.12)') for l in result]
    instance('R177','H2:R_e1a86e8',547.37,71.12,'h')
    wire(534.67,71.12,538.48,71.12);wire(538.48,71.12,542.29,71.12)
    wire(538.48,71.12,538.48,78.74);junction(538.48,71.12);label('3V3_SERIES',538.48,78.74,reverse=True)
    wire(552.45,71.12,558.8,71.12)
    # The lower-right field includes the complete timing circuit and
    # two columns of review points. Keep the legend clear of all devices.
    result=[l for l in result if not(l.startswith('(text ') and ' (at 355.6 ' in l and 235<xy(l)[0][1]<369)]
    text('Independent clock and local bypass',350.52,233.68,True)
    text('Input damping',525.78,233.68,True)
    chip('U156',433.07,261.62,[(5,'V+','power_in','CLOCK_VIN'),(1,'OE','input','CLOCK_VIN'),(2,'GND','power_in','GND')],
         [(6,'OUT','output','CLOCK_OUT'),(3,'SET','passive','CLOCK_SET'),(4,'DIV','input','GND')])
    vertical('R181',345.44,260.35,'3V3_VIN','CLOCK_VIN')
    vertical('C176',365.76,260.35,'CLOCK_VIN','GND')
    mark('#FLG3','#FLG520',365.76,250.19)
    vertical('R178',487.68,260.35,'CLOCK_SET','GND')
    vertical('R175',510.54,260.35,'3V3_RT','GND')
    res('R179',391.16,293.37,'h');res('R180',416.56,302.26)
    wire(386.08,293.37,377.19,293.37);label('CLOCK_OUT',377.19,293.37,reverse=True)
    wire(396.24,293.37,403.86,293.37);wire(403.86,293.37,416.56,293.37)
    junction(403.86,293.37);res('R182',403.86,283.21)
    wire(403.86,288.29,403.86,293.37);wire(403.86,278.13,403.86,275.59)
    label('CLOCK_VIN',403.86,275.59,reverse=True)
    wire(416.56,293.37,426.72,293.37)
    junction(416.56,293.37);label('3V3_SYNC',426.72,293.37)
    wire(416.56,293.37,416.56,297.18);wire(416.56,307.34,416.56,311.15)
    label('GND',416.56,311.15)
    cap('C175',537.21,254);res('R176',537.21,271.78)
    wire(537.21,243.84,537.21,248.92);label('3V3_VIN',537.21,243.84)
    wire(537.21,259.08,537.21,262.89);wire(537.21,262.89,537.21,266.7)
    wire(537.21,262.89,542.29,262.89);label('C175_RETURN',542.29,262.89);junction(537.21,262.89)
    wire(537.21,276.86,537.21,279.4);label('GND',537.21,279.4)
    for i,s in enumerate(['U156 starts before RUN. Verify 620 kHz nominal at pin 7 of U151.',
        'Check lock through the transition to forced PWM and restart.',
        'R175 sets free run. Loss of lock is outside the qualified envelope.',
        'Keep SET clear of clock edges. Return R175 to quiet ground.']):
        text(s,453.39,290.83+5.08*i,size=1.73)
    text('Rail qualification',350.52,322.58,True)
    text('Loss and recovery',467.36,322.58,True)
    for i,s in enumerate(['Probe TP151, TP203, the card and U201.',
       'Exercise 180 mA card steps and 630 mA full steps both ways.',
       'Include the radio, display, retries and backup charger.',
       'Capture PG, RUN, EN, reset, SD traffic and rails together.',
       'Require 20 ms continuous valid rails before any access.']):
        text(s,350.52,332.74+5.08*i)
    for i,s in enumerate(['Check 0.30 V by 4.2 ms without rebound.',
       'Include prebias and short cycles. C162 backs cutoff.',
       'The GNSS store remains live on sheet 09.',
       'Show the real gap against the measured F1 interruption.',
       'Require BLE and first durable sync within 5 s from F1.']):
        text(s,467.36,332.74+5.08*i)
    return result

for path in sorted(SRC.glob('*.kicad_sch')):
    sheet=path.stem
    lines=path.read_text().splitlines()
    if sheet in ('GPS','Power_3V3','Storage','Sensor_Supply'):
        extra=[];libs=set()
        path_id=re.search(r'\(path "([^"]+)"',next(l for l in lines if l.startswith('(symbol (lib_id')))[1]
        if sheet=='Storage':lines=storage(lines)
        if sheet=='Power_3V3':lines=logic(lines)
        if sheet=='Sensor_Supply':lines=sensor(lines)
        if sheet=='GPS':
            for i,line in enumerate(lines):
                if '(xy 137.16 256.54) (xy 162.56 256.54)' in line:
                    lines[i]=line.replace('162.56','154.94')
                    break
            else:raise AssertionError('C409')
            wire(154.94,256.54,162.56,256.54);junction(154.94,256.54)
            wire(154.94,256.54,154.94,264.16);res('R414',154.94,269.24)
            wire(154.94,274.32,154.94,276.86);label('GND',154.94,276.86)
        assert lines[-1].strip()==')'
        lines[-1:]=extra+[')']
        lines[3:3]=[lib[k] for k in sorted(libs) if lib[k] not in lines]
        if sheet=='Storage':interlock()
    (OUT/path.name).write_text('\n'.join(translate(l).rstrip() for l in lines)+'\n')
import lands
lands.libraries(OUT,parts)
assert not json.loads((OUT/'GR86_Rev1.kicad_pro').read_text())['erc']['erc_exclusions']
(OUT.parent/'parts.json').write_text(json.dumps(parts,ensure_ascii=False,indent=1)+'\n')
print('E920 sheets',len(list(OUT.glob('*.kicad_sch'))),'records',len(parts),'HOLD')
