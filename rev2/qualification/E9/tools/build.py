"""Generate provisional E9 from pinned E8. Run with KiCad 9.0.9 pcbnew."""
import pcbnew as p
if p.GetBuildVersion() != "9.0.9":
    raise RuntimeError("Use KiCad 9.0.9 for the E9 zone fill")
from pathlib import Path
import re,hashlib,uuid,shutil,sys,json,math
root=Path(__file__).resolve().parents[1]
old=root.parent/'E8/cad'
name='GR86_Rev1.kicad_pcb'
assert hashlib.sha256((old/name).read_bytes()).hexdigest()=='b6b004772b686401986277c2e2d0d58be6d44b711e5db8b023d2286508630f4e'
out=Path(sys.argv[1])
shutil.copytree(old,out)
uid=lambda s:str(uuid.uuid5(uuid.NAMESPACE_URL,'gr86:E9:'+s))
words="""B3-E8|B3-E9
2026-12-13|2026-12-14
Profile 6|Profile 7
profile 6|profile 7
Vehicle CAN 1  /  receive-only tap|Vehicle CAN 1  /  passive by default
Classical CAN from F1 to U201. The controller listens while a physical open in the transmit path prevents bus drive.|Classical CAN from F1 to U201. R301 permits TX. Firmware must select listen-only before taking U301 out of standby.
Leave R301 and R306 unpopulated and SJ301 open.|Fit R301. Leave R306 DNP and SJ301 open.
R301 is open on B3-E9.|R301 fitted. Passive firmware.
Receive only|Listen by default
U301 receives from F1. R301 leaves the|U301 receives from F1. R301 connects
GPIO5 transmit path open on B3-E9.|GPIO5 to TXD. Keep listen-only mode.
Leave the serial driver disabled. U1102|Leave DE low between packets. U1102
and the J705 interface are unpopulated|and J705 are factory fitted. Use the
on B3-E9.|powered RS485 cable only.
J705    /   DNP|J705    /   FIT
Optional branch|Display branch
No display load on B3-E9.|Screen sold separately.
Optional supply and serial link.|Fitted supply and serial link.
with F1101 absent.|ahead of fuse F1101.
Fit R1127 and R1129 only.|Fit cutoff and fault paths.
RAW_12V also reaches the unpopulated F1101 input.|RAW_12V also feeds display fuse F1101 ahead of F101.
GPIO1 feeds the optional|GPIO1 controls the fitted
display enable circuit. The display power stage is unpopulated on B3-E9.|display enable circuit. Verify the output and both fault channels.
B3-E9 omits the header and display supply.|J705 and display supply fitted. Screen optional.
sheets 16 and 21 for the optional branch.|sheets 16 and 21 for the powered branch.
B3-E9 fits only R1108 on this sheet. The optional supply crosses the cutoff sheet before returning to U1101.|All parts fitted. The display supply crosses the cutoff sheet before returning to U1101. Fit the 120 Ω link at each cable end.
Pin 1 carries switched vehicle voltage when the option is populated.|Pin 1 carries switched vehicle voltage. Use the display DC input only.
Fit R1108 only on this sheet. Leave F1101, U1101, U1102 and J705 empty.|Fit F1101, U1101, U1102, R1111 and J705. Boxed SKU 28141 is external.
Other exposed pads|Interface checks
Q1101 pad 3 sees the pull-up at R1129 even when the transistor is absent.|Check Q1101 pad 3 at R1129 during enable and fault injection.
Behavior with the option fitted|Power sequence
With the option fitted, R1109|R1109
B3-E9 fits R1127 and R1129 only. The optional high-side switch sits between the F1101 fuse and the U1101 eFuse.|The fitted high-side switch sits between fuse F1101 and the U1101 eFuse. Verify the independent cutoff before attaching a screen.
The open fuse position isolates the display feed on B3-E9.|F1101 supplies D1111 independently of F101.
With the option fitted and pin currents neglected,|Neglecting sense currents,
even with the display fuse and all three divider resistors absent.|even with the display fuse removed.
With the option fitted, the three|The three
Both faults assert low. On B3-E9 both fault sources are absent and R1127 and R1129|Both faults assert low. Check both signals through startup and shutdown. R1127 and R1129
U1103 and Q1101 are omitted. R1127 and R1129 remain|U1103 and Q1101 drive P5 and P6. Pull-ups alone
fitted, so high levels on P5 and P6 cannot establish that|cannot prove that J705 is energized. Confirm that
TX input beyond open R301|TX input after fitted R301
R109 and verify that F1101 is absent. The F1101 input|R109. Isolate the display branch too. The F1101 input
For the vehicle tap, R301 and R306 remain unpopulated|For the vehicle tap, fit R301. R306 remains unpopulated
of the omitted TX link. Monitor reception at TP304.|of the TX link. Monitor reception at TP304.
NRESET and VBACKUP are left open. An interruption during cranking|NRESET stays open. U401 internally charges C407 via R412.
can require a cold start. The secondary serial port is unused.|Probe R412 for current. A discharged start can still lose time.
Check the regulator output at C1407 before following|Fixture only • switch passive shunts at R1401 or R1403.
the load path through U501 to TP505.|No parallel source. Monitor TP505 relative to TP504."""
words=words.replace('on B3-E9.|powered RS485 cable only.', '"on B3-E9."|"powered RS485 cable only."')
bulk='304.64uF minimum,1432.08uF maximum stacked envelope; <=3.78V steady at125C'
rating='680uF +/-20%, -55 to 105C. 304.64uF minimum,1432.08uF maximum sensitivity only'
words+='\n'+bulk+'|'+rating
parts={}
def symbols(s,pg=False):
 def clone(ref,new,x,y,props):
  z=next(v for v in s.splitlines() if v.startswith('(symbol (lib_id') and '"Reference" "'+ref+'"' in v)
  X,Y=map(float,re.search(r'\(at ([\d.]+) ([\d.]+)',z).groups())
  z=re.sub(r'\(at ([-\d.]+) ([-\d.]+)',lambda m:'(at %.5f %.5f'%(float(m[1])+x-X,float(m[2])+y-Y),z.replace('"'+ref+'"','"'+new+'"'))
  z=re.sub(r'\(uuid "([^"]+)"',lambda m:'(uuid "'+uid(new+m[1])+'"',z)
  for key,val in props.items():
   z=re.sub(r'(\(property (?:private )?"'+key+r'" ")[^"]*"',lambda m:m[1]+val+'"',z)
  return z
 if pg:
  u,=[v for v in s.splitlines() if '"Reference" "U153"' in v]
  assert '(uuid "8e1573d2-4b0a-57a0-befe-8f53aea3ca29")' in u and '(pin "7" (uuid "ea7d0c87-3049-5e53-b44b-93ad2bfb03f0"))' in u
  nc='(no_connect (at 485.14 294.64) (uuid "20d6b5e3-8f7e-5412-80d6-67c760b7e578"))'
  assert s.count('(no_connect (at 485.14 294.64)')==s.count(nc)==1 and '#PWR05999' not in s
  return s.replace(nc, f'(wire (pts (xy 485.14 294.64) (xy 492.76 294.64)) (stroke (width 0.23) (type default)) (uuid "{uid("PG153")}"))'+chr(10)+clone('#PWR05001','#PWR05999',492.76,294.64,{}))
 lines=[]
 def wire(x,y,a,b):
  lines.append(f'(wire (pts (xy {x} {y}) (xy {a} {b})) (stroke (width 0.23) (type default)) (uuid "{uid(str((x,y,a,b)))}"))')
 def node(x,y):
  lines.append(f'(junction (at {x} {y}) (diameter 0) (color 0 0 0 0) (uuid "{uid(str(x))}"))')
 def label(x,y,t):
  lines.append(f'(label "{t}" (at {x} {y} 0) (effects (font (size 1.3 1.3)) (justify left bottom)) (uuid "{uid(t)}"))')
 lines.append(clone('R401','R412',165.1,200.66,dict(Value='100R /1%',MPN='CRCW0603100RFKEA',SupplierMPN='CRCW0603100RFKEA',Manufacturer='Vishay Intertech',Drawing='100R 1%',LCSC='C844917',ProcurementURL='https://jlcpcb.com/partdetail/C844917',Qualification='E9 charge sense')))
 lines.append(clone('C405','C406',180.34,210.82,{}))
 lines.append(clone('C405','C407',143.51,210.82,dict(Value='100mF /5.5V EDLC',Drawing='100mF 5.5V + top',MPN='FMR0H104ZF',Manufacturer='KEMET',LCSC='',SupplierMPN='FMR0H104ZF',ProcurementURL='',Assembly='FACTORY_THT',ProcurementRoute='RFQ',Qualification='E9 engineering hold',Footprint='RevB:EDLC_FMR_5mm',Datasheet='https://search.kemet.com/download/specsheet/FMR0H104ZF')))
 for i,x in enumerate([143.51,180.34]):
  lines.append(clone('#PWR09002','#PWR0990'+str(i),x,219.71,{}))
  wire(x,215.9,x,219.71);wire(x,200.66,x,205.74)
 wire(143.51,200.66,160.02,200.66);wire(170.18,200.66,180.34,200.66);wire(180.34,200.66,215.9,200.66);node(180.34,200.66)
 label(143.51,200.66,'GPS_STORE');label(182.88,200.66,'VBACKUP')
 lines.append(clone("#FLG5","#FLG99",180.34,200.66,{}))
 return re.sub(r'^\(no_connect \(at 215\.9 200\.66\).*$',lambda m:'\n'.join(lines),s,flags=re.M)
