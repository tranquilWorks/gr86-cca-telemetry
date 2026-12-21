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
            if r in ('R1007','R1008','R1010'):
                xp=num(x+(-3.81 if n=='Reference' else 5.08))
                yp=num(y-3.81)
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
repeat('C175','C151','Additional damped Y bypass. Qualify differential capacitance and impedance at U151.')
repeat('R176','R131','Series ESR for C175 only. Return to the local U151 input ground.')
repeat('R177','R176','Additional 33 milliohms in series after R153. Probe the shunts separately.')
setpart('R125','19.1k /0.1% 5ppm','19.1k 0.1%','Gate pull-down on OUTA. Check cold follower, early warning and powered film temperature.',
    'TNPU120619K1BZEN00','Vishay','C4167487','https://www.vishay.com/docs/28779/tnpue3.pdf')
setpart('C134','5.1n /80V C0G 1%','5n1 C0G','INA filter at U123. Check transients, cutoff and hot restart at both corners.',
    'GCM2195C1K512FA16J','Murata','C17345338','https://jlcpcb.com/partdetail/18474502-GCM2195C1K512FA16J/C17345338',
    copy='C138',footprint='E920_MURATA_GCM21')
setpart('C141','2.2n /50V C0G 5%','2n2 C0G','Gate filter from U123 OUTA. Include the storage tail, hot restart and complementary edge.',
    'GRM1885C1H222JA01D','Murata','C77033','https://www.lcsc.com/product-detail/C77033.html')
repeat('R132','R123','Precision OUTA pull-up from 5V_SUP_BIAS. Verify terminal resistance after both reflows.')
setpart('R134','2.87k /0.05% 5ppm','2k87 0.05%','U123 sense return. Verify ratio drift, surface resistance and contact error.',
    'TNPU06032K87AZEN00','Vishay','C4264229','https://www.vishay.com/docs/28779/tnpue3.pdf')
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
        'CGA3E2C0G1H390JT0Y0N','TDK','C445758','https://www.lcsc.com/product-detail/C445758.html')
setpart('L121','22u /20% WE-HCI','22u 20%','U121 output. Qualify hot incremental inductance, DCR, saturation and assembly.')
parts['L121'].update(MPN='7443551221',SupplierMPN='7443551221',Datasheet='https://www.we-online.com/components/products/datasheet/7443551221.pdf',
                     LCSC='C1331247',ProcurementURL='https://item.szlcsc.com/1421526.html',ProcurementRoute='JLC_GLOBAL_RECHECK')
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
# The two comparator channels must both satisfy their absolute limits
# during a partial power event. Keep the exact grade and package together.
setpart('R810','7.50k /0.1% 25ppm','7k50 0.1%',parts['R810']['Description'],
        'ERA-3VEB7501V','Panasonic','C4332029','https://industrial.panasonic.com/cdbs/www-data/pdf/RDM0000/RDM0000C331.pdf',
        footprint='E920_ERA3V_0603')
parts['R810']['Height']='0.55 mm review envelope'
setpart('R816','36.5k /0.1% 25ppm','36k5 0.1%',parts['R816']['Description'],
        'TNPW060336K5BEEA','Vishay','C2089518','https://www.vishay.com/docs/28758/tnpw_e3.pdf')
repeat('R815','R813',parts['R815']['Description'])
for r in ('R813','R817'):
    repeat(r,'R815',parts[r]['Description'])
for r,desc in (
    ('R819','Finish the input warning upper leg. Include the tap capacitance and contact resistance.'),
    ('R820','Finish the ratiometric reference upper leg before C810.'),
    ('R185','Complete the input undervoltage upper leg. Verify cutoff and cold pickup.')):
    repeat(r,'R815',desc)
repeat('R821','R1404','Center the protected input warning window. Measure the lower leg as a series pair.')
setpart('R816','40.2k /0.1% 25ppm','40k2 0.1%',parts['R816']['Description'],
        'TNPW060340K2BEEA','Vishay','C2088702','https://www.vishay.com/docs/28758/tnpw_e3.pdf')
setpart('R812','100k /0.01% 2ppm','100k 0.01%',parts['R812']['Description'],
        copy='R815',footprint='E920_PLTU0805')
