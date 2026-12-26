"""Generate review-only vector placement views directly from the issued KiCad board.

All coordinates remain in the same top-view datum, including the reverse side.
Pins, drill geometry and courtyards are visible. No copper, model or panel edits.
"""
from collections import defaultdict
from html import escape
from pathlib import Path
import csv,hashlib,io,json,math,re,sys
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.colors import HexColor
from reportlab.pdfbase.pdfmetrics import stringWidth

E=Path(__file__).resolve().parents[1]
C=E/'checks'
INK='#102f45'
TEAL='#006c63'
SMOKE='#526c7d'
PAPER='#f4f7f7'
AMBER='#a23c14'
GOLD='#d47826'
W,H=2520,1360
PW,PH=1150,923
PANELS=[
 ('Placement overview',37.5,39.5,137,'All six mounting holes, seven Micro-Fit interfaces and the component fields share one datum.'),
 ('USB and vehicle input',11,6.2,45.5,'Check J1201 stake access, F1 support and the mounting-hole boundaries.'),
 ('Logic converter and backup supply',39.7,6.2,45.5,'Inspect U151, L151, U403 and both ends of C407 before fitting the owner module.'),
 ('Module, GNSS and programming',78,6.2,45.5,'Keep the antenna region clear. Stage programming with the board isolated.'),
 ('Display branch and debug access',-1.5,39.75,45.5,'Check isolated returns, the display fuse, line protection and reliable access to both headers.'),
 ('Protected input and main converter',39.7,39.75,45.5,'Follow input protection, R128, the 5 V bypass banks and the U123 threshold network.'),
 ('Host and power-loss interlock',78,39.75,45.5,'Review the request, trip latch and bidirectional disconnect next to the card path.'),
 ('CAN and RS-485',11,73.3,45.5,'Check D1001 at J706, direction control and access for selective soldering.'),
 ('Motion sensor and analog supply',39.7,73.3,45.5,'Check U1301 mask webs, U1401 exposed pad and the C407 clearance on the opposite side.'),
 ('Card, warning and sensor inputs',78,73.3,45.5,'Check socket clearance, R810, the divided thresholds, CT timing and J701 support.'),
 ('5 V local power path',52,27,32,'Review the loop on both faces. Confirm JLC thermal-via treatment and direct access to R128 separately.'),
 ('3.3 V compensation and sensing',33,13,30,'Check the shunt sense lands, U151 exposed pad, return route and thermal contact area.'),
 ('SD authorization and warning',88.65,60.6,20.5,'R812, R819, R813 and R821 set the warning ratio. C811 limits ripple at U804.3.'),
 ('GNSS charge and isolation',48.5,3.5,35,'Inspect the keyed capacitor lands, polarity and local tool access. U401 is the only owner-fitted component.'),
]

def outline(src):
    edges=[]
    for item in re.findall(r'(?ms)^\t\(gr_.*?^\t\)$',src):
        if '(layer "Edge.Cuts")' not in item:continue
        pts=[(float(x),float(y))for x,y in re.findall(r'\((?:start|mid|end) ([-.\d]+) ([-.\d]+)\)',item)]
        if '(gr_arc' in item:
            # Quadratic interpolation through exact endpoints and mid-point
            # at these two sub-mm fillets, for display only.
            a,b,c=pts
            def p(u):
                return tuple(x*(2*u*u-3*u+1)+y*4*u*(1-u)+z*(2*u*u-u) for x,y,z in zip(a,b,c))
            pts=[p(i/16)for i in range(17)]
        else:assert '(gr_line' in item and len(pts)==2
        edges.append(pts)
    assert len(edges)==41
    ring=edges.pop(0)
    while edges:
        i=next(i for i,e in enumerate(edges) if ring[-1] in (e[0],e[-1]))
        line=edges.pop(i)
        if line[0]!=ring[-1]:line.reverse()
        ring.extend(line[1:])
    assert ring[0]==ring[-1]
    return ring