for f in sorted(out.glob('*.kicad_sch')):
 s=f.read_text()
 for pair in words.splitlines():s=s.replace(*pair.split('|'))
 if f.stem=='GPS':s=symbols(s)
 if f.stem=='Power_3V3':s=symbols(s,True)
 def population(m):
  z=m[0];d=dict(re.findall(r'\(property (?:private )?"([^"]+)" "([^"]*)"',z));ref=d['Reference']
  if ref in ('R1401','R1403'):z=z.replace(d['Footprint'],'RevB:E95_'+ref)
  if ref=='R301':
   z=z.replace('0R DNP','0R TX LINK').replace('0R   DNP','0R   FIT').replace('"Assembly" "DNP"','"Assembly" "FACTORY_SMT"').replace('"Manufacturer" ""','"Manufacturer" "Vishay"').replace('"LCSC" ""','"LCSC" "C844915"')
  if ref in ('J705','R301') or f.stem in ('Display_Cutoff','Display_Interface'):
   z=z.replace('(dnp yes)','(dnp no)').replace('   DNP"','"').replace('  DNP"','"')
  if not ref.startswith('#'):
   d=dict(re.findall(r'\(property (?:private )?"([^"]+)" "([^"]*)"',z))
   d.update(dnp='(dnp yes)' in z,id=re.search(r'\(uuid "([^"]+)"',z)[1]);parts[ref]=d
  return z
 s=re.sub(r'^\(symbol \(lib_id .*$',population,s,flags=re.M)
 f.write_text(s)
