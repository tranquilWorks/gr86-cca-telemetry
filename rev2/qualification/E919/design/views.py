"""Project native courtyard and pad polygons, with both faces in top-view coordinates."""
from pathlib import Path
from html import escape
import json,sys,math
E=Path(__file__).resolve().parents[1]
d=json.loads((Path(sys.argv[1])/'evidence/board.json').read_bytes())
active=set(json.loads((E/'placement.json').read_bytes())['positions_mm_deg_side'])|{'C132','R153','R156','C170','C805','Q121','C140','R174','R125','R126','C407','U123','C204','L121','C127','C128','U151','U154','C155','C156','C157','R155','C162','R412','U401','J201','U405','C802','R809','U801','J801','U201','C139','R138','R122','R123'}
doc=[];draw=doc.append
def note(x,y,label,size=18,color='#18354c',weight=500,align='start',extra=''):
    draw(f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" font-weight="{weight}" text-anchor="{align}" {extra}>{escape(label)}</text>')
draw('<svg xmlns="http://www.w3.org/2000/svg" width="1600" height="3235" viewBox="0 0 1600 3235" font-family="DejaVu Sans, sans-serif"><rect width="1600" height="3235" fill="#f3f6f7"/>')
note(48,48,'GR86   /   REV 2   /   E9.19',17,'#126557',700)
note(1552,48,'ENGINEERING HOLD     /     87 OPEN CONNECTIONS',17,'#9c380a',700,'end')
note(48,101,'Placement review',40,'#132e47',700)
note(48,137,'Both faces use the top-view datum in mm. Teal outlines mark the study area. Orange marks pad 1. Drills are white.',20)
note(48,168,'Courtyards and pads only. Compare the two sides before planning probes, supports and soldering tools.',18)
def panel(i,j,title,x0,y0,w,h):
    x=48+j*768;y=236+i*590;scale=min(732/w,501/h)
    crop='panel'+str(i)+str(j)
    x1=x0+732/scale;y1=y0+501/scale
    def inside(a,b):return x0<=a<=x1 and y0<=b<=y1
    def xy(a,b):return round(x+(a-x0)*scale,2),round(y+(b-y0)*scale,2)
    def box(a,b,c,e):return f'x="{a}" y="{b}" width="{c}" height="{e}"'
    level=5*j
    note(x,y-15,title+'    /    '+('Top' if level==0 else 'Underside'),22,'#173553',700)
    note(x+732,y-15,f'X {x0:g}–{x1:.1f}     Y {y0:g}–{y1:.1f}',15,'#425762',500,'end')
    draw(f'<defs><clipPath id="{crop}"><rect {box(x,y,732,501)}/></clipPath></defs><g clip-path="url(#{crop})"><rect {box(x,y,732,501)} fill="white"/>')
    for xx in range(math.ceil(x0),math.ceil(x1)):
        a,b=xy(xx,y0)
        draw(f'<path d="M{a} {y}v501" stroke="#e8edf1" stroke-width=".8"/>')
    for yy in range(math.ceil(y0),math.ceil(y1)):
        a,b=xy(x0,yy)
        draw(f'<path d="M{x} {b}h732" stroke="#e8edf1" stroke-width=".8"/>')
    def paint(ps,fill,col,width):
        for points in ps:
            if not points or all(p[0]<x0 for p in points)or all(p[0]>x1 for p in points)or all(p[1]<y0 for p in points)or all(p[1]>y1 for p in points):continue
            trace=' '.join('%g,%g'%xy(*pt)for pt in points)
            draw(f'<polygon points="{trace}" fill="{fill}" stroke="{col}" stroke-width="{width}"/>')
    if i==2:
        paint([[(47.7,0),(61.3,0),(61.3,17.4),(47.7,17.4)]],'#fff9df','#d1ac44',1.8)
    for r,v in sorted(d['fp'].items()):
        if v['l']==level:
            paint(v['court'],'none','#008375'if r in active else '#a7b4be',2 if r in active else 1)
    for p in d['p']:
        if level not in p['l'] or not p['num']:continue
        paint(p['poly'],'#dd7026'if p['num']=='1' else '#9fc4cc' if p['ref']in active else '#d5dfe5','#fff',.5)
    for p in d['p']+d['v']:
        if not inside(*p['xy']):continue
        a,b=xy(*p['xy'])
        if 'd'in p:w0=h0=p['d']
        else:
            w0,h0=p['drill']
            if p['ang']%180==90:w0,h0=h0,w0
        if w0>0:draw(f'<rect {box(round(a-scale*w0/2,2),round(b-scale*h0/2,2),round(scale*w0,2),round(scale*h0,2))} rx="{min(w0,h0)*scale/2:.2f}" fill="white" stroke="#607582" stroke-width=".8"/>')
    for r,v in sorted(d['fp'].items()):
        if v['l']!=level or not inside(*v['xy']):continue
        a,b=xy(*v['xy']);size=15 if r in active else 12
        note(a,b+4,r,size,'#153348'if r in active else '#526372',700,'middle','stroke="#ffffff" stroke-width="3" paint-order="stroke"')
    draw('</g>')
for i,fields in enumerate([('01   Converter',39,17.6,33,22.5),('02   Logic regulator',18,5.5,32.8,22.4),('03   GNSS backup',24,-10.4,30,18),('04   Module and local bypass',66,-6,34,23),('05   Card supply',70,59,24,16)]):
    for j in [0,1]:panel(i,j,*fields)
note(48,3193,'1 mm grid    /    Gold outline shows the GNSS clean-ground area. Check the native board for tracks, zones, edge cuts and keepouts.',17)
draw('</svg>')
out=E/'checks/placement-HOLD.svg'
s='\n'.join(doc)+'\n'
if sys.argv[2:]==['--write']:out.write_text(s)
else:assert out.read_text()==s
