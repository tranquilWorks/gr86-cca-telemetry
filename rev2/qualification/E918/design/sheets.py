"""Build the E9.18 native KiCad hierarchy from sealed E9.17. Only fresh outputs."""
from pathlib import Path
from lands import patterns
import json,re,uuid,shutil,sys

OLD=Path(__file__).resolve().parents[2]/'E917'
SRC=OLD/'cad'
OUT=Path(sys.argv[1]).resolve()
assert __debug__ and not OUT.exists(), "Use a new scratch project with assertions"
shutil.copytree(SRC,OUT)
patterns(OUT)
def uid(key):
    return str(uuid.uuid5(uuid.NAMESPACE_URL,'gr86/e918/'+key))
def quote(s):return json.dumps(s,ensure_ascii=False)
parts=json.loads((OLD/'parts.json').read_text())
removed='U153 U155 Q154 Q155 Q156 C166 C167 C169 C206 R158 R168 R169 R170 R171 R172 R173'.split()
for ref in removed:del parts[ref]
changed=set()
def setpart(r,value,drawing,desc,mpn=None,maker=None,code=None,url=None,copy=None,footprint=None):
    old=parts.get(r,{})
    p=parts[r]=dict(parts[copy] if copy else old)
    p.update(Reference=r,id=old.get('id',uid(r)),Description=desc,Value=value,Drawing=drawing,
             Qualification='E9.18 engineering HOLD. Verify exact grade, intake, placement, limits and first article.')
    if footprint:p['Footprint']='RevB:'+footprint
    if mpn:
        assert maker and url and code
        p.update(MPN=mpn,SupplierMPN=mpn,Manufacturer=maker,LCSC=code,Datasheet=url,
                 ProcurementRoute='JLC_LIBRARY_RECHECK',ProcurementURL='https://jlcpcb.com/partdetail/'+code)
    changed.add(r)
sei='SEI(Stackpole Elec)'
rncf='https://seielect.com/Catalog/SEI-RNCF.pdf'
setpart('R138','15R8 /0.1% 25ppm','15R8 0.1%','Series trim for the 5 V lower leg. Kelvin return to AGND.', 'RNCF0603BTE15R8',sei,'C2492548',rncf)
setpart('R122','2.49k /0.01% 2ppm','2.49k 0.01%','Lower leg in series with R138 to quiet AGND. Include assembly and life shift.',
        'RNCF0805TKW2K49',sei,'C6277563',rncf)
setpart('R123','10k /0.01% 2ppm','10k 0.01%','Kelvin upper leg. Keep FB clear of SW and BOOT. W temperature grade.',
        'RNCF0603TKW10K0',sei,'C2482678',rncf)
setpart('R156','2k /0.01% 5ppm','2k 0.01%','Lower leg to quiet ground in parallel with R174. Nominal 3.3547 V with R155 and R174.')
setpart('R155','4.7k /0.01% 2ppm','4.7k 0.01%','W grade feedback upper leg, in parallel with C170. Sense before R153.',
        'RNCF0603TKW4K70',sei,'C6195386',rncf)
setpart('R174','1M /0.1%','1M 0.1%','Trim across R156. Keep the feedback tap short and quiet.',copy='R911')
setpart('C170','470p /50V C0G 5%','470p C0G','Feedforward across R155 at the U151 divider. Verify the full loop and load steps.',copy='C132')
setpart('C139','68p /50V C0G 5%','68p C0G','Feedforward across R123. Verify gain, phase and output ripple at both capacitance extremes.',
        'GRM1885C1H680JA01D','Murata Electronics','C85981','https://jlcpcb.com/partdetail/MurataElectronics-GRM1885C1H680JA01D/C85981')
setpart('C140','22u /25V X7R 10%','22u 25V','Local at L121 output. Budget C140 and C1401 separately from C127 and C128.',copy='C1401')
setpart('C156','22u /25V X7R 10%','22u 25V','Local bank at L151.2 with C155 and C157. Verify effective capacitance and loop response.',copy='C155')
setpart('C204','22u /25V X7R 10%','22u 25V','Module bypass. Check power during boot, SD writes and radio bursts at the actual load pins.',copy='C155')
setpart('C407','470mF /5.4V EDLC','470mF 5.4V','Factory insert after SMT. Positive lead 1 at GPS_STORE. Round hole pair on 11.8 mm pitch. Gauge seating, vent and hole fill.',footprint='E918_PHV474')
setpart('Q121','BSS123Q-7 /EN FOLLOWER','BSS123Q','Gate 1 from U123 OUTA, source 2 to EN, drain 3 to 5V_VIN. Check transient tracking and module pin limits.',
        'BSS123Q-7','Diodes Incorporated','C460187','https://www.diodes.com/datasheet/download/BSS123Q.pdf',copy='Q153')
