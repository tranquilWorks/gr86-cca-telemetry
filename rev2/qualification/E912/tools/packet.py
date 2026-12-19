"""Produce a traceable assembly and film atlas from native data and the exact HOLD archive."""
from collections import Counter
from functools import lru_cache
import json
import math
from pathlib import Path
import sys
import zipfile

from gerbonara import GerberFile
from PIL import Image, ImageOps
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.colors import HexColor
from reportlab.lib.utils import ImageReader
import shapely as sh

from results import HOME, read, sha, require, output
sys.path.insert(0,str(HOME.parents[1]/'reviews/ASC-R2D-B3-E6-engineering/tools'))
from cam_geometry import flatten, components, object_shape
from drill_artwork import read_excellon

work=Path(sys.argv[1])
src=work/'readback/films'
views=work/'drawings'
fp=json.loads((work/'evidence/board.json').read_text())['fp']
pcb=HOME/'cad/GR86_Rev1.kicad_pcb'
archive=HOME/'checks/plots-HOLD.zip'
with zipfile.ZipFile(archive) as z:
    require(len(z.namelist())==15 and all(z.read(k)==(src/Path(k).name).read_bytes() for k in z.namelist()),'stale films')
pins=read(HOME/'checks/pin-map.csv')
contacts=read(HOME/'assembly/contact-landmarks.csv')
manual={r['Designator'] for r in read(HOME/'assembly/manual.csv')}
site={r["reference"]:r for r in read(HOME/'checks/fit.csv')}
models={r['reference']:r['class'] for r in read(HOME/'assembly/models.csv')}
owner,=[p for p in pins if p['ref']=='U401' and p['pad']=='1']
contacts.append(dict(reference='U401',side='Top',center_x_mm=fp['U401']['xy'][0],
                     center_y_mm=-fp['U401']['xy'][1],contact_x_mm=owner['x_mm'],
                     contact_y_mm=-float(owner['y_mm']),contact='1',contact_net=owner['net']))
require(len(contacts)==len({r['reference'] for r in contacts})==367 and len(manual)==10,'population')
require(all(r['reference'] in models and models[r['reference']] in ('envelope','visual','local') for r in contacts),'models')
sites=Counter(r['side'] for r in contacts)
c=Canvas(str(HOME/'E912-visual-review.pdf'),pagesize=(1020,730),invariant=1,pageCompression=1)
c.setTitle('GR86 | B3-E9.12 | Assembly and artwork review')
c.setAuthor('tranquilWorks')
ink='#142D40'
muted='#435E6B'
light='#D1DDE0'
sea='#006D6A'
rust='#B54221'
blue='#30578A'
bold='Helvetica-Bold'
mono='Courier'
normal='Helvetica'
marker='#E9AA36'
paper='#F1F6F6'
white='#FFFFFF'
pages=[]

def t(x,y,s,size=11,color=ink,font=normal,align='left'):
    c.setFillColor(HexColor(color))
    c.setFont(font,size)
    length=c.stringWidth(s,font,size)
    start=x-{'center':.5,'right':1.,'left':0.}[align]*length
    require(3<=start and start+length<1018 and 5<=y<727,(s,x,y))
    c.drawString(start,y,s)

def line(x,y,u,v,color=light,lw=1):
    c.setStrokeColor(HexColor(color))
    c.setLineWidth(lw)
    c.line(x,y,u,v)

def box(x,y,w,h,color):
    c.setFillColor(HexColor(color))
    c.rect(x,y,w,h,fill=1,stroke=0)

def lines(x,y,width,s,size=11,color=muted,font=normal,lead=15):
    current=''
    for word in s.split():
        nxt=(current+' '+word).strip()
        if c.stringWidth(nxt,font,size)>width:
            require(current,word)
            t(x,y,current,size,color,font)
            current=word
            y-=lead
        else:
            current=nxt
    t(x,y,current,size,color,font)
    return y-lead