parts['R812'].update(MPN='PLTU0805U1003LST5',SupplierMPN='PLTU0805U1003LST5',Manufacturer='Vishay',LCSC='',
    Datasheet='https://www.vishay.com/docs/60131/pltu.pdf',ProcurementRoute='JLC_GLOBAL',
    ProcurementURL=parts['D122']['ProcurementURL'],Height='0.84 mm review envelope')
setpart('R814','33.2k /0.05% 5ppm','33.2k 0.05%',parts['R814']['Description'],
        'RN73H1JTTD3322A05','KOA Speer','C4071841','https://www.koaspeer.com/catimages/Products/RN73H/RN73H.pdf',
        copy='R815',footprint='E920_RN73H_1J')
parts['R814']['Height']='0.55 mm review envelope'
for r in ('C802','C805'):
    setpart(r,'4.7n /50V C0G 1%','4n7 C0G',parts[r]['Description'],
            'C0603X472F5GACAUTO','KEMET','C2404500','https://jlcpcb.com/partdetail/KEMET-C0603X472F5GACAUTO/C2404500')
    parts[r]['Capacitance_Condition']='Require 4.606 to 4.794 nF installed per part. Bound CT slew at actual VIN.'
    parts[r]['Height']='1.10 mm review envelope'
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

# Main buck, forced PWM. TI SLVSDU5A and drawing RTE0016F.
setpart('U151','TPS57112CQRTERQ1','TPS57112C-Q1','2 A synchronous logic buck. Qualify soft start, PH ringing and external compensation.',
        'TPS57112CQRTERQ1','Texas Instruments','C1855839',
        'https://www.ti.com/lit/ds/symlink/tps57112c-q1.pdf',footprint='E920_RTE0016F')
parts['U151']['Height']='0.80 mm review envelope'
repeat('C153','C532','10 nF soft start. Check SS/TR to VSENSE handover on every restart.',
       '10n /50V C0G 5%','10n C0G')
repeat('C154','C158','Bootstrap between BOOT and PH at U151.13 and U151.12.',
       '100n /50V X7R 10%','100n 50V')
for ref in ('R155','R157'):
    repeat(ref,'R521','Half of the parallel VSENSE top leg. Kelvin sense at the C157 output bank.',
           '12.7k /0.01% 5ppm','12k7 0.01%')
setpart('R174','400k /0.1% 25ppm','400k 0.1%','Trim in parallel with R156.',
        'AR05BTCW4003','Viking','C3013969','https://www.lcsc.com/product-detail/C3013969.html',copy='R521')
setpart('R175','232k /0.1% 25ppm','232k 0.1%','RT to local AGND. Verify oscillator, startup frequency division and power budget.',
        'RT0805BRD07232KL','YAGEO','C865315','https://www.lcsc.com/product-detail/C865315.html',copy='R521')
setpart('R183','19.1k /0.1% 25ppm','19.1k 0.1%','Compensation zero resistor in series with C177.',
        'RT0603BRD0719K1L','YAGEO','C861184','https://jlcpcb.com/partdetail/YAGEO-RT0603BRD0719K1L/C861184',copy='R501',footprint='R_0603_1608Metric')
setpart('C177','1.8n /50V C0G 1%','1n8 C0G','COMP to AGND through R183. Use the specified dielectric.',
        'GCM1885C1H182FA16J','Murata','C17323569','https://www.lcsc.com/product-detail/C17323569.html',copy='C532')
setpart('C178','75p /100V C0G 1%','75p C0G','Pole capacitor directly across COMP and AGND.',
        'C0603C750F1GACTU','KEMET','C2347797','https://jlcpcb.com/partdetail/KEMET-C0603C750F1GACTU/C2347797',copy='C532')
setpart('C170','220p /50V C0G 1%','220p 1%','Feedforward across both upper VSENSE resistors. Limit pickup and parasitic C.',
        'C0603C221F5GACAUTO','KEMET','C1864732','https://www.lcsc.com/product-detail/C1864732.html',copy='C170')