setpart('C132','1n /50V C0G','1n C0G','EN filter. Keep close to U121 pin 18. Verify charge and rapid input collapse.',copy='C1201')
setpart('C134','1n /50V C0G','1n C0G','INA filter. Check UV timing and transient feedthrough together with C135.',copy='C1201')
setpart('R125','18k /0.1%','18k 0.1%','Gate pull-down on OUTA. Include R139 and R132 in the loaded bias network.',
        'RT1206BRD0718KL','YAGEO','C870475','https://www.lcsc.com/product-detail/C870475.html')
setpart('R126','2.2k /1%','2.2k 1%','EN pull-down at the Q121 source. Verify leakage and turn-off.',copy='R901')
setpart('U405','TPS70936DBVR','TPS70936DBVR','3.6 V GNSS charger from 3V3_VIN. Enable after CORE_RAILS_GOOD. Verify reverse current and rail order.')
setpart('C802','1n /50V C0G 1%','1n 1%','U801 CT to VIN with C805. Total nominal 2.50 nF. Test card inrush with immediate media load.',
        'C0603C102F5GACAUTO','KEMET','C1864295','https://www.lcsc.com/product-detail/C1864295.html')
setpart('C805','1.5n /50V C0G 1%','1n5 1%','U801 CT to VIN with C802. Confirm full power before bus activity and through retries.',
        'C0603C152F5GACAUTO','KEMET','C1845657','https://www.lcsc.com/product-detail/C1845657.html',copy='C802')
setpart('U801','TPS22917DBVR','TPS22917DBVR','Active high SD switch with reverse blocking. CT to VIN, QOD unused. R809 bleeds the card rail independently.',
        'TPS22917DBVR','Texas Instruments','C2681320','https://www.ti.com/lit/ds/symlink/tps22917.pdf')
parts['C159']['Description']=parts['C159']['Description'].replace('CT timing at both switches','CT timing at U152')
changed.add('C159')
for p in parts.values():
    for k in ('Qualification','Description'):
        if k in p:p[k]=p[k].replace('E9.17 engineering','E9.18 engineering')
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

mos='H2:BSS123Q_E918'
lib[mos]=lib['H2:DMN2056U_E912'].replace('DMN2056U_E912','BSS123Q_E918')

sd='H2:TPS22917DBVR_E918'
lib[sd]=lib['H2:TPS22918DBVR_4bd451a'].replace('TPS22918DBVR_4bd451a','TPS22917DBVR_E918')
def storage(lines):
    for l in lines:
        if l.startswith('(global_label "SD_QOD"'):continue
        if l.startswith(('(wire ','(junction ')) and '220.98 104.14' in l:continue
        if l.startswith('(symbol (lib_id "H2:Rail_GND"') and xy(l)[0]==(238.76,149.86):continue
        if l.startswith('(wire ') and xy(l)[0]==(238.76,147.32):continue
        yield l.replace('TPS22918DBVR_4bd451a','TPS22917DBVR_E918')
    nc(198.12,104.14)
    mark('#PWR13002','#PWR13801',256.54,104.14)
    wire(238.76,147.32,238.76,154.94)
    wire(238.76,154.94,251.46,154.94)
    cap('C805',261.62,142.24)
    wire(238.76,127,261.62,127);junction(238.76,127)
    wire(261.62,127,261.62,137.16)
    wire(261.62,147.32,261.62,154.94)
    wire(251.46,154.94,261.62,154.94);junction(251.46,154.94)
    wire(251.46,154.94,251.46,151.13)
    mark('#PWR13001','#PWR13802',251.46,151.13)