def start(section,title,caption):
    i=c.getPageNumber()
    pages.append(title)
    c.bookmarkPage('s%02d'%i)
    c.addOutlineEntry(title,'s%02d'%i)
    box(0,0,1020,730,white)
    box(36,688,6,17,sea)
    t(53,691,'GR86     /     TELEMETRY CCA     /     REV 2',12,ink,bold)
    t(506,692,section.upper(),10,sea,bold,'center')
    t(984,691,'B3-E9.12     /     ENGINEERING HOLD',11,rust,bold,'right')
    t(36,646,title,26,ink,bold)
    t(36,621,caption,12,muted)
    line(36,604,984,604)
    line(36,46,984,46)
    t(36,23,'PCB   '+sha(pcb)[:18]+'     FILMS   '+sha(archive)[:18],10,muted,mono)
    t(498,23,'FOR REVIEW ONLY     /     DO NOT ORDER OR SCALE FROM PDF',10,rust,bold)
    t(984,22,'%02d'%i,12,ink,bold,'right')

def sidebar(items,x=750,top=574,width=230):
    y=top
    for head,body in items:
        t(x,y,head,12,sea,bold)
        y=lines(x,y-21,width,body)-23
    require(y>26,(y,items[-1]))

def image(name,x,y,w,h,face=False):
    pic=Image.open(views/(name+'.png')).convert('RGBA')
    if not face:
        pic=pic.crop(pic.getbbox())
        pic=ImageOps.colorize(pic.getchannel('A'),white,ink)
    else:
        pic=pic.convert('RGB')
    c.drawImage(ImageReader(pic),x,y,w,h,anchor='c',preserveAspectRatio=True)

for side,items in [
    ('Top',[
        ('Factory assembly','Fit 356 surface-mount placements across both faces, then nine top-entry through-hole parts and C407 from below. Obtain a signed process plan for each operation.'),
        ('Owner installation','Fit U401 after assembly. Its antenna, contact strip, grounding and polarity require a separate inspection before power.'),
        ('Power stage','Check L121 head clearance and case height. Inspect the U121 thermal pad and via treatment by X-ray. Keep both R122 and R123 fitted.'),
        ('Body representation','The solids show location and screening envelopes. Check assembly/models.csv and the package drawings before relying on the fit or orientation of any part.')]),
    ('Bottom',[
        ('Component side','This is the view looking at the rear of the assembly. The readback pages identify which views are mirrored.'),
        ('C407 after reflow','Confirm rear height, process access from above and package polarity. Move C407 to the owner only if the factory cannot supply, fit or ship it.'),
        ('Startup interlock','Inspect U154, its four-terminal orientation, the adjacent C161 and the path to U152. Do not bridge the two PG connections.'),
        ('Harness and enclosure','Review the USB shell, connector seating force, support points, cable sweep and fixture access on the actual housing.')])]:
    start('Assembly',side+' assembly',f'{sites[side]} populated sites including owner parts. KiCad 9 view with all fitted bodies. Verify production geometry on the samples.')
    image(side.lower(),36,60,688,530,True)
    sidebar(items)
    c.showPage()

# Maps in component-side view. Use the centre and contact coordinates exported
# independently of the drawings, then verify the centres against the native board.
outline=GerberFile.open(next(src.glob('*.gm1')))
def path(g,pt,stroke,fill=None,width=.45):
    if stroke:c.setStrokeColor(HexColor(stroke))
    if fill:c.setFillColor(HexColor(fill))
    c.setLineWidth(width)
    for shape in components(g):
        if shape.is_empty or shape.area<1e-8:continue
        pen=c.beginPath()
        for ring in (shape.exterior,*shape.interiors):
            for i,(x,y) in enumerate(ring.coords):
                (pen.moveTo if i==0 else pen.lineTo)(*pt(x,y))
            pen.close()
        c.drawPath(pen,stroke=int(bool(stroke)),fill=int(bool(fill)),fillMode=0)