(out.parent/'parts.json').write_text(json.dumps(parts,indent=1))
# Straight leads, 5 mm pitch. Factory manual on the back.
lib=out/'libraries/RevB.pretty'
mod=lib/'EDLC_FMR_5mm.kicad_mod'
mod.write_text('''(footprint "EDLC_FMR_5mm" (version 20241229) (generator "pcbnew")
(layer "F.Cu") (descr "Polarized FMR0H104ZF • 12 mm max") (attr through_hole)
(property "Reference" "C" (at 0 -6.8) (layer "F.Fab") (effects (font (size 1 1) (thickness 0.15))))
(property "Value" "EDLC" (at 0 6.8) (layer "F.Fab") (hide yes) (effects (font (size 1 1) (thickness 0.15))))
(fp_rect (start -5.5 -3.5) (end 5.5 3.5) (stroke (width 0.1) (type default)) (fill none) (layer "F.Fab"))
(fp_rect (start -5.8 -3.8) (end 5.8 3.8) (stroke (width 0.05) (type default)) (fill none) (layer "F.CrtYd"))
(fp_line (start 4.4 -1.5) (end 4.4 -2.7) (stroke (width 0.2) (type default)) (layer "F.SilkS"))
(fp_line (start 3.8 -2.1) (end 5 -2.1) (stroke (width 0.2) (type default)) (layer "F.SilkS"))
(pad "1" thru_hole rect (at 2.5 0) (size 1.8 1.8) (drill 1) (layers "*.Cu" "*.Mask"))
(pad "2" thru_hole circle (at -2.5 0) (size 1.8 1.8) (drill 1) (layers "*.Cu" "*.Mask")))''')
project=out/'GR86_Rev1.kicad_pro'
config=json.loads(project.read_text())
assert 'erc' not in config
config['erc']={'erc_exclusions':[['pin_to_pin|4851400|2946400|ea7d0c87-3049-5e53-b44b-93ad2bfb03f0|b3db4342-5bbe-5368-8699-9d5eae024576|/4108b523-946e-532e-b734-a3b8d9b0fa0b/4593baa2-c851-5487-8bf2-51d129d528a1|/4108b523-946e-532e-b734-a3b8d9b0fa0b/4593baa2-c851-5487-8bf2-51d129d528a1|/4108b523-946e-532e-b734-a3b8d9b0fa0b/a5504a57-4dd6-581d-ab8e-27ba62b099c2', 'TI TPS22953-Q1 SLVSGK4A p24 §9.3.3 unused open-drain PG on GND. F1.1 is the ground return.']]}
project.write_text(json.dumps(config,indent=2)+'\n')
raw=(out/name).read_text().replace('B3-E8','B3-E9').replace('unconnected-(U401-VBACKUP-Pad4)','/GPS/VBACKUP')
(out/name).write_text(raw.replace(bulk,rating))
p.KIID.SeedGenerator(97891)
b=p.LoadBoard(str(out/name))
pt=lambda x,y:p.VECTOR2I(round(x*1e6),round(y*1e6))
xy=lambda a:(a.x/1e6,a.y/1e6)
index={str(t.m_Uuid.AsString()):t for t in b.GetTracks()}
v=index['d4e4376d-5a34-5ffe-b43a-b001e056a8b0']
assert (v.GetNetname(),xy(v.GetPosition()),v.GetWidth(0),v.GetDrillValue())==('GND',(43.5671,23.8107),600000,300000)
edits=[]
for key,start,end in [('4b8449df-a297-4130-aca9-d012cc6e0821',(43.55,23.85),(44.3,24.595)),('bf754b46-1982-4834-acb1-9c1fcf5d778d',(42.15,23.85),(43.55,23.85))]:
 t=index[key]
 assert (t.GetLayer(),t.GetWidth(),t.GetNetname(),xy(t.GetStart()),xy(t.GetEnd()))==(p.F_Cu,600000,'GND',start,end)
 if start==(43.55,23.85):t.SetStart(v.GetPosition())
 else:t.SetEnd(v.GetPosition())
 edits.append([key,start,end,xy(t.GetStart()),xy(t.GetEnd())])