class Drawing:
    def __init__(self):
        self.out=io.BytesIO()
        self.canvas=Canvas(self.out,pagesize=(W,H),invariant=1,pageCompression=1)
        self.canvas.setTitle('GR86 Rev 2 E9.20 | Placement review | Engineering HOLD')
        self.canvas.setAuthor('GR86 telemetry engineering')
        self.canvas.setCreator('E9.20 native geometry review')
        self.pages=[]

    def page(self,i,title):
        self.canvas.bookmarkPage('P'+str(i))
        self.canvas.addOutlineEntry(f'{i+1:02}  {title}','P'+str(i))
        self.svg=[f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" font-family="Helvetica,Arial,DejaVu Sans,sans-serif"><title>{escape(title)} | Engineering HOLD</title>']
        self.unique=0

    def complete(self):
        self.svg.append('</svg>')
        self.pages.append(('\n'.join(self.svg)+'\n').encode())
        self.canvas.showPage()

    def styles(self,fill,color,width):
        if fill:self.canvas.setFillColor(HexColor(fill))
        if color:self.canvas.setStrokeColor(HexColor(color))
        self.canvas.setLineWidth(width)
        return f'fill="{fill or "none"}" stroke="{color or "none"}" stroke-width="{width}"'

    def rect(self,x,y,w,h,fill=None,stroke=None,lw=.75,r=0):
        attrs=self.styles(fill,stroke,lw)
        self.canvas.roundRect(x,H-y-h,w,h,r,fill=int(bool(fill)),stroke=int(bool(stroke)))
        self.svg.append(f'<rect x="{x:.2f}" y="{y:.2f}" width="{w:.2f}" height="{h:.2f}" rx="{r:.2f}" {attrs}/>')

    def poly(self,points,fill=None,stroke=None,lw=.8):
        attrs=self.styles(fill,stroke,lw)
        p=self.canvas.beginPath()
        p.moveTo(points[0][0],H-points[0][1])
        for x,y in points[1:]:p.lineTo(x,H-y)
        p.close()
        self.canvas.drawPath(p,stroke=int(bool(stroke)),fill=int(bool(fill)))
        pairs=' '.join(f'{x:.2f},{y:.2f}' for x,y in points)
        self.svg.append(f'<polygon points="{pairs}" {attrs}/>')

    def label(self,x,y,s,size=18,color=INK,bold=False,align='start',turn=False):
        font='Helvetica-Bold' if bold else 'Helvetica'
        c=self.canvas
        c.saveState()
        c.setFillColor(HexColor(color))
        c.setFont(font,size)
        c.translate(x,H-y)
        if turn:c.rotate(90)
        {'start':c.drawString,'middle':c.drawCentredString,'end':c.drawRightString}[align](0,0,s)
        c.restoreState()
        transform=f' transform="rotate(-90 {x:.2f} {y:.2f})"' if turn else ''
        self.svg.append(f'<text x="{x:.2f}" y="{y:.2f}" font-size="{size:.2f}" font-weight="{700 if bold else 400}" fill="{color}" text-anchor="{align}"{transform}>{escape(s)}</text>')

    def clip(self,x,y):
        self.canvas.saveState()
        path=self.canvas.beginPath()
        path.rect(x,H-y-PH,PW,PH)
        self.canvas.clipPath(path,stroke=0,fill=0)
        self.unique+=1
        u=self.unique
        self.svg.append(f'<defs><clipPath id="b{u}"><rect x="{x}" y="{y}" width="{PW}" height="{PH}"/></clipPath></defs><g clip-path="url(#b{u})">')

    def restore(self):
        self.svg.append('</g>')
        self.canvas.restoreState()

def draw_face(out,b,active,edge,side,idx,cx,cy,span):
    x=74+(1262 if side else 0)
    y=253
    scale=PW/span
    x0,x1=cx-span/2,cx+span/2
    y0,y1=cy-PH/2/scale,cy+PH/2/scale
    def point(a,b):return x+(a-x0)*scale,y+(b-y0)*scale
    def inside(a,b):return x0<a<x1 and y0<b<y1
    def points(ps):
        if not ps or max(p[0]for p in ps)<x0 or min(p[0]for p in ps)>x1 or max(p[1]for p in ps)<y0 or min(p[1]for p in ps)>y1:return []
        return [point(*p) for p in ps]
    out.rect(x,y-75,PW,45,INK)
    out.label(x+16,y-44,'B.Cu     REAR     /     THROUGH THE BOARD' if side else 'F.Cu     FRONT     /     COMPONENT VIEW',19,'#ffffff',True)
    out.label(x+PW-18,y-44,f'X  {x0:.1f} to {x1:.1f}      Y  {y0:.1f} to {y1:.1f}   mm',17,'#e5f4f5',False,'end')
    tick=10 if idx==0 else 5 if span>30 else 2
    for v in range(math.ceil(x0/tick)*tick,math.ceil(x1),tick):
        a,_=point(v,y0)
        out.label(a,y-8,str(v),15,SMOKE,False,'middle')
    for v in range(math.ceil(y0/tick)*tick,math.ceil(y1),tick):
        _,a=point(x0,v)
        out.label(x-9,a+5,str(v),15,SMOKE,False,'end')
    out.clip(x,y)
    out.rect(x,y,PW,PH,'#e5ebee')
    out.poly([point(*v) for v in edge],'#ffffff','#738c98',1.8)
    for v in range(math.ceil(x0),math.ceil(x1)):
        if idx==0 and v%tick:continue
        a,_=point(v,y0)
        out.rect(a,y,1. if v%tick==0 else .6,PH,'#cedde2' if v%tick==0 else '#e8eef1')
    for v in range(math.ceil(y0),math.ceil(y1)):
        if idx==0 and v%tick:continue
        _,a=point(x0,v)
        out.rect(x,a,PW,1. if v%tick==0 else .6,'#cedde2' if v%tick==0 else '#e8eef1')
    faces={r:f for r,f in b['fp'].items() if f['l']==side}
    def line_color(r):
        if r=='U401':return '#8f5612'
        if r in faces and faces[r]['dnp']:return '#9a426c'
        if r in active:return TEAL
        return '#8ca0ab'
    for r,f in sorted(faces.items()):
        for ring in f['court']:
            qs=points(ring)
            if qs:out.poly(qs,None,line_color(r),1.9 if r in active else 1.1)
    for p in b['p']:
        if not p['num'] or side not in p['l']:continue
        for poly in p['poly']:
            qs=points(poly)
            if qs:out.poly(qs,GOLD if p['num']=='1' else '#a3cfcb' if p['ref']in active else '#c6d3da','#ffffff',.5)
    for p in b['p']+b['v']:
        if not inside(*p['xy']):continue
        a,h=point(*p['xy'])
        if 'd'in p:w=ht=p['d']
        else:
            w,ht=p['drill']
            if p['ang']%180==90:w,ht=ht,w
        if w:out.rect(a-scale*w/2,h-scale*ht/2,scale*w,scale*ht,'#ffffff','#788995',.65,max(.1,min(w,ht)*scale/2))
    labels={}
    # Fit the label inside the projected courtyard, rotated for narrow
    # vertically mounted packages. Keep the label distinct from pin 1.
    for ref,f in sorted(faces.items()):
        if not inside(*f['xy']):continue
        a,h=point(*f['xy'])
        ps=[point(*p) for ring in f['court'] for p in ring]
        width=max(p[0] for p in ps)-min(p[0] for p in ps)
        height=max(p[1] for p in ps)-min(p[1] for p in ps)
        vertical=height>1.32*width
        span,thick=(height,width)if vertical else(width,height)
        ratio=stringWidth(ref,'Helvetica-Bold',1.)
        sz=min(22 if idx else 14,span*.75/ratio,thick*.52)
        if sz<4.9 and not idx:continue
        sz=max(sz,6.5 if idx else 4.9)
        n,m=sz*(ratio+.38),sz*1.13
        if vertical:n,m=m,n
        if min(a-x-n/2,x+PW-a-n/2,h-y-m/2,y+PH-h-m/2)<1:continue
        color=line_color(ref) if ref=='U401' or f['dnp'] or ref in active else INK
        labels[ref]=(a,h,n,m,sz,vertical,color)
    for r,(a,h,n,m,sz,turn,color) in labels.items():
        out.rect(a-n*.5,h-m*.5,n,m,'#ffffff',r=.14*sz)
        out.label(a+(.34*sz if turn else 0),h+(0 if turn else sz*.34),r,sz,color,True,'middle',turn)
    out.restore()
    out.rect(x,y,PW,PH,None,'#89a1ab',1.3)
    return labels

def main(work,write):
    board_data=(work/'cad/GR86_Rev1.kicad_pcb').read_bytes()
    assert board_data==(E/'cad/GR86_Rev1.kicad_pcb').read_bytes()
    b=json.loads((work/'evidence/board.json').read_bytes())
    assert len(b['fp'])==504
    ring=outline(board_data.decode())
    with (C/'component-delta.csv').open() as f:
        active={r['ref'] for r in csv.DictReader(f)}
    out=Drawing()
    assigned=defaultdict(list)
    for i,(title,cx,cy,span,caption) in enumerate(PANELS):
        out.page(i,title)
        out.rect(0,0,W,H,PAPER)
        out.label(74,53,'GR86   /   TELEMETRY CCA      +      REV 2     E9.20',20,TEAL,True)
        out.label(W-34,53,'ENGINEERING HOLD     /     PLACEMENT REVIEW',20,AMBER,True,'end')
        out.label(74,128,title,45,INK,True)
        out.label(W-34,123,f'{i+1:02}    /    {len(PANELS):02}',30,INK,True,'end')
        for side in (0,5):
            results=draw_face(out,b,active,ring,side,i,cx,cy,span)
            if i:
                for ref in results:assigned[ref].append(i+1)
        out.label(74,1222,caption,23,INK,True)
        out.label(74,1265,'Both faces share the top-view datum. +X runs right and +Y runs down. Use native copper and component drawings for dimensions.',18,SMOKE)
        for n,(t,color) in enumerate([('Revised / moved',TEAL),('Pad 1',GOLD),('Dry site','#9a426c'),('Owner fit U401','#8f5612'),('Other sites',INK)]):
            offset=(0,242,393,556,782)[n]
            out.rect(74+offset,1300,17,17,color,r=3)
            out.label(99+offset,1316,t,18,INK)
        out.label(W-34,1316,'BOARD SHA256    '+hashlib.sha256(board_data).hexdigest()[:24]+'     /     BOTH LOTS ON HOLD',18,INK,True,'end')
        out.complete()
    assert set(assigned)==set(b['fp']),sorted(set(b['fp'])-set(assigned))
    out.canvas.save()
    for name,contents in [('placement-HOLD.svg',out.pages[0]),('placement-HOLD.pdf',out.out.getvalue())]:
        dest=C/name
        if write:dest.write_bytes(contents)
        assert dest.read_bytes()==contents,name
    s=io.StringIO()
    wr=csv.writer(s,lineterminator='\n')
    wr.writerow(['ref','face','x_mm','y_mm','detail_pages'])
    for r,page in sorted(assigned.items()):
        f=b['fp'][r]
        wr.writerow([r,'B' if f['l'] else 'F',*f['xy'],' '.join(map(str,page))])
    p=C/'placement-index-HOLD.csv'
    if write:p.write_text(s.getvalue())
    assert p.read_text()==s.getvalue()
    print('Indexed',len(assigned),'native objects on',len(out.pages),'sheets. Top datum, HOLD.')
    return out

if __name__=='__main__':
    assert __debug__ and sys.argv[2:] in ([],['--write'])
    main(Path(sys.argv[1]).resolve(),len(sys.argv)==3)