whole=flatten(outline,sh.box(-40,-95,110,15))
map_labels=[]
for side in ('Top','Bottom'):
    d=1 if side=='Top' else -1
    def pt(x,y):
        return 380+4.70*d*(float(x)-43.25),324+4.70*(float(y)+39.5)
    start('Placement',side+' component map','Look at the populated face. The orange dot marks the contact in assembly/contact-landmarks.csv. Zoom for the small parts.')
    box(36,56,688,538,paper)
    path(whole,pt,muted,None,.5)
    for xx in range(-20,111,10):
        gx,_=pt(xx,0)
        t(gx,585,str(xx),7,muted,mono,'center')
        t(gx,60,str(xx),7,muted,mono,'center')
    for yy in range(-90,11,10):
        _,gy=pt(0,yy)
        t(45,gy-2,str(yy),7,muted,mono)
        t(717,gy-2,str(yy),7,muted,mono,'right')
    corners=[]
    marks=[]
    for item in contacts:
        if item["side"]!=side:continue
        r=item['reference']
        x,y=pt(item['center_x_mm'],item['center_y_mm'])
        a,b=pt(item['contact_x_mm'],item['contact_y_mm'])
        u,v=fp[r]['xy']
        require(math.dist((x,y),pt(u,-v))<.002 and fp[r]['l']==(0 if d>0 else 5),r)
        color=blue if r=='U401' else sea if r in manual else ink
        for q in fp[r]['court']:
            path(sh.Polygon([(xx,-yy) for xx,yy in q]),pt,color if r in manual|{'U401'} else '#B1C8CF',
                 '#DCE9F7' if r=='U401' else '#C6E5DD' if r in manual else white,.5 if r in manual else .3)
        marks.append((r,x,y,a,b,color))
        corners.extend([(a-1.35,b-1.35,a+1.35,b+1.35),(x-.85,y-.85,x+.85,y+.85)])
    for r,x,y,a,b,color in marks:
        line(x,y,a,b,muted,.44)
        for u,v,radius,fill in ((x,y,.76,color),(a,b,1.18,rust)):
            c.setFillColor(HexColor(fill))
            c.circle(u,v,radius,stroke=0,fill=1)
    # Search for a short, unambiguous printed label clear of other labels and both landmarks.
    labels=[]
    def near(x,y,box):
        l,b,h,u=box
        return l-18<=x<=h+18 and b-18<=y<=u+18
    def overlaps(b,z):
        return not (b[0]>=z[2] or z[0]>=b[2] or b[1]>=z[3] or z[1]>=b[3])
    for r,x,y,a,b,color in sorted(marks,key=lambda v:-sum(near(v[1],v[2],z) for z in corners)):
        fs=6.3 if r in manual|{'U401'} else 5.25
        half=c.stringWidth(r,bold,fs)/2+.75
        rh=fs*.55
        found=None
        for j in range(3,46):
            for deg in (90,270,60,120,240,300,30,150,210,330,0,180):
                X=x+j*math.cos(math.radians(deg))
                Y=y+j*math.sin(math.radians(deg))
                rect=X-half,Y-rh,X+half,Y+rh
                if rect[0]<60 or rect[2]>697 or rect[1]<69 or rect[3]>583:continue
                if not any(overlaps(rect,z) for z in corners):
                    found=(X,Y)
                    break
            if found:break
        require(found,r)
        corners.append(rect)
        labels.append((r,x,y,X,Y,fs,rect,color))
    for r,x,y,X,Y,fs,rect,color in labels:
        line(x,y,X,Y,color,.33)
    for r,x,y,X,Y,fs,rect,color in labels:
        box(rect[0],rect[1],rect[2]-rect[0],rect[3]-rect[1],white)
        t(X,Y-fs*.35,r,fs,color,bold,'center')
        map_labels.append(r)
    subset=[r for r in contacts if r['side']==side]
    hands=sorted({r['reference'] for r in subset}&manual)
    owner_n=int(side=='Top')
    sidebar([(f'{len(subset)} sites',f'{len(subset)-len(hands)-owner_n} factory SMT, {len(hands)} factory through-hole, {owner_n} owner installation.'),
             ('Factory through-hole',', '.join(hands)+'. Green outlines identify parts fitted after SMT.'),
             ('Installation','Blue marks U401, the owner-installed PA1616D. Leave these pads free of factory paste.' if owner_n else
              'Rear C407 is in the factory BOM. The fallback changes only the responsibility for this part. Check its positive lead on pad 1.'),
             ('Coordinate convention','Ticks are millimetres in CPL coordinates, positive Y up. Bottom view reverses X for visual checking. Keep the supplied CPL unchanged.'),
             ('First article','Check the dot against the named contact and the factory rotation preview. Some devices use a landmark other than pin 1.')])
    c.showPage()
