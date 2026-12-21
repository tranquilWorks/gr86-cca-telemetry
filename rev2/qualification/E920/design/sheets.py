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

# Board population. Duplicate exact controlled parts where their terminal sizes agree.
def repeat(r,old,desc,value=None,drawing=None):
    o=parts[old]
    setpart(r,value or o['Value'],drawing or o.get('Drawing',o['Value'].split(' ')[0]),desc,copy=old)
repeat('R414','R174','Bleed disabled charger output upstream of R413. Include reverse drain in total leakage.')
repeat('R175','R501','Oscillator resistor at U151 pin 5. Keep the analog return short and away from SW.')
repeat('C175','C151','Additional damped Y bypass. Qualify differential capacitance and impedance at U151.')
repeat('R176','R131','Series ESR for C175 only. Return to the local U151 input ground.')
setpart('R126','2k /1%','2k 1%','EN pull-down. Test independent collapse and gate tolerances.',
        'CRCW06032K00FKEA','Vishay','C844924','https://www.vishay.com/docs/20035/dcrcwe3.pdf')
setpart('R128','39m /1% 5V ISOLATION','39m 1%','Measure signed displacement, cycle mean and absolute peak before the X bank.',
        'WSL1206R0390FEA','Vishay','C4307268','https://www.vishay.com/docs/30100/wsl.pdf')
for arm in ('R131','R136'):
    setpart(arm,'39m /1%','39m 1%','U121 polymer damping. Qualify arm impedance over frequency, temperature and age.',
            'WSLP0603R0390FEA','Vishay','C4096563','https://www.vishay.com/docs/30122/wslp.pdf')
setpart('L121','22u /20% WE-HCI','22u 20%','U121 output. Qualify hot incremental inductance, DCR, saturation and assembly.')
parts['L121'].update(MPN='7443551221',SupplierMPN='7443551221',Datasheet='https://www.we-online.com/components/products/datasheet/7443551221.pdf',
                     ProcurementURL='https://www.we-online.com/components/products/datasheet/7443551221.pdf',ProcurementRoute='JLC_GLOBAL_RECHECK')
for ref in ('C802','C805'):
    repeat(ref,ref,'U801 CT to VIN. Combined 9.4 nF. Wait at least 110 ms and qualify the stable socket rail.')
for r,old,role in [
    ('R808','R1001','Hold the GPIO42 request low through reset.'),
    ('R810','R1001','Keep U801 off if the series authorization channel is open.'),
    ('R811','R508','Pull up bus authorization from the qualified enable. U804B can veto.'),
    ('R812','R1206','Sense the local buck input ahead of U121.'),
    ('R813','R160','Input warning divider return.'),
    ('R814','R133','Ratiometric comparator reference upper arm.'),
    ('R815','R501','Ratiometric comparator reference lower arm.'),
    ('R816','R1214','Sense actual socket power downstream of U801.'),
    ('R817','R501','Socket voltage divider return.'),
    ('C806','C406','U802 local logic supply bypass.'),
    ('C807','C406','U803 local logic supply bypass.'),
    ('C809','C406','U805 local buffer supply bypass.'),
    ('C808','C406','U804 local comparator supply bypass.')]:
    repeat(r,old,role)
parts['R813'].update(Value='6.34k /0.1% 10ppm',Drawing='6k34 0.1%')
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
        'Verify the rail dwell and 74 startup clocks at J801 before allowing commands.']),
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
    path.write_text(orig[:-1]+''.join(lib[k].replace('"H2:','"')+'\n' for k in sorted(libs) if k.startswith('H2:E920_'))+')\n')

