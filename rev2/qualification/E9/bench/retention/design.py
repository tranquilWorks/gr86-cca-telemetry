"""RB1 isolated retention experiment. Run with KiCad 9 pcbnew, then export XML and run layout.py."""
from pathlib import Path
from uuid import uuid5,NAMESPACE_URL
import csv,json,os
os.chdir(Path(__file__).resolve().parent)
def uid(k):return str(uuid5(NAMESPACE_URL,'gr86.lab.rb1/'+k))
def q(s):return json.dumps(s,ensure_ascii=False)
def fx(size=1.27,extra=''):return f'(effects (font (size {size} {size})) {extra})'
def line(x,y,x2,y2,width=.254):
    return f'(polyline (pts (xy {x} {y})(xy {x2} {y2}))(stroke(width {width})(type default))(fill(type none)))'
def box(x,y):
    return f'(rectangle (start {-x} {y})(end {x} {-y})(stroke(width 0.254)(type default))(fill(type background)))'
def prop(key,value,x,y,visible=False):
    return f'(property {q(key)} {q(value)} (at {x} {y} 0) {fx()} {"" if visible else "(hide yes)"})'
def sym(name,ref,shape,pins,show=False):
    a=f'(symbol "{name}" (pin_names (offset 0.76) {"" if show else "(hide yes)"}) (exclude_from_sim no) (in_bom yes) (on_board yes) '
    if not show:a+='(pin_numbers (hide yes))'
    a+=prop('Reference',ref,0,10.16,True)+prop('Value',name,0,-10.16,True)
    a+=prop('Footprint','',0,0)+prop('Datasheet','',0,0)+prop('Description','',0,0)
    a+=f'(symbol "{name}_0_1" {shape})(symbol "{name}_1_1" '
    for i,(label,x,y,angle,length) in enumerate(pins,1):
        a+=f'(pin passive line (at {x} {y} {angle}) (length {length})(name "{label}" {fx(1.05)})(number "{i}" {fx(1)}))'
    symbols[name]=a+'))'
    pinout[name]=pins
symbols={};pinout={}
sym("SenseOR","U",box(10.16,7.62),[('IN',-15.24,5.08,0,5.08),('GND',-15.24,0,0,5.08),('~{CE}',-15.24,-5.08,0,5.08),('NC',15.24,-5.08,180,5.08),('ST',15.24,0,180,5.08),('OUT',15.24,5.08,180,5.08)],True)
sym("R","R",box(3.81,1.27),[('1',-6.35,0,0,2.54),('2',6.35,0,180,2.54)])
for polarized in (0,1):
    shape=line(-2.54,.635,2.54,.635,.42)+line(-2.54,-.635,2.54,-.635,.42)
    if polarized:shape+=line(-2.54,2.54,-1.27,2.54)+line(-1.905,1.905,-1.905,3.175)
    sym('Bulk' if polarized else 'Bypass','C',shape,[('1',0,5.08,270,4.445),('2',0,-5.08,90,4.445)])
sym("Port","J",box(3.81,3.81),[('1',6.35,1.27,180,2.54),('2',6.35,-1.27,180,2.54)],True)
sym("Probe","TP",'(circle(center 0 1.27)(radius 1.27)(stroke(width 0.254)(type default))(fill(type none)))',[('1',0,-2.54,90,2.54)])
Path('RB1.kicad_sym').write_text('(kicad_symbol_lib(version 20241209)(generator kicad_symbol_editor)\n'+'\n'.join(symbols.values())+')')
for t,kind,lib in [('sym','sym','RB1.kicad_sym'),('fp','fp','RB1.pretty')]:
    Path(t+'-lib-table').write_text('('+kind+'_lib_table (version 7)(lib (name "RB1")(type "KiCad")(uri "${KIPRJMOD}/'+lib+'")(options "")(descr "RB1 local library")))')
root=uid('root')
sch=['(kicad_sch(version 20250114)(generator eeschema)(uuid "'+root+'")(paper "A4")',
     '(title_block(title "GNSS retention  /  instrument fixture")(rev "RB1")(company "GR86   /   E9    •    #56"))',
     '(lib_symbols '+'\n'.join(v.replace('(symbol "'+k+'"','(symbol "RB1:'+k+'"',1) for k,v in symbols.items())+')']
parts={}
def place(ref,name,val,foot,mpn,x,y,xx,yy,bom=True):
    ident=uid(ref)
    hide='yes' if bom else 'no'
    a=f'(symbol(lib_id "RB1:{name}")(at {x} {y} 0)(unit 1)(in_bom {hide})(on_board yes)(dnp no)(uuid "{ident}")'
    dx,dy={'SenseOR':(0,-10.16),'Bulk':(8.89,-1.27),'Bypass':(6.35,-1.27),'Port':(0,-6.35),'Probe':(0,-5.08)}.get(name,(0,-5.08))
    a+=prop('Reference',ref,x+dx,y+dy,True)+prop('Value',val,x+dx,y+dy+2.54 if name!='SenseOR' else y+10.16,name!='Probe')
    a+=prop('Footprint','RB1:'+foot,x,y)+prop('Datasheet','',x,y)+prop('MPN',mpn,x,y)
    for i in range(1,len(pinout[name])+1):a+=f'(pin "{i}"(uuid "{uid(ref+":"+str(i))}"))'
    a+=f'(instances(project "RB1"(path "/{root}"(reference "{ref}")(unit 1)))))'
    sch.append(a)
    parts[ref]=dict(id=ident,value=val,footprint=foot,mpn=mpn,x=xx,y=yy,bom=bom)