require(Counter(map_labels)==Counter(r["reference"] for r in contacts),"map omissions")

def legend(film,window):
    # Silk orientation dots are semicircular strokes with width equal to
    # diameter. Buffer the centreline to avoid a zero-radius inner arc.
    from gerbonara.graphic_objects import Arc
    from gerbonara.utils import MM,approximate_arc
    shape=sh.GeometryCollection()
    for obj in film.objects:
        (a,b),(d,e)=obj.bounding_box(MM)
        x0,y0,x1,y1=window.bounds
        if a>x1 or b>y1 or d<x0 or e<y0:continue
        if isinstance(obj,Arc):
            v,=obj.to_primitives(MM)
            pts=list(approximate_arc(v.cx,v.cy,v.x1,v.y1,v.x2,v.y2,v.clockwise,max_error=.00002))
            require(math.dist(pts[-1],(v.x2,v.y2))<.002,'arc endpoints')
            part=sh.LineString(pts).buffer(v.width/2,quad_segs=64)
        else:
            part=object_shape(obj)
        part=part.intersection(window)
        shape=shape.union(part) if obj.polarity_dark else shape.difference(part)
    return shape

@lru_cache(None)
def layer(ext):
    return GerberFile.open(next(src.glob('*.'+ext)))

holes=[h for kind in ('PTH','NPTH') for h in read_excellon(
       src/('GR86_Rev1-'+kind+'.drl'),kind,6)]
require(len(holes)==881,'drills')
dark='#102734'
copper='#2B666F'
bright='#95DBDF'
cream='#FFEBC7'
def detail(title,side,bounds,refs,checks):
    x0,y0,x1,y1=bounds
    refs=refs.split()
    d=1 if side=='Top' else -1
    short='t' if d>0 else 'b'
    view='Top, component view' if d>0 else 'Bottom, component view with X reversed'
    start('Film inspection',title,view+'. Dimensions and coordinates are in mm. Inspect the plotted films at full scale.')
    scale=min(632/(x1-x0),396/(y1-y0))
    def pt(x,y):
        return 380+d*scale*(x-(x1+x0)/2),346+scale*(y+(y1+y0)/2)
    window=sh.box(x0,-y1,x1,-y0)
    l,b=pt(x0 if d>0 else x1,-y1)
    r,u=pt(x1 if d>0 else x0,-y0)
    step=2. if scale>27 else 4.
    if scale>60:step=1.
    box(36,107,688,476,paper)
    box(l,b,r-l,u-b,dark)
    for x in range(math.ceil(x0),math.floor(x1)+1):
        if x%step==0:
            a=pt(x,0)[0]
            t(a,b-15,str(x),8,muted,mono,'center')
            line(a,b-4,a,b,muted,.55)
    for y in range(math.ceil(y0),math.floor(y1)+1):
        if y%step==0:
            a=pt(0,-y)[1]
            t(l-7,a-2,str(y),8,muted,mono,'right')
            line(l-4,a,l,a,muted,.55)
    # Flatten the archived copper before clipping the openings to the metal.
    # CAD graphics alone can hide keepouts, negative regions and paste edits.
    cu=flatten(layer('g'+short+'l'),window)
    mask=flatten(layer('g'+short+'s'),window)
    paste=flatten(layer('g'+short+'p'),window)
    silk=legend(layer('g'+short+'o'),window)
    require(cu.area>0 and mask.area>0,refs)
    c.saveState()
    border=c.beginPath()
    border.rect(l,b,r-l,u-b)
    c.clipPath(border,stroke=0)
    path(cu.simplify(.001),pt,None,copper)
    path(mask.intersection(cu).simplify(.001),pt,None,marker)
    path(mask.simplify(.001),pt,bright,None,.48)
    path(paste.simplify(.001),pt,cream,None,1.18)
    path(silk.simplify(.001),pt,None,'#B4D1D5')
    path(whole.intersection(window),pt,white,white,.42)
    for drill in holes:
        geom=(sh.Point(drill.start) if drill.start==drill.end else sh.LineString(
            [drill.start,drill.end])).buffer(drill.diameter/2,quad_segs=16)
        if not window.intersects(geom):continue
        path(geom,pt,'#ABCED8' if drill.kind=='PTH' else white,'#050F19',.54)
    c.restoreState()
    segment=step if scale*step<144 else step/2
    line(65,566,65+segment*scale,566,ink,1.5)
    for dx in (0,segment*scale):line(65+dx,562,65+dx,570,ink)
    t(75+segment*scale,562,f'{segment:g} mm',10,ink,bold)
    t(695,562,'BOARD X, Y     /     +Y DOWN',9,muted,bold,'right')
    for x,clr,s in [(39,copper,'Copper'),(144,marker,'Open copper'),(263,bright,'Mask edge'),
                    (372,cream,'Paste edge'),(481,'#B4D1D5','Legend'),(575,'#050F19','Drill or slot')]:
        box(x,76,16,13,dark)
        box(x+2,78,12,9,clr)
        t(x+22,78,s,10,muted)
    t(750,569,'Placement centres',12,sea,bold)
    t(750,548,'REF             X         Y      DEG',10,muted,mono)
    y=528
    for ref in refs:
        f=fp[ref]
        x0p,y0p=f['xy']
        require(f['l']==(0 if d>0 else 5) and window.contains(sh.Point(x0p,-y0p)),ref)
        t(750,y,f'{ref:<7}{x0p:10.3f}{y0p:10.3f}{f["angle"]:9.1f}',10,ink,mono)
        y-=15
    line(750,y+3,982,y+3)
    sidebar(checks,top=y-22)
    c.showPage()