assert len(edits)==2
factory=[]
for f in b.GetFootprints():
 r=f.GetReference()
 if f.IsDNP() and not parts[r]['dnp']:
  factory.append(r);f.SetDNP(False)
  if r=='R301':
   f.SetValue(parts[r]['Value'])
   for k in ['Assembly','LCSC','Manufacturer']:f.SetField(k,parts[r][k])
assert len(factory)==42 and set(['R301','J705','F1101','R1111','U1103'])<=set(factory)
N='/GPS/VBACKUP';S='/GPS/GPS_STORE'
b.Add(p.NETINFO_ITEM(b,S))
def addref(r,x,y,ang,nets):
 data=parts[r];lib,mod=data['Footprint'].split(':')
 f=p.FootprintLoad(str(out/('libraries/'+lib+'.pretty')),mod)
 assert f
 f.SetFPIDAsString(data["Footprint"]);f.SetReference(r);f.SetValue(data['Value']);f.SetPosition(pt(x,y))
 b.Add(f)
 f.Flip(f.GetPosition(),p.FLIP_DIRECTION_TOP_BOTTOM);f.SetOrientationDegrees(ang)
 f.SetPath(p.KIID_PATH('/65a243f8-6b82-5f2c-95b1-6b55ba1d434c/'+data['id']))
 for k in ['Assembly','MPN','Manufacturer','LCSC','Qualification','ProcurementRoute','ProcurementURL','SupplierMPN','Datasheet']:f.SetField(k,"" if data[k]=="~" else data[k])
 for a in f.Pads():
  a.SetNet(b.FindNet(nets[int(a.GetNumber())-1]))
  print(r,a.GetNumber(),xy(a.GetPosition()),a.GetNetname())
 for field in f.GetFields():
  field.SetVisible(False);field.SetLayer(p.B_Fab);field.SetMirrored(True)
 return f