# Limit the gate error from U151 leakage. Recheck U154 drive at minimum high-state current.
repeat('R164','R167','Discharge gate pull-up from local storage. Check overlap on both edges.')
for r,value,mpn,code,desc in [
    ('R159','1.3k','CRCW06031K30FKEA','C844534','RUN series leg. Check the static driver and shunt timing.'),
    ('R166','680R','CRCW0603680RFKEA','C844802','EN upper leg. Bound the internal U151 pull-up across bias states.'),
    ('R167','2.7k','CRCW06032K70FKEA','C844770','EN pull-down. Check the partial-power state and active drive.')]:
    setpart(r,value+' /1%',value+' 1%',desc,mpn,'Vishay',code,parts[r]['Datasheet'])
repeat('C179','C155','Fourth output reservoir directly behind L151. Check minimum differential C, ripple and startup.')
repeat('U1402','U202','Delay sensor excitation until the 3.3 V source has started. Reset immediately on a falling warning.')
repeat('R1406','R133','Hold U1401 EN low below the supervisor power-on guarantee.')
repeat('R1405','R133','Feed U1401 EN from CORE through the U1402 open-drain inhibit.')
repeat('C1410','C809','Local U1402 bypass. Keep both pins close to U1402.')
repeat('R133','R814','INA upper arm. Check protected-line thermal load, cold release, cutoff and rapid retry.')
setpart('R135','20M /1%','20M 1%','Low DC hysteresis. Check contamination current, lag and comparator leakage.',
    'RTT032005FTP','RALEC','C332692','https://www.lcsc.com/product-detail/C332692.html')
setpart('C135','150p /50V C0G 1%','150p C0G','Transient hysteresis feedforward around R135. Verify discharge tail and injection.',
    'GCM1885C1H151FA16D','Murata','C17493705','https://jlcpcb.com/partdetail/18622902-GCM1885C1H151FA16D/C17493705')
parts['R135']['Height']='0.65 mm review envelope'

setpart('D122','24V Zener /SOD123F 1%','24V 1%',parts['D122']['Description'],
    'BZT52H-A24-QX','Nexperia','C7507867','https://assets.nexperia.com/documents/data-sheet/BZT52H-Q_SER.pdf')
parts['D122']['ProcurementURL']='https://item.szlcsc.com/8598932.html'
setpart('C810','470p /50V C0G 1%','470p C0G','Suppress coupling into U804 REF. Check socket eligibility on both rail edges and startup.',
    'GCM1885C1H471FA16D','Murata','C3907937','https://www.lcsc.com/product-detail/C3907937.html',copy='C135')
setpart('C811','16p /50V C0G 1%','16p C0G','Filter input ripple at U804A. Require 16 to 25 pF total including IC, board and probe.',
        'GCM1885C1H160FA16J','Murata','C20042082','https://www.lcsc.com/product-detail/C20042082.html',
        copy='C810',footprint='E920_GCM18_C0G')
parts['C811']['Height']='0.90 mm review envelope'
parts['C810']['Footprint']='RevB:E920_GCM18_C0G'
# TDK PA/PB/PC, Murata GRM32 reflow Table 2 and KEMET IPC nominal.
# Same panel positions, values and suppliers. Install one TNPW at R811.
for name,sites in [('CGA3','C139 C1211'), ('CGA4','C101 C123 C1103 C1104 C1111'),
                   ('GRM32','C121 C122'), ('KEMET_0603','C132 C170 C178 C802 C805'),
                   ('KEMET_0805','C138 C801 C1408'), ('KEMET_1210','C1102'),
                   ('TNPW_0603','R811 R816')]:
    for r in sites.split():
        parts[r]['Footprint']='RevB:E920_'+name
        changed.add(r)
setpart('R811','4.53k /0.1% 25ppm','4k53 0.1%',parts['R811']['Description'],
        'TNPW06034K53BEEA','Vishay','C2075111','https://www.vishay.com/docs/28758/tnpw_e3.pdf')
parts['R811']['Height']='0.65 mm review envelope'

# Table 2 reflow for ±0.1 mm 1608 automotive and GRM C0G parts.
# Retain existing compliant E912 1 µF and the dedicated interlock pair.
reflow=[r for r,v in parts.items() if not v['dnp'] and v.get('MPN','').startswith(('GCM188','GRM188'))
        and not any(k in v['Footprint'] for k in ('E912_MURATA','E920_GCM18'))]