detail('C127 and C128   /   5 V ceramic pair','Top',(54.8,33.4,71.85,42.55),'C127 C128 R128',[
    ('TDK CGA6M1X7S1A336M200AC','Keep both C3833292 parts. The 2.08 inner gap, 1.08 land length and 2.30 land width are inside the TDK reflow range. Probe C127.1 and compare TP122. The feedback tap is at the tee (61.56, 35.70).'),
    ('Clearance','The requested 2.20 gap with 1.10 lands leaves 0.165 to the other polarity here. The revised pair gives 0.245. Confirm etch and mask on both sites.'),
    ('R128','Keep the 20 milliohm link. A short here defeats the remote resonance control. Inspect both fillets and measure end-to-end resistance with Kelvin probes.')])
detail('U121   /   switcher and ripple injection','Top',(38.8,20.6,56.2,36.9),'U121 C123 C124 R121 R122 R123 R124 C125 C126',[
    ('Before power','Check the feedback string, 8.45 kOhm R124 and both small capacitors. Never enable a board missing R122 or R123. Verify C124 symmetry and the thermal pad.'),
    ('Layer transition','Trace the C123 return to the ground plane. Confirm the exposed-pad fill and via cap requirements with the finished stack.'),
    ('Measurement','Use a low-inductance probe return at the pins. Log minimum off time, feedback ripple, peak current and recovery at hot and cold input extremes.')])
detail('D101   /   main reverse protection','Top',(1.55,26.2,29.9,38.45),'F101 D101',[
    ('Polarity','Confirm SDT15150VP5-13D. The two left anodes share pin 2 from F101. The large cathode on the right is pin 1. D1111 on the display branch stays S5J.'),
    ('Anode fit','Both lands are 1.48 by 1.43. Verify the branch split, heel coverage and equal wetting. Check the cut tape and machine preview against this view.'),
    ('Heat path','Check the six cathode apertures and 0.30 webs. Inspect the tab by X-ray. Verify forward drop through the complete pickup sequence, reverse leakage and local temperature.')])