g=addref('C407',39.05,-5.36,0,[S,'GND'])
c=addref('C406',46.7,6.0,90,[N,'GND'])
r=addref('R412',46.675,-3.4,0,[S,N])
def route(n,l,*coords,width=200000):
 for a,z in zip(coords,coords[1:]):
  t=p.PCB_TRACK(b);t.SetNet(b.FindNet(n));t.SetLayer(l);t.SetWidth(width)
  t.SetStart(pt(*a));t.SetEnd(pt(*z));b.Add(t)
def via(n,x,y):
 t=p.PCB_VIA(b);t.SetPosition(pt(x,y));t.SetWidth(600000);t.SetDrill(300000);t.SetNet(b.FindNet(n));b.Add(t)
def change(n,l,a,c,path):
 matches=[t for t in b.GetTracks() if t.GetLayer()==l and t.GetNetname()==n and xy(t.GetStart())==a and xy(t.GetEnd())==c]
 assert len(matches)==1,(n,a,c)
 t=matches[0]
 if isinstance(t,p.PCB_VIA):
  t.SetPosition(pt(*path[0]));return
 w=t.GetWidth();b.Delete(t)
 for start,end in zip(path,path[1:]):
  t=p.PCB_TRACK(b);t.SetNet(b.FindNet(n));t.SetLayer(l);t.SetWidth(w);t.SetStart(pt(*start));t.SetEnd(pt(*end));b.Add(t)
change('3V3_VIN',p.F_Cu,(45.88,-5),(38.88,-5),[(45.88,-5),(44.1,-5),(42.6,-3.5),(40.38,-3.5),(38.88,-5)])
f=b.FindFootprintByReference("R409");f.SetPosition(pt(43.535,8))
change("GND",p.B_Cu,(44.825,8),(43,6.525),[(44.36,8),(43,6.64),(43,6.525)])
change("GPS_FIX_RAW",p.B_Cu,(44.1311,8.9561),(43.175,8),[(44.1311,8.9561),(43.6661,8.9561),(42.71,8)])
change('GND',p.F_Cu,(45.2,7.3),(45.2,7.3),[(45.22,7.68)])
change('GND',p.B_Cu,(45.2,7.6518),(45.2,7.3),[(44.36,8),(44.90,8),(45.22,7.68)])
change('GND',p.In2_Cu,(45.7878,6.7122),(45.2,7.3),[(45.7878,6.7122),(45.7878,7.1122),(45.22,7.68)])
change('3V3_ENABLE',p.In3_Cu,(39.3,1),(45,6.7),[(39.3,1),(43.6,5.3),(43.6,7.1),(44.8,8.3),(45.6,8.3),(46,7.9),(46,6.1),(46.825,5.275)])
for a,c in [((45,6.7),(45.4,6.7)),((45.4,6.7),(45.8,6.3)),((45.8,6.3),(46.825,5.275))]:change('3V3_ENABLE',p.In3_Cu,a,c,[])
change("3V3_ENABLE",p.B_Cu,(44.55,4.3),(45.8,4.3),[(44.55,4.3),(45.09,4.3),(45.25,4.14)])
for a,c in [((45.8,4.3),(46.5,3.6)),((46.5,3.6),(46.6,3.5)),((46.6,3.5),(46.6,0.3)),((46.6,0.3),(46.6,0.125)),((46.6,0.125),(46.825,-0.1))]:change("3V3_ENABLE",p.B_Cu,a,c,[])
change("GND",p.In2_Cu,(45.3,2.325),(45.3,5.25),[(45.3,2.325),(45.3,3.0),(45.95,3.65),(45.95,4.6),(45.3,5.25)])
via("3V3_ENABLE",45.25,4.14)
route("3V3_ENABLE",p.In3_Cu,(45.25,4.14),(45.69,4.14),(46.825,5.275))
route("GND",p.B_Cu,(46.7,5.225),(46.7,1.5),(46,0.8))
via(N,45.2,6.9)
route(N,p.F_Cu,(46.7,6.75),(45.35,6.75),(45.2,6.9))
route(N,p.B_Cu,(45.2,6.9),(45.325,6.775),(46.7,6.775),(47.5,5.975),(47.5,-3.4))
route(S,p.B_Cu,(45.85,-3.4),(43.51,-3.4),(41.55,-5.36))
for ref,x,y in [('R166',35,-9.05),('R167',39,-9.05),('U152',43.6,2.65)]:
 f=b.FindFootprintByReference(ref);f.Reference().SetPosition(pt(x,y));f.Reference().SetTextAngle(p.EDA_ANGLE(0,p.DEGREES_T))