assert len(reflow)==51
for r in reflow:
    parts[r]['Footprint']='RevB:E920_MURATA_1608'
    changed.add(r)
for r,pin in (('R1007','U201 MOSI'),('R1008','U201 SCK'),('R1009','U1001 SDO'),('R1010','U201 CS')):
    setpart(r,'56R /1%','56R','Source termination at '+pin+'. Verify pulses, ringing and timing at both receivers.',
        'CRCW040256R0FKED','Vishay','C482209','https://www.vishay.com/docs/20035/dcrcwe3.pdf',
        copy='R1203',footprint='E920_CRCW0402')
    parts[r]['Height']='0.40 mm review envelope'

repeat('R184','R165','Parallel discharge arm at Q152. Verify shunt timing and current sharing.','4.7R /1% DISCHARGE','4.7R 1%')
parts['Q152']['Description']=parts['Q152']['Description'].replace('through R165','through R165 and R184')
changed.add('Q152')

def rte_land():
    """TI RTE0016F, 4219119/A. Coordinates and paste are the board examples."""
    name='E920_RTE0016F'
    lines=[f'(footprint "{name}" (version 20241229) (generator pcbnew) (layer "F.Cu")',
           '(descr "RTE0016F. 0.5 mm pitch. EP17 requires planar filled capped vias.") (attr smd)']
    for field,value,yy in [('Reference','REF**',-2.55),('Value',name,2.55)]:
        lines.append(f'(property "{field}" "{value}" (at 0 {yy}) (layer "F.Fab") (effects (font (size 0.65 0.65) (thickness 0.1))))')
    for i in range(16):
        row,arm=divmod(i,4)
        offset=(arm-1.5)*.50
        x,y=[(-1.40,offset),(offset,1.40),(1.40,-offset),(-offset,-1.40)][row]
        w,h=(.24,.60) if row in (1,3) else (.60,.24)
        # JLC minimum land width is 0.25 mm. Widen 5 µm on either side,
        # keeping TI paste, copper length, row spacing and nominal terminal center.
        a,b=(.25,.60) if row in (1,3) else (.60,.25)
        lines.append(f'(pad "{i+1}" smd roundrect (at {x} {y}) (size {a} {b}) (layers "F.Cu" "F.Mask") (roundrect_rratio 0.20) (solder_mask_margin 0.025))')
        lines.append(f'(pad "" smd roundrect (at {x} {y}) (size {w} {h}) (layers "F.Paste") (roundrect_rratio 0.208333333))')
    lines.append('(pad "17" smd roundrect (at 0 0) (size 1.65 1.65) (layers "F.Cu" "F.Mask") (roundrect_rratio 0.03030303) (solder_mask_margin 0.025))')
    lines.append('(pad "" smd roundrect (at 0 0) (size 1.51 1.51) (layers "F.Paste") (roundrect_rratio 0.03311258))')
    for x,y,layer,w in [(1.95,1.95,'CrtYd',.05),(1.50,1.50,'Fab',.10)]:
        lines.append(f'(fp_rect (start {-x} {-y}) (end {x} {y}) (stroke (width {w}) (type solid)) (fill none) (layer "F.{layer}"))')
    for layer,r in [('Fab',.14),('SilkS',.105)]:
        c=-1.08 if layer=='Fab' else -1.49
        lines.append(f'(fp_circle (center {c} {c}) (end {c+r} {c}) (stroke (width 0.12) (type solid)) (fill solid) (layer "F.{layer}"))')
    (OUT/'libraries/RevB.pretty'/(name+'.kicad_mod')).write_text(chr(10).join(lines+[')'])+chr(10))
rte_land()