detail('C407   /   soldering side','Top',(31.7,-10.25,46.4,-1.1),'R166 R167',[
    ('Insert from the other side','Plated slots are 2.00 by 1.00 on 5.00 pitch. The right rectangular land is positive in this view. Keep paste off both leads.'),
    ('Iron access','Approach vertically. Check the tip against R166 and R167 on the actual tool. The tighter calculated residual clearance is 0.143 mm with a 1 mm tip radius and all assigned offsets.'),
    ('After assembly','Check wetting, fill, fillet, cut length and insulation. No reflow or dip. Confirm the approved iron profile before loading the part.')])
detail('C407   /   insertion side','Bottom',(31.6,-10.35,49.6,0.1),'C407 R412',[
    ('Positive on the left','View the rear directly. The rounded rectangle is pad 1, GPS_STORE. Check the package polarity mark against the plus and continuity to R412 before soldering.'),
    ('Do not force the leads','Confirm the slot profile and fit gauge. Check lead pitch, straightness, rotation and standoff against checks/FMR.json. Verify R412 clearance and installed height.'),
    ('Acquisition','Use only the confirmed factory process or the documented two-owner fallback. Preserve charge-state, shipping and inspection records by serial number.')])

detail('U154   /   3.3 V startup interlock','Bottom',(32.4,-.4,48.8,10.25),'U154 C161 R151 U152 R156',[
    ('Orientation','Check U154 pin 1 at ground, pin 2 at RUN, pin 3 at the U152 PG output and pin 4 at its supply. Verify MAX811M grade and top mark against the lot.'),
    ('Reset sequence','The manual reset input has an internal pull-up. Check the low and high levels under load. Confirm PG and reset timing during slow ramps, cranking and rapid restarts.'),
    ('Assembly','Inspect U152 under its body. Kelvin check R151 for 142 to 159 milliohms. C161 bypasses U154 pin 4. Do not fit C165.')])
detail('J1201   /   USB shell and signals','Bottom',(12.5,-11.2,26.5,-1.25),'J1201',[
    ('USB4105-GF-A','Keep the original shell stake length. Inspect the four slots, two peg holes, seating face, edge position and 1.6 mm board thickness.'),
    ('Contact row','Verify orientation, VBUS continuity, tied D contacts, CC networks, guard spacing and paste transfer. Inspect bridges under magnification.'),
    ('Installed cable','Relieve strain at the enclosure. Check both plug orientations. The supplier must confirm stack, impedance and coupons before fabrication.')])
detail('C504 to C506   /   ceramic bank','Top',(12.5,15.9,29.7,27.8),'C504 C505 C506 C532 C103',[
    ('Reflow lands','Inspect paired fillets, coplanarity and stencil centring. The neighbouring high-voltage C103 has a different terminal and land specification.'),
    ('C532 ground','The diagnostic copper spacing from pad 2 to OIL_5V is 0.2098 mm. Confirm the compensated separation with the fabricator.'),
    ('Mechanical screen','Check pickup and component clearance at C505 and C506. Inspect the edges after panel separation and vibration. Reject cracking or insulation loss.')])
detail('U1401   /   sensor excitation','Top',(35.7,60.,60.8,76.4),'U1401 L1401 C1403 C1404 C1405 C1407 R1401 R1402 R1403 R1404',[
    ('Energy storage','C1404 and C1405 are polarized. Verify pad 1 to SENSOR_REG and pad 2 to GND before power. Check positive marks on tape and board.'),
    ('Calibration','Confirm physical access to R1401 and all fixture points. Hold the probe tolerance and tip geometry in checks/fixture.csv. Test cross-channel ratio faults.'),
    ('Regulation','Measure ripple and load-step settling with the installed harness. Check C1409 loop gain, startup, fault current and recovery.')])