def rail3(lines):
    # Disconnect the entire local branch at its independent sheet anchors.
    # The shared RUN, PG and discharge network, U152 and C162 remain.
    for l in lines:
        if l.startswith(('(symbol (lib_id','(global_label ','(label ','(wire ','(junction ','(no_connect ','(text ')):
            x,y=xy(l)[0]
            if (y>225 and y<374 and x>=332) or (x<154 and 230<y<282) or (153<=x<=185 and 187<y<230):continue
            if l.startswith('(text ')and y==354.33:continue
            if l.startswith('(wire ') and (x,y) in ((426.72,71.12),(426.72,104.14)) and xy(l)[1][0]==426.72:continue
            if l.startswith('(wire ') and xy(l)==[(426.72,157.48),(452.12,157.48)]:continue
        yield l
    # Keep the parallel trim adjacent to the upper leg without a crossover.
    cap('C170',403.86,99.06,'vl')
    instance('R174','H2:R_8551093',441.96,142.24)
    wire(426.72,127,441.96,127)
    wire(441.96,127,441.96,137.16)
    wire(441.96,147.32,441.96,157.48)
    wire(426.72,157.48,441.96,157.48)
    wire(441.96,157.48,452.12,157.48);junction(441.96,157.48)
    for top,bot in [(71.12,83.82),(83.82,93.98),(104.14,111.76),(111.76,127)]:
        wire(426.72,top,426.72,bot)
    wire(403.86,83.82,426.72,83.82);junction(426.72,83.82)
    wire(403.86,83.82,403.86,93.98)
    wire(403.86,104.14,403.86,111.76)
    wire(403.86,111.76,426.72,111.76);junction(426.72,111.76)
    text('Output energy and load steps',25.4,241.3,True)
    text('C155, C156 and C157 form the local output bank at L151.',25.4,251.46)
    text('C204 bypasses the module on the distributed side of R153.',25.4,256.54)
    text('Verify effective capacitance over voltage, temperature and age.',25.4,261.62)
    text('Capture load application and release at both ends of R153.',25.4,266.7)
    text('Do not rely on stored energy to finish a write after power loss.',25.4,271.78)
    text('Check for rebound through the isolated input and external ports.',25.4,354.33)
    text('Rail qualification',355.6,241.3,True)
    text('Source and distribution',355.6,256.54,True)
    text('Measure the source at TP151. Probe the load rail at TP203, the card and U201.',355.6,266.7)
    text('Verify 180 mA card steps and 630 mA full steps in both directions.',355.6,271.78)
    text('Include the radio, display load, media retries and the backup charger.',355.6,276.86)
    text('Qualify before recording',355.6,297.18,True)
    text('Capture PG, RUN, EN, MCU reset, SD traffic and the rail voltages together.',355.6,307.34)
    text('Keep a continuous 20 ms rail observation before the first write and each restart.',355.6,312.42)
    text('Check durable logging and BLE within five seconds of the F1 crossing.',355.6,317.5)
    text('Shutdown and return',355.6,337.82,True)
    text('Verify decay to 0.30 V by 4.2 ms with no rebound. Include prebias and short cycles.',355.6,347.98)
    text('C162 supports the shutdown circuit. The GNSS store remains live on sheet 09.',355.6,353.06)
    text('Show the recording gap against the independently timed interruption.',355.6,358.14)

def rail5(lines):
    for l in lines:
        if l.startswith('(symbol (lib_id') and ref_of(l)=='R125':continue
        if l.startswith('(wire ') and xy(l)[0] in ((152.4,195.58),(180.34,195.58)) and xy(l)[1][1]==195.58:continue
        if l.startswith('(text ')and xy(l)[0][0]==176.53:continue
        # Keep the clamp ground symbol separate from the MOSFET drain.
        if l.startswith('(symbol (lib_id') and ref_of(l) in ['D122','#PWR04806']:
            l=re.sub(r'\(at ([-.0-9]+) ',lambda m:'(at '+num(float(m[1])-5.08)+' ',l)
        elif l.startswith('(wire ') and '(xy 175.26 ' in l:
            l=l.replace('(xy 175.26 ','(xy 170.18 ')
        yield l
    cap('C140',454.66,109.22)
    wire(454.66,86.36,454.66,104.14)
    wire(454.66,114.3,454.66,124.46)
    wire(454.66,124.46,480.06,124.46);junction(480.06,124.46)
    instance('Q121',mos,175.26,185.42,'fet',dx=-12,dy=10.16)
    wire(187.96,171.45,187.96,175.26);label('5V_VIN',187.96,171.45)
    wire(152.4,195.58,162.56,195.58);junction(162.56,195.58)
    wire(162.56,185.42,162.56,195.58)
    res('R125',162.56,212.09)
    wire(162.56,195.58,162.56,207.01);wire(162.56,217.17,162.56,236.22)
    wire(162.56,236.22,187.96,236.22)
    text('RT open  /  500 kHz',199.39,160.02,size=1.62)
    text('Check VIN and EN at U121.',169.0,278.13)
    text('Keep EN within VIN + 0.3 V.',169.0,283.21)
    text('Include rapid input collapse.',169.0,288.29)