def logic_symbol():
    """TPS57112C-Q1. Retain the reviewed sheet grid and graphic convention."""
    name='E920_TPS57112C'
    key='H2:'+name
    record=f'(symbol "{key}" (pin_names (offset 1.27) hide) (in_bom yes) (on_board yes) '
    for k,v in [('Reference','U'),('Value',name),('Footprint','RevB:E920_RTE0016F'),('Datasheet',parts['U151']['Datasheet'])]:
        record+=f'(property "{k}" "{v}" (at 0 0 0) (effects (font (size 1.524 1.524)) (hide yes))) '
    record+=f'(symbol "{name}_0_1" (rectangle (start -27.94 82.55) (end 27.94 -82.55) (stroke (width 0.29) (type default)) (fill (type background))) '
    body=f'(symbol "{name}_1_1" '
    left=[(1,'VIN',57.15,'power_in'),(2,'VIN',49.53,'power_in'),(16,'VIN',41.91,'power_in'),
          (9,'SS/TR',31.75,'passive'),(8,'RT/CLK',24.13,'input'),(7,'COMP',16.51,'passive'),
          (15,'EN',-24.13,'input'),(5,'AGND',-54.61,'power_in'),(3,'GND',-62.23,'power_in'),
          (4,'GND',-69.85,'power_in'),(17,'EP / GND',-77.47,'power_in')]
    right=[(13,'BOOT',77.47,'passive'),(10,'PH',57.15,'power_out'),(11,'PH',49.53,'passive'),
           (12,'PH',41.91,'passive'),(6,'VSENSE',1.27,'input'),(14,'PWRGD',-77.47,'open_collector')]
    assert sorted(a[0] for a in left+right)==list(range(1,18))
    for sign,row in [(-1,left),(1,right)]:
        for pin,title,dy,kind in row:
            align='left' if sign<0 else 'right'
            record+=f'(text "{title}" (at {sign*26.0604} {dy} 0) (effects (font (size 1.5748 1.5748)) (justify {align}))) '
            body+=f'(pin {kind} line (at {sign*33.02} {dy} {0 if sign<0 else 180}) (length 5.08) (name "{title}" (effects (font (size 1.4224 1.4224)))) (number "{pin}" (effects (font (size 1.2192 1.2192))))) '
    lib[key]=record+') '+body+'))'
    return key
logic_key=logic_symbol()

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
        if upper=='R816':
            res(upper,col,82.55)
            wire(col,69.85,col,77.47)
            label(source,col,69.85)
        else:
            res(upper,col,64.77)
            res('R819' if upper=='R812' else 'R820',col,82.55)
            wire(col,55.88,col,59.69)
            label(source,col,55.88)
            wire(col,69.85,col,77.47)
            label(node+'_MID',col,69.85,local=True)
        res(lower,col,107.95)
        for a,b in [(87.63,y),(y,102.87),(113.03,120.65)]:wire(col,a,col,b)
        if lower=='R813':
            label('MON_RETURN',col,120.65,local=True)
            res('R821',col,125.73)
            wire(col,130.81,col,133.35)
            label('GND',col,133.35)
        else:label('GND',col,120.65)
        wire(col,y,num(col+5.08),y);junction(col,y);label(node,num(col+5.08),y)
    vertical('C810',181.61,96.52,'SD_REF','GND')
    vertical('C811',209.55,96.52,'INPUT_MON','GND')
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
            if 'Height' in parts[r] and '(property "Height"' not in line:
                x,y=xy(line)[0]
                index=line.index('(property "Assembly"')
                line=line[:index]+f'(property "Height" {quote(parts[r]["Height"])} (at {x} {y} 0) (effects (font (size 1.524 1.524)) (hide yes))) '+line[index:]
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
    text('320 kHz init  /  20 MHz data  /  10 MHz retry',304.8,342.9)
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
        'Scope the excitation load after U151 starts. Check short interruptions.',
        'PS/SYNC low selects fixed PWM. VSEL is low. PG and FB2 are unused.')):
        text(line,20.32,284.48+5.08*i)
    return result