detail('C1401   /   source capacitance','Bottom',(56.3,19.45,71.3,29.05),'C1401',[
    ('5V_SOURCE','Check the 22 uF part on the source side of R128. Keep C1402 on +5V. Treat a missing link, bridge or capacitor swap as a build failure.'),
    ('Bias and life','Confirm at least 7.7 uF effective on the admitted C1401 corners. A nominal capacitance reading at zero bias cannot establish that limit.'),
    ('Board loading','Inspect solder volume, insulation and cracking after assembly and environmental tests. Confirm source and load voltages at the same time during load steps.')])
detail('R511 and R521   /   input conditioning','Bottom',(69.25,29.3,87.7,42.4),'R511 R521 R513 R523',[
    ('Identity','Verify actual MPN, value and reel code. Match R511 and R521 to the signed supply return. Protect the cleanliness of the high-impedance nodes.'),
    ('Calibration','Check both channels individually and together. Retain the raw reference, injected error and post-calibration residuals. Repeat at temperature.'),
    ('Assembly','Inspect solder fillets and probe scars. Reject bridges, lifts, wrong values and coating residue in the measurement area.')])
detail('U401   /   owner installation','Top',(41.5,-2.0,67.5,19.8),'U401 C403',[
    ('PA1616D','Verify pin 1 against GPS_3V3 and pin 4 against VBACKUP. Check grounding, clear sky view, RF clearance and orientation in the vehicle.'),
    ('No factory paste','Keep the contact rows clear for owner soldering. Use the same module for both assembly splits. Inspect all contacts, then verify supply and backup behaviour.'),
    ('Functional check','Record a cold fix, PPS timing, retention and restart results. Expect a cold start after a fully depleted first short charge. Never promise a warm fix solely from the model.')])

for i,(a,b,help_a,help_b) in enumerate([
        ('F.Cu','In1.Cu','L1   /   top copper','L2   /   inner 1'),
        ('In2.Cu','In3.Cu','L3   /   inner 2','L4   /   inner 3'),
        ('In4.Cu','B.Cu','L5   /   inner 4','L6   /   bottom copper'),
        ('F.Mask','B.Mask','Front openings','Rear openings'),
        ('F.Paste','B.Paste','Front stencil','Rear stencil'),
        ('F.Silkscreen','B.Silkscreen','Front legend','Rear legend')]):
    title=('Copper layers 1 and 2','Copper layers 3 and 4','Copper layers 5 and 6',
           'Solder mask','Stencil apertures','Component legends')[i]
    start('Layer index',title,'Native KiCad layer previews. Both images look through the top. Use the readback and drill reports for dimensional checks.')
    for j,(file,note) in enumerate(((a,help_a),(b,help_b))):
        x=36+j*482
        t(x,570,note,15,ink,bold)
        t(x+466,570,file,11,sea,mono,'right')
        image(file,x,160,466,388)
    lines(36,120,923,[
          'Follow the regulator commutation loop, ceramic pair and ground stitching. Inspect each return transition and confirm the ground plane on the compensated stack.',
          'Inspect the USB path through L4. Check the revised L3 return. Both plotters now clear the three prior slivers. Require a stack-specific impedance agreement and coupons.',
          'Confirm ground continuity near the L6 USB launch, reference changes, connector shield and switch returns. Check the installed-cable measurements against the channel limits.',
          'Check actual openings around the lead slots, thermal vias, test pads and micro-pitch packages. Copper caps and filling require explicit fabricator acceptance.',
          'Inspect the opening areas, windowed apertures and paste relief. Verify there is no factory paste on U401 or the manual through-hole sites. Qualify transfer on both sides.',
          'Check polarity marks, orientation, switch labels and the board revision on finished artwork. Use the placement maps for references intentionally hidden on the board.'][i],12,muted,lead=17)
    c.showPage()

require(len(pages)==22 and len(set(pages))==len(pages),'review page coverage')
output('checks/atlas.json',dict(board=sha(pcb),plots=sha(archive),pages=pages,
       counts=sites,models=Counter(models[r] for r in map_labels),
       preview_png={p.stem:sha(p) for p in sorted(views.glob("*.png"))
          if p.stem in ('top','bottom') or p.with_suffix('.svg').exists()}))

c.save()