def translate(line):
    line=line.replace('E9.19','E9.20').replace('/    21"','/    22"')
    if line.startswith('(symbol (lib_id'):
        r=ref_of(line)
        if r in changed:
            for k,v in parts[r].items():
                if k not in ('id','dnp'):line=field(line,k,v)
    if line.startswith('(text '):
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
        wire(x,y,num(x-10.16),y);label(node+'_CARD',num(x-10.16),y,reverse=True)
    # Explicit local request connection to the child interlock through sheet 01.
    wire(83.82,124.46,88.9,124.46);junction(83.82,124.46);label('SD_POWER_EN',88.9,124.46)
    add(f'(sheet (at 297.18 314.96) (size 137.16 35.56) (stroke (width 0.254) (type default)) (fill (color 0 0 0 0)) (uuid "{uid("guard")}") (property "Sheetname" "SD_Interlock" (at 297.18 312.42 0) (effects (font (size 1.524 1.524)) (hide yes))) (property "Sheetfile" "SD_Interlock.kicad_sch" (at 297.18 355.6 0) (effects (font (size 1.524 1.524)) (hide yes))) (instances (project "GR86_Rev1" (path "{path_id}" (page "22")))))')
    text('22    SD power interlock',304.8,322.58,True)
    text('U804 senses the input and socket rails.',304.8,332.74)
    text('U803 and U802 isolate data and power.',304.8,337.82)
    text('20 MHz first attempt  /  10 MHz retry',304.8,342.9)
    return result

def logic(lines):
    result=[l for l in lines if not (l.startswith(('(wire ','(junction ')) and '281.94 104.14' in l)]
    assert len(lines)-len(result)==4
    wire(281.94,96.52,281.94,111.76)
    wire(304.8,104.14,299.72,104.14);label('3V3_RT',299.72,104.14,reverse=True)
    text('U151 clock',368.3,238.76,True)
    vertical('R175',373.38,261.62,'3V3_RT','GND')
    text('Return to pin 10.',391.16,254)
    text('Keep clear of SW.',391.16,259.08)
    text('Damped input storage',467.36,238.76,True)
    cap('C175',472.44,256.54)
    res('R176',472.44,274.32)
    wire(472.44,246.38,472.44,251.46);label('3V3_VIN',472.44,246.38)
    wire(472.44,261.62,472.44,265.43);wire(472.44,265.43,472.44,269.24)
    wire(472.44,265.43,477.52,265.43);label('C175_RETURN',477.52,265.43);junction(472.44,265.43)
    wire(472.44,279.4,472.44,281.94);label('GND',472.44,281.94)
    return result

for path in sorted(SRC.glob('*.kicad_sch')):
    sheet=path.stem
    lines=path.read_text().splitlines()
    if sheet in ('GPS','Power_3V3','Storage'):
        extra=[];libs=set()
        path_id=re.search(r'\(path "([^"]+)"',next(l for l in lines if l.startswith('(symbol (lib_id')))[1]
        if sheet=='Storage':lines=storage(lines)
        if sheet=='Power_3V3':lines=logic(lines)
        if sheet=='GPS':
            for i,line in enumerate(lines):
                if '(xy 137.16 256.54) (xy 162.56 256.54)' in line:
                    lines[i]=line.replace('162.56','149.86')
                    break
            else:raise AssertionError('C409')
            wire(149.86,256.54,162.56,256.54);junction(149.86,256.54)
            wire(149.86,256.54,149.86,264.16);res('R414',149.86,269.24)
            wire(149.86,274.32,149.86,276.86);label('GND',149.86,276.86)
        assert lines[-1].strip()==')'
        lines[-1:]=extra+[')']
        lines[3:3]=[lib[k] for k in sorted(libs) if lib[k] not in lines]
        if sheet=='Storage':interlock()
    (OUT/path.name).write_text('\n'.join(translate(l).rstrip() for l in lines)+'\n')
assert not json.loads((OUT/'GR86_Rev1.kicad_pro').read_text())['erc']['erc_exclusions']
(OUT.parent/'parts.json').write_text(json.dumps(parts,ensure_ascii=False,indent=1)+'\n')
print('E920 sheets',len(list(OUT.glob('*.kicad_sch'))),'records',len(parts),'HOLD')