def logic(lines):
    result=[l for l in lines if not (l.startswith(('(wire ','(junction ')) and '281.94 104.14' in l)]
    assert len(lines)-len(result)==4
    result=[l for l in result if '(xy 543.56 71.12) (xy 558.8 71.12)' not in l]
    assert len(lines)-len(result)==5
    # RT and COMP use separate nets. Reassign C153 to SS.
    result=[l for l in result if not (l.startswith(('(wire ','(junction ')) and '281.94 111.76' in l)]
    assert len(lines)-len(result)==8
    wire(281.94,96.52,281.94,121.92)
    wire(304.8,104.14,299.72,104.14);label('3V3_RT',299.72,104.14,reverse=True)
    wire(304.8,111.76,299.72,111.76);label('3V3_COMP',299.72,111.76,reverse=True)
    result=[l.replace('538.48 ','529.59 ') if l.startswith('(symbol (lib') and ref_of(l)=='R153'
            else l.replace('(xy 533.4 71.12)','(xy 524.51 71.12)') for l in result]
    instance('R177','H2:R_e1a86e8',547.37,71.12,'h')
    wire(534.67,71.12,538.48,71.12);wire(538.48,71.12,542.29,71.12)
    wire(538.48,71.12,538.48,78.74);junction(538.48,71.12);label('3V3_SERIES',538.48,78.74,reverse=True)
    wire(552.45,71.12,558.8,71.12)
    # The lower-right field includes the complete timing circuit and
    # two columns of review points. Keep the legend clear of all devices.
    result=[l for l in result if not(l.startswith('(text ') and ' (at 355.6 ' in l and 235<xy(l)[0][1]<369)]
    # Two parallel 12k7 feed legs. Retire the VSEL and NC bundle in full.
    stale=['373.38 ','391.16 157.48','391.16 175.26','391.16 177.8','370.84 177.8']
    result=[l for l in result if not any(s in l for s in stale) and not l.startswith('(symbol "H2:LM63625')
            and not (l.startswith('(symbol (lib_id') and ref_of(l)=='R157')]
    libs.add(logic_key)
    result=[l.replace('(lib_id "H2:LM63625DQPWPRQ1_d79aee4"','(lib_id "'+logic_key+'"')
            .replace('3V3_VCC_INTERNAL','3V3_SS')
            .replace('1 V × (1 + 4.7k / (2k ∥ 1M)) = 3.3547 V.', '0.8 × (1 + 6k35 / (2k ∥ 400k)) = 3.3527 V.')
            .replace('C155, C156 and C157 form','C155–C157 and C179 form')
            .replace('R155 and C170 sense','R155, R157 and C170 sense').replace('U151 RESET_N','U151 PWRGD') for l in result]
    junction(294.64,78.74);wire(294.64,78.74,294.64,86.36);wire(294.64,86.36,304.8,86.36)
    junction(381,78.74);wire(381,78.74,381,86.36);wire(370.84,86.36,381,86.36)
    junction(403.86,83.82);junction(403.86,111.76)
    res('R157',384.81,99.06,"vl")
    wire(384.81,83.82,403.86,83.82);wire(384.81,83.82,384.81,93.98)
    wire(384.81,104.14,384.81,111.76);wire(384.81,111.76,403.86,111.76)
    text('Frequency and compensation',350.52,233.68,True)
    text('Input damping',525.78,233.68,True)
    # Shunt legs share the same power and drain nodes. Place both on
    # the same sheet so assembly and inspection see the parallel pair.
    original=len(result)
    result=[l.replace('through R165.', 'through R165 and R184.') for l in result
            if not (l.startswith('(wire ') and ('(xy 325.12 220.98) (xy 325.12 254)' in l
            or '(xy 325.12 264.16) (xy 325.12 274.32)' in l))]
    assert len(result)==original-2
    res('R184',335.28,259.08)
    wire(325.12,220.98,325.12,248.92);wire(325.12,248.92,325.12,254)
    wire(325.12,264.16,325.12,269.24);wire(325.12,269.24,325.12,274.32)
    for y,end in [(248.92,254),(269.24,264.16)]:
        junction(325.12,y);wire(325.12,y,335.28,y);wire(335.28,y,335.28,end)
    vertical('R175',355.6,260.35,'3V3_RT','GND')
    cap('C178',389.89,271.78)
    res('R183',416.56,260.35);cap('C177',416.56,283.21)
    wire(389.89,250.19,416.56,250.19);wire(389.89,250.19,389.89,266.7)
    wire(416.56,250.19,416.56,255.27);label('3V3_COMP',416.56,250.19)
    wire(416.56,265.43,416.56,271.78);junction(416.56,271.78)
    wire(416.56,271.78,416.56,278.13);wire(416.56,271.78,421.64,271.78);label('3V3_COMP_ZERO',421.64,271.78,local=True)
    wire(416.56,288.29,416.56,293.37);wire(389.89,293.37,416.56,293.37)
    wire(389.89,276.86,389.89,293.37);label('GND',416.56,293.37)
    vertical('C179',473.71,260.35,'3V3_SOURCE','GND')
    cap('C175',537.21,254);res('R176',537.21,271.78)
    wire(537.21,243.84,537.21,248.92);label('3V3_VIN',537.21,243.84)
    wire(537.21,259.08,537.21,262.89);wire(537.21,262.89,537.21,266.7)
    wire(537.21,262.89,542.29,262.89);label('C175_RETURN',542.29,262.89);junction(537.21,262.89)
    wire(537.21,276.86,537.21,279.4);label('GND',537.21,279.4)
    for i,s in enumerate(['Verify 570–1090 kHz at full bias and both startup frequency transitions.',
        'Check prebias, reverse current, handover from SS and minimum off time.',
        'C179 joins the bank at L151. Sense before both isolation resistors.',
        'Probe PH with a ground spring on the local return.']):
        text(s,350.52,301.0+4.06*i,size=1.73)
    text('Rail qualification',350.52,322.58,True)
    text('Loss and recovery',467.36,322.58,True)
    for i,s in enumerate(['Probe TP151, TP203, the card and U201.',
       'Test both directions at 180 mA card and 630 mA total step.',
       'Include the radio, display, retries and backup charger.',
       'Capture PG, RUN, EN, reset, SD traffic and rails together.',
       'Require 20 ms continuous valid rails before any access.']):
        text(s,350.52,332.74+5.08*i)
    for i,s in enumerate(['Check 0.30 V by 4.2 ms without rebound.',
       'After reset hold, check ≤0.10 V at the next EN rise.',
       'The GNSS store remains live on sheet 09.',
       'Show the real gap against the measured F1 interruption.',
       'Require BLE and first durable sync within 5 s from F1.',
       'Exercise partial sags separately. Check reverse current.']):
        text(s,467.36,332.74+5.08*i)
    return result

