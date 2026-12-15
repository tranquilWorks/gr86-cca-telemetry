"""Build RB1 from the native netlist, with a continuous rear reference plane."""
from pathlib import Path
import pcbnew as p
import csv,json,os,math
from xml.etree import ElementTree
os.chdir(Path(__file__).resolve().parent)
p.KIID.SeedGenerator(541213)
root=Path('RB1.pretty')
root.mkdir(exist_ok=True)
parts=json.loads(Path('parts.json').read_text())
netlist=ElementTree.parse('nets.xml')
pins={(a.get('ref'),a.get('pin')):n.get('name') for n in netlist.findall('./nets/net') for a in n}
for i,vin,vout in [(1,'V3_IN','FAST'),(2,'V3_IN','STORE'),(3,'STORE','FAST')]:
    u='U'+str(i);r='R'+str(i)
    assert [pins[u,k] for k in '1236']==['/'+vin,'/GND','/'+vout,'/DRV'+str(i)]
    assert pins[r,'1']==pins[u,'6'] and pins[r,'2']==pins[u,'3']
    assert pins['TP'+str(i),'1']==pins[u,'6']
    assert pins['C'+str(i+2),'1']==pins[u,'1']
assert pins['C1','1']==pins['J2','1']=='/FAST'
assert pins['C2','1']==pins['TP4','1']=='/STORE'
assert pins['J1','1']=='/V3_IN'
assert all(pins[k,'2']=='/GND' for k in ('J1','J2','C1','C2','C3','C4','C5'))
def mod(key,w,h,pads,art=''):
    style='through_hole' if key in ('KL','FMR','Header') else 'smd'
    s=f'''(footprint "{key}"(version 20241229)(generator pcbnew)(layer "F.Cu")(attr {style})
    (property "Reference" "REF**"(at 0 {-h-1})(layer "F.SilkS")(effects(font(size 1 1)(thickness 0.15))))
    (property "Value" "{key}"(at 0 {h+1})(layer "F.Fab")(hide yes)(effects(font(size 1 1)(thickness 0.15))))
    (fp_rect(start {-w} {-h})(end {w} {h})(stroke(width 0.05)(type default))(fill none)(layer "F.CrtYd"))
    {art}'''
    for i,(x,y,a,b,d) in enumerate(pads,1):
        kind,lay,drill='smd roundrect','"F.Cu" "F.Paste" "F.Mask"','(roundrect_rratio 0.125)'
        if d:kind,lay,drill='thru_hole '+('rect' if i==1 else 'circle'),'"*.Cu" "*.Mask"',f'(drill {d})'
        if key=='TP':kind,lay,drill='smd circle','"F.Cu" "F.Mask"',''
        s+=f'(pad "{i}" {kind} (at {x} {y})(size {a} {b}){drill}(layers {lay}))\n'
    (root/(key+'.kicad_mod')).write_text(s+')')
def ring(x,y,r,layer='F.SilkS'):
    return f'(fp_circle(center {x} {y})(end {x+r} {y})(stroke(width 0.15)(type default))(fill none)(layer "{layer}"))'
def box(w,h,layer='F.Fab'):
    return f'(fp_rect(start {-w} {-h})(end {w} {h})(stroke(width 0.14)(type default))(fill none)(layer "{layer}"))'
mod('DCK6',1.85,1.45,[(x,y,.9,.4,0) for x in (-1.1,1.1) for y in ([-.65,0,.65] if x<0 else [.65,0,-.65])],ring(-1.1,-1.32,.16)+box(.625,1.05))
mod('R1206',2.35,1.2,[(-1.5,0,1.4,1.8,0),(1.5,0,1.4,1.8,0)],box(1.6,.8))
mod('C0603',1,1.7,[(0,0,1,.95,0),(0,1.55,1,.95,0)],box(.4,.8).replace('-0.8','-0.025').replace('0.8)','1.575)'))
mod('KL',7.1,7.1,[(-2.5,0,2,2,1),(2.5,0,2,2,1)],ring(0,0,6.65)+ring(0,0,6.25,'F.Fab'))
mod('FMR',6,4,[(-2.5,0,2,2,1),(2.5,0,2,2,1)],box(5.55,3.55,'F.SilkS')+box(5.5,3.5))
mod('Header',1.8,3.1,[(0,-1.27,1.8,1.8,1.05),(0,1.27,1.8,1.8,1.05)],box(1.41,2.65,'F.SilkS')+box(1.27,2.54))
mod('TP',1.1,1.1,[(0,0,1.5,1.5,0)],ring(0,0,1))
mfile=root/'C0603.kicad_mod'
mfile.write_text(mfile.read_text().replace('(start -1 -1.7)(end 1 1.7)','(start -1 -0.85)(end 1 2.4)'))
b=p.BOARD()
b.SetCopperLayerCount(2)
def pt(x,y):return p.VECTOR2I(round(x*1e6),round(y*1e6))
for net in sorted(set(pins.values())):b.Add(p.NETINFO_ITEM(b,net))
def text(s,x,y,size=1):
    t=p.PCB_TEXT(b);t.SetText(s);t.SetPosition(pt(x,y));t.SetLayer(p.F_SilkS)
    t.SetTextSize(pt(size,size));t.SetTextThickness(round(size*155000));b.Add(t)
def trace(n,*points,w=.32):
    for a,c in zip(points,points[1:]):
        dx,dy=[round(abs(x-y),6) for x,y in zip(a,c)]
        assert not dx*dy or dx==dy,(a,c)
        t=p.PCB_TRACK(b);t.SetNet(b.FindNet('/'+n));t.SetLayer(p.F_Cu);t.SetWidth(round(1e6*w))
        t.SetStart(pt(*a));t.SetEnd(pt(*c));b.Add(t)