updates={
 '[05 / 10 / 19]':'[05 / 09 / 10 / 19]',
 '[04 / 10 / 19]':'[04 / 09 / 10 / 19]',
 '[04 / 05 / 10]':'[04 / 05 / 09 / 10]',
 '[04 / 05 / 19]':'[04 / 05 / 09 / 19]',
 'R401 isolates U403. U405 waits for the U151 enable signal.':'R401 isolates U403. U405 waits for CORE_RAILS_GOOD.',
 'C802 controls turn-on slew. R809':'C802 and C805 return to VIN.',
 'connects the card rail to the quick':'R809 bleeds the card supply even',
 'output discharge pin.':'when the input is off. Leave QOD open.',
 'U152      U151      U153':'U152      U151      Q152',
 'Main 3.3 V supply and reservoir sequencing':'Main 3.3 V supply and controlled discharge',
 'R155 senses before R153. Keep both legs 5 ppm/K.':'R155 and C170 sense before R153.',
 'R156 returns directly to GND. Nominal':'Return R156 and R174 to quiet GND.',
 '1 V × (1 + 4.7k / 2k) = 3.350 V.':'1 V × (1 + 4.7k / (2k ∥ 1M)) = 3.3547 V.',
 'Before changing sources, verify that each reservoir is below 0.2 V.':'Before changing sources, verify C162 and the main rails below 0.2 V.',
 'Check C162 and C206 separately.':'Keep the GNSS backup terminal isolated.',
 'C162 and C206 are polarized, with pin 1 positive.':'C162 pin 1 is positive. Keep R153 in the load path.',
 'Verify Q155 cutoff and C206 dwell on sheet 05. Leave C203 open.':'Verify the rail at TP203 before logging. Leave C203 open.',
 'R125 and R126 scale the release signal for U121.':'Q121 takes its drain supply from the protected input.',
 'Capture U123 OUTA and U121 EN together at dropout.':'Check OUTA, Q121 gate and U121 EN together.',
 'Fit C407 on the rear after reflow. Verify polarity and vent clearance.':'Factory fit C407 on the rear after SMT. Gauge both holes and vent clearance.',
}
def translate(l):
    l=l.replace('E9.17 engineering','E9.18 engineering').replace('B3-E9.17','B3-E9.18').replace('2026-12-20','2026-12-21')
    if sheet=='GPS' and l.startswith('(global_label "3V3_BUCK_ENABLE"'):l=l.replace('3V3_BUCK_ENABLE','CORE_RAILS_GOOD')
    if l.startswith('(text '):
        for a,b in updates.items():l=l.replace(quote(a),quote(b))
    if l.startswith('(symbol (lib_id'):
        r=ref_of(l)
        assert r not in removed,r
        if r in ('R132','R156'):
            left,right=('149.76','155.0416')if r=='R132'else('424.08','429.3616')
            l=l.replace('(at '+right+' ','(at '+left+' ').replace('(justify left)','(justify right)')
        if r in changed:
            for k,v in parts[r].items():
                if k not in ('id','dnp'):l=field(l,k,v)
    return l
for path in sorted(SRC.glob('*.kicad_sch')):
    sheet=path.stem
    lines=path.read_text().splitlines()
    extra=[];libs=set()
    if sheet=='GPS':
        text('[04 / 05 / 10 / 19]',40.64,271.78,size=1.42)
        lines[-1:]=extra+[')']
    if sheet in ['Power_5V','Power_3V3','Storage']:
        page,conv={'Power_5V':('04',rail5),'Power_3V3':('05',rail3),'Storage':('13',storage)}[sheet]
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
fp.write_text(fp.read_text().rstrip()[:-1]+(lib[mos]+'\n'+lib[sd]).replace('"H2:','"')+'\n)\n')
pr=OUT/'GR86_Rev1.kicad_pro'
s=pr.read_text()
ex=json.loads(s)['erc']['erc_exclusions']
assert len(ex)==1 and 'ea7d0c87-3049-5e53-b44b-93ad2bfb03f0' in ex[0][0]
# The lone exclusion was specific to U153. No exclusion applies to E9.18.
s=re.sub(r'"erc_exclusions": \[.*?\n    \]', '"erc_exclusions": []',s,flags=re.S)
assert not json.loads(s)['erc']['erc_exclusions']
pr.write_text(s)
(OUT.parent/'parts.json').write_text(json.dumps(parts,ensure_ascii=False,indent=1)+'\n')
print('E918 sheets',len(list(OUT.glob('*.kicad_sch'))),'records',len(parts),'HOLD')