def source_damping(lines):
    # Keep the sheet ports and cross-sheet links. Use a short local name
    # at each driving pin. No functional firmware net or port is renamed.
    for r,name,y in (('R1007','MOSI_OUT',96.52),('R1008','SCK_OUT',104.14),
                     ('R1009','SDO_OUT',187.96),('R1010','CS_OUT_N',119.38)):
        reply=(r=='R1009')
        if reply!=(sheet=='Expansion_CAN'):continue
        x1,x2,x=(78.74,152.4,118.11) if reply else (365.76,393.7,383.54)
        old,=[z for z in lines if z.startswith('(wire ') and f'(xy {x1} {y}) (xy {x2} {y})' in z]
        lines.remove(old)
        wire(x1,y,round(x-5.08,2),y)
        wire(round(x+5.08,2),y,x2,y)
        label(name,x2 if reply else x1,y,local=True,reverse=reply)
        extra[-1]=extra[-1].replace('(justify left)','(justify left bottom)').replace('(justify right)','(justify right bottom)')
        instance(r,'H2:R_e1a86e8',x,y,'h',dy=.48)
    return lines

for path in sorted(SRC.glob('*.kicad_sch')):
    sheet=path.stem
    lines=path.read_text().splitlines()
    if sheet in ('GPS','Power_5V','Power_3V3','Storage','Sensor_Supply','ESP32','Expansion_CAN'):
        extra=[];libs=set()
        path_id=re.search(r'\(path "([^"]+)"',next(l for l in lines if l.startswith('(symbol (lib_id')))[1]
        if sheet=='Storage':lines=storage(lines)
        if sheet=='Power_5V':
            old='(xy 35.56 172.72) (xy 35.56 195.58)'
            assert sum(old in p for p in lines)==1
            lines=[p for p in lines if old not in p]
            wire(35.56,172.72,35.56,177.8)
            label('5V_UV_MID',35.56,177.8,local=True)
            res('R185',35.56,182.88)
            wire(35.56,187.96,35.56,195.58)
        if sheet=='Power_3V3':lines=logic(lines)
        if sheet=='Sensor_Supply':lines=sensor(lines)
        if sheet in ('ESP32','Expansion_CAN'):lines=source_damping(lines)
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