def via(x,y):
    v=p.PCB_VIA(b);v.SetNet(b.FindNet('/GND'));v.SetPosition(pt(x,y));v.SetWidth(700000);v.SetDrill(300000);b.Add(v)
corners=[(0,0),(62,0),(62,40),(0,40),(0,0)]
for a,c in zip(corners,corners[1:]):
    t=p.PCB_SHAPE(b);t.SetShape(p.SHAPE_T_SEGMENT);t.SetStart(pt(*a));t.SetEnd(pt(*c))
    t.SetLayer(p.Edge_Cuts);t.SetWidth(50000);b.Add(t)
with open('placements.csv','w',newline='') as f:
    wr=csv.writer(f);wr.writerow(['ref','x_mm','y_mm_down','degrees','side','pad1_x','pad1_y_down'])
    for name,d in parts.items():
        x,y=d['x'],d['y']
        fp=p.FootprintLoad(str(root.resolve()),d['footprint'])
        fp.SetFPIDAsString('RB1:'+d['footprint']);fp.SetReference(name);fp.SetValue(d['value'])
        fp.SetPosition(pt(x,y));fp.SetPath(p.KIID_PATH('/'+d['id']));b.Add(fp)
        fp.SetField('MPN',d['mpn'])
        if not d['bom']:fp.SetExcludedFromBOM(True);fp.SetExcludedFromPosFiles(True)
        for pad in fp.Pads():
            pad.SetNet(b.FindNet(pins[name,pad.GetNumber()]))
            if pad.GetNumber()=='1':
                pad1=pad.GetPosition()
                if d['bom']:wr.writerow([name,x,y,0,'Top',pad1.x/1e6,pad1.y/1e6])
        if name.startswith('TP'):fp.Reference().SetPosition(pt(x,y+2.1 if name=='TP4' else y-2.1))
        if name=='C1':fp.Reference().SetPosition(pt(x,y-4.1))
        if name=='C2':fp.Reference().SetPosition(pt(x,y-2))
        if name in ('C1','C2'):text('+',x-4.6,y)
        for field in fp.GetFields():
            if field.GetName()!='Reference':field.SetVisible(False)
for i,x,y,net,dest in [(1,17,9,'V3_IN','FAST'),(2,17,31,'V3_IN','STORE'),(3,32,20,'STORE','FAST')]:
    a=y-.65
    trace(net,(x-5,a),(x-1.1,a))
    trace('GND',(x-1.1,y),(x-2.15,y),(x-2.35,y+.2));via(x-2.35,y+.2)
    trace('GND',(x-5,y+.9),(x-5,y+2.1));via(x-5,y+2.1)
    trace('DRV'+str(i),(x+1.1,a),(x+4.2,a),(x+5.5,a))
    trace('DRV'+str(i),(x+4.2,a),(x+4.2,y-3.25))
    trace(dest,(x-1.1,y+.65),(x-1.6,y+.65),(x-3,y+2.05),(x-3,y+2.7),
          (x-2,y+3.7),(x+6.5,y+3.7),(x+8.5,y+1.7),(x+8.5,a),w=.24)
trace('V3_IN',(4,18),(7,18),(8,17),(8,10.35),(10,8.35),(12,8.35),w=.48)
trace('V3_IN',(7,18),(8,19),(8,28.35),(10,30.35),(12,30.35),w=.48)
trace('FAST',(25.5,8.35),(42.85,8.35),(43.5,9))
trace('FAST',(40.5,19.35),(41.5,18.35),(41.5,11),(43.5,9))
trace('FAST',(40.5,19.35),(56.65,19.35),(58,18))
trace('STORE',(25.5,30.35),(42.85,30.35),(43.5,31))
trace('STORE',(27,19.35),(25,19.35),(23,21.35),(23,24),(26.5,27.5),(26.5,29.35),(25.5,30.35))
trace('STORE',(43.5,31),(45.5,29),(51.7,29),(53.7,31))
z=p.ZONE(b);z.SetLayer(p.B_Cu);z.SetNet(b.FindNet('/GND'));z.SetLocalClearance(300000)
z.SetMinThickness(250000);z.SetPadConnection(p.ZONE_CONNECTION_FULL)
z.Outline().NewOutline()
for a in corners[:-1]:z.Outline().Append(*pt(*a))
b.Add(z)
for t,x,y in [('3V3',4,13.2),('GND',4,23.7),('FAST',58,13.2),('GND',58,23.7),('KL  2m2',46,13.4),('STORE  0.33F',46,37.2),('RB1   /   3.3 V ONLY',11.5,1.9),('GNSS   •   LAB',31.5,38),('150R',24,11.2),('220R',24,33.2),('100R',39,22.2)]:
    text(t,x,y)
p.SaveBoard('RB1.kicad_pcb',b)
b=p.LoadBoard(str(Path('RB1.kicad_pcb').resolve()))
b.BuildConnectivity();p.ZONE_FILLER(b).Fill(b.Zones())
p.SaveBoard('RB1.kicad_pcb',b)
project=Path('RB1.kicad_pro')
a=json.loads(project.read_text())
a['board']['design_settings']['rule_severities']['track_not_centered_on_via']='warning'
rules=a['board']['design_settings']['rules']
rules.update(min_clearance=.20,min_track_width=.2,min_via_annular_width=.15,min_silk_clearance=.15,
             min_text_height=1,min_text_thickness=.15,min_via_diameter=.6,solder_mask_to_copper_clearance=.09)
project.write_text(json.dumps(a,indent=2)+'\n')