def wire(x,y,a,b):
    sch.append(f'(wire(pts(xy {x} {y})(xy {a} {b}))(stroke(width 0.22)(type default))(uuid "{uid(str((x,y,a,b)))}"))')
def label(x,y,t):
    sch.append(f'(label "{t}" (at {x} {y} 0) {fx(1.18,"(justify left bottom)")}(uuid "{uid(str((x,y,t)))}"))')
def junction(x,y):
    sch.append(f'(junction(at {x} {y})(diameter 0)(color 0 0 0 0)(uuid "{uid("j"+str((x,y)))}"))')
def note(x,y,t,size=1.3,bold=False):
    sch.append(f'(text {q(t)} (exclude_from_sim no)(at {x} {y} 0)(effects(font(size {size} {size})(bold {"yes" if bold else "no"})(color 18 63 78 1))(justify left))(uuid "{uid("note"+str((x,y)))}"))')
note(17,16,'RB1    /    GNSS retention     •     current-limited dual reservoir',3,True)
note(17,23,'E9 lab fixture     /     monitor both charge paths independently, then measure handover and load current',1.5)
for i,(y,inp,out,title,rv,ux,uy) in enumerate([
    (48.26,'V3_IN','FAST','01    FAST CHARGE',150,17,9),
    (91.44,'V3_IN','STORE','02    SLOW CHARGE',220,17,31),
    (134.62,'STORE','FAST','03    HANDOVER',100,32,20)],1):
    t=y-5.08
    note(17,y-13,title,1.58,True)
    place('U'+str(i),'SenseOR','LM66100DCKR','DCK6','LM66100DCKR',96.52,y,ux,uy)
    for ny in [y,y+5.08]:
        sch.append(f'(no_connect(at 111.76 {ny})(uuid "{uid(str(ny))}"))')
    wire(53.34,t,62.23,t);wire(62.23,t,81.28,t);label(53.34,t,inp);junction(62.23,t)
    place('C'+str(i+2),'Bypass','1u 16V','C0603','GRM188R71C105KA12D',62.23,t+7.62,ux-5,uy-.65)
    wire(62.23,t,62.23,t+2.54);wire(62.23,t+12.7,62.23,t+15.24);label(62.23,t+15.24,'GND')
    wire(73.66,y,81.28,y);label(73.66,y,'GND')
    wire(73.66,y+5.08,81.28,y+5.08);label(73.66,y+5.08,out)
    wire(111.76,t,124.46,t);wire(124.46,t,137.16,t);junction(124.46,t)
    place('TP'+str(i),'Probe','OUT'+str(i),'TP','',124.46,t-2.54,ux+4.2,uy-3.25,False)
    label(113.03,t,'DRV'+str(i))
    place('R'+str(i),'R',str(rv)+'R 1%','R1206','CRCW1206'+str(rv)+'RFKEA',143.51,t,ux+7,uy-.65)
    wire(149.86,t,165.1,t);label(153.67 if i<3 else 165.1,t,out)
    if i<3:
        wire(165.1,t,165.1,t+2.54)
        place('C'+str(i),'Bulk','2200u 6V3' if i==1 else '330m 3V6','KL' if i==1 else 'FMR','UKL0J222MHD' if i==1 else 'FMR0V334ZF',165.1,t+7.62,46,9 if i==1 else 31)
        wire(165.1,t+12.7,165.1,t+15.24);label(165.1,t+15.24,'GND')
    if i!=2:
        j=1 if i==1 else 2
        place('J'+str(j),'Port','3V3 IN' if j==1 else 'BACKUP','Header','M20-9990245',26.67,y+1.27,4 if j==1 else 58,19.27)
        for k,n in enumerate([inp if j==1 else out,'GND']):
            wire(33.02,y+k*2.54,45.72,y+k*2.54);label(45.72,y+k*2.54,n)
    else:
        place('TP4','Probe','STORE','TP','',27.94,y-2.54,53.7,31,False)
        wire(27.94,y,43.18,y);label(43.18,y,'STORE')
for x,y,txt in [(192,40,'J1.1   /   switched GPS 3.3 V'),(192,46,'J1.2   /   common ground'),(192,55,'J2.1   /   FAST, load or isolated U401.4'),(192,61,'J2.2   /   common ground'),(192,73,'TP1 to FAST     •     R1 current'),(192,79,'TP2 to TP4        •     R2 current'),(192,85,'TP3 to FAST     •     R3 current'),(192,94,'Positive terminals face the charge paths.'),(192,101,'Do not connect the two reservoirs directly.'),(192,108,'Leave NC and status pins open.'),(192,115,'Sense CE on the load side of each resistor.'),(192,126,'Cold screen      2 s on, 10 s off'),(192,132,'Retention         600 s on, 1800 s off'),(192,138,'Minimum valid VBACKUP       2.0 V')]:
    note(x,y,txt)
note(17,159,'LAB ONLY    /    C2 absolute operating limit 3.6 V.   No 5 V input.   Isolate from E9 before reconfiguration.',1.6,True)
note(17,166,'Bring up into an independent current sink first. Verify leakage, reverse flow, polarity and handover on the bench.',1.34)
sch.append(f'(sheet_instances(path "/"(page "1"))))')
Path('RB1.kicad_sch').write_text('\n'.join(sch))
Path('parts.json').write_text(json.dumps(parts,indent=2)+'\n')
with open('BOM.csv','w',newline='') as f:
    wr=csv.writer(f)
    wr.writerow(['reference','value','footprint','MPN','process'])
    for ref,a in parts.items():
        if a['bom']:wr.writerow([ref,a['value'],a['footprint'],a['mpn'],'manual' if a['footprint'] in ('FMR','KL','Header') else 'SMT'])