f=b.FindFootprintByReference('U153')
pads={a.GetNumber():a for a in f.Pads()}
pg=pads['7'];ep=pads['11'];orphan=pg.GetNet()
assert f.GetLayer()==p.B_Cu and pg.GetNetname()=='unconnected-(U153-PG-Pad7)'
assert ep.GetNetname()==pads['5'].GetNetname()=='GND' and pads['8'].GetNetname()=='+3V3'
assert b.FindFootprintByReference('U152').FindPadByNumber('7').GetNetname()=='3V3_ENABLE'
assert sum(a.GetNetCode()==pg.GetNetCode() for a in [*b.GetPads(),*b.GetTracks(),*b.Zones()])==1
start=xy(pg.GetPosition());end=(xy(ep.GetPosition())[0],start[1])
assert ep.HitTest(pt(*end)) and (start,end)==((80.05,-4),(79.1,-4)),(start,end)
pg.SetNet(ep.GetNet());b.Remove(orphan)
route('GND',p.B_Cu,start,end,width=160000)
# Extend only the outside toe. Each unnumbered paste aperture retains the
# original stencil position, size and corner radius in footprint coordinates.
def extend(fp,ref,extra):
 center=fp.GetPosition().x
 fp.SetFPIDAsString('RevB:E95_'+ref)
 fp.SetLibDescription(f"{parts[ref]['MPN']} / {parts[ref]['LCSC']} E9.5. Extend each toe {extra/1e6:.2f} mm. Original 0603 apertures. Verify reflow.")
 fp.SetKeywords('0603 calibration '+parts[ref]['MPN'])
 def shift(v,step):
  return p.VECTOR2I(v.x+(step if v.x>center else -step),v.y)
 for g in fp.GraphicalItems():
  if g.GetLayer()==p.F_CrtYd:
   a,b=g.GetStart(),g.GetEnd()
   g.SetStart(shift(a,extra));g.SetEnd(shift(b,extra))
 for pad in list(fp.Pads()):
  assert pad.GetSizeX()+extra==1200000
  paste=pad.Duplicate()
  paste.SetNumber('');paste.SetNetCode(0);st=p.LSET();st.AddLayer(p.F_Paste);paste.SetLayerSet(st)
  fp.Add(paste)
  cu=p.LSET();cu.AddLayer(p.F_Cu);cu.AddLayer(p.F_Mask);pad.SetLayerSet(cu)
  pad.SetPosition(shift(pad.GetPosition(),extra//2))
  pad.SetSize(p.VECTOR2I(1200000,pad.GetSizeY()))
  if ref=='R1401':pad.SetRoundRectCornerRadius(200000)
toes={'R1401':400000,'R1403':300000}
for ref,extra in toes.items():
 fp=b.FindFootprintByReference(ref)
 mod=p.FootprintLoad(str(lib),fp.GetFPIDAsString().split(':')[1])
 mod.SetReference('R**');mod.SetValue('E95_'+ref)
 for field in mod.GetFields():
  if field.GetName() in parts[ref] and field.GetName() not in ('Reference','Value'):
   field.SetText(parts[ref][field.GetName()])
 extend(fp,ref,extra);extend(mod,ref,extra)
 p.FootprintSave(str(lib),mod)
for z in b.Zones():z.UnFill()
b.BuildConnectivity();p.ZONE_FILLER(b).Fill(b.Zones())
p.SaveBoard(str(out/name),b)
(out.parent/'delta.json').write_text(json.dumps(dict(outward_um={k:v//1000 for k,v in toes.items()},pg153=[start,end,'B.Cu',0.160,'GND'],fitted=sorted(factory),centered=edits,relocated={"R409":[[44,8],[43.535,8]]},new=['R412','C406','C407']),indent=2))
