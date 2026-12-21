"""Dimensioned review overlay, shell exclusion and electric field sensitivities."""
from pathlib import Path
from html import escape
import sys
import math
import shapely as sh
from shapely.geometry import Point,box
from stand import require,name,read,write,inputs,sites
import film
import spread
import press

RADIO=box(88.254766,-1.,109.254766,47.)
SKY=box(47.7,0.,61.3,17.4)
GNSS=box(44.,-20.,68.,19.)
TARGETS={
    'D1111':(-24.,54.),'U201':(93.,42.),'A3':(48.,-7.),'A4':(44.,51.),
    'P1':(-15.,51.),'P2':(52.,13.),'P3':(81.,35.),'P4':(15.,-6.),
    'A1':(41.,51.),'A2':(-10.,24.),
}


def options(side):
    for r in read(name('sheet')):
        if r['site']not in press.COLUMNS or r['face']!=side:continue
        yield r['site'],*[float(r[k])for k in ('x','y','sheet_w','sheet_h','pocket_w','pocket_h')],.225
    if side=='F':
        for r in read(name('bodies')):
            if r['selected']!='True':continue
            yield r['site'],*[float(r[k])for k in ('x','y','active_width','active_height')],\
                 float(r['outer_width'])-.25,float(r['outer_height'])-.25,float(r['allowed_origin_error'])


def gap_report():
    for side in spread.VIEWS:
        surface=spread.outline(side)
        objects=[('plate',surface,.50)]
        for key,x,y,w,h,cw,ch,error in options(side):
            housing=film.square(x,y,cw+.25,ch+.25)
            objects.append((key,housing,error))
        for key,g,error in objects:
            # Exact square offset of this rectilinear plan via mitred
            # joins. Rotation must already fit within the stated budget.
            require(all(abs(a-c)<1.e-8 or abs(b-d)<1.e-8 for poly in sh.get_parts(g)
                for line in (poly.exterior,*poly.interiors)
                for (a,b),(c,d)in zip(line.coords,list(line.coords)[1:])),key)
            swept=g.buffer(error,join_style='mitre')
            guards=[]
            for item in read(name('supports')):
                if item['side']!=side:continue
                guards.append(Point(float(item['x']),float(item['y'])).distance(swept)-2.675)
            margin=swept.distance(RADIO)-15.
            path=swept.distance(GNSS)
            frame=min(guards)
            yield dict(site=key,side=side,shift_mm=error,wireless_reserve_mm=margin,
                sky_clearance_mm=swept.distance(SKY),keepout_clearance_mm=path,
                mount_radial_mm=frame,possible=min(margin,path,frame)>.0,status='HOLD')


def area_report(native,directory):
    for face,_,metal,mask,silk in film.layers(native,directory):
        p=spread.outline(face)
        for move in (0.,.50,1.0):
            frame=p.buffer(move,join_style='mitre')
            for net,x in sorted(metal.items()):
                shape=x.intersection(frame)
                area=shape.area
                if area<1.e-9:continue
                # Treat the entire projection as an air-filled parallel
                # plate. Package metal, wiring and fringe fields are other
                # terms. Do not double-count this as a guarantee.
                k=.0088541878128*area
                yield dict(side=face,metal=net,enlargement_mm=move,area_mm2=area,
                    unmasked_mm2=shape.intersection(mask).area,pF_at10mm=k/10.,
                    pF_at7p5mm=k/7.5,pF_at2mm=k/2.,mA_at1V_ns_min_gap=k/2.,status='HOLD')


def overview(b,dest):
    z=[]
    f=z.append
    f('<svg xmlns="http://www.w3.org/2000/svg" width="1600" height="1140" viewBox="0 0 1600 1140">')
    f('<title>GR86 E9.20 removable case contact locations</title>')
    f('<desc>Both views use native top-view coordinates. Contact locations and swept envelopes for review. Not fabrication artwork.</desc>')
    f('<rect width="1600" height="1140" fill="#f6f7f8"/>')
    def txt(x,y,value,size=18,color='#102e40',align='start',bold=False):
        weight='700' if bold else '400'
        f(f'<text x="{x:g}" y="{y:g}" fill="{color}" text-anchor="{align}" font-family="DejaVu Sans, sans-serif" font-size="{size}" font-weight="{weight}">{escape(value)}</text>')
    def boxat(x,y,w,h,fill,stroke='none',corner=0):
        f(f'<rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" rx="{corner}" fill="{fill}" stroke="{stroke}"/>')
    def line(x,y,a,c,color,width=1.):
        f(f'<path fill="none" stroke="{color}" stroke-width="{width}" d="M{x:.2f},{y:.2f} L{a:.2f},{c:.2f}"/>')
    f('<rect width="1600" height="120" fill="#102e40"/>')
    txt(44,40,'GR86 TELEMETRY     /     REV 2     /     E9.20',16,'#b6d8df',bold=True)
    txt(44,88,'Removable case contacts',38,'#ffffff',bold=True)
    txt(1550,51,'BOTH LOTS ON HOLD',22,'#ffd17a','end',True)
    txt(1550,84,'Concept review only',18,'#ffffff','end')
    for j,side in enumerate(('F','B')):
        x0=36.+j*780.
        boxat(x0,140.,748.,627.,'#ffffff','#d6e0e5',8)
        txt(x0+23.,177.,'Front contacts'if side=='F'else'Rear contacts seen through board',22,bold=True)
        origin=(x0+153.,260.)
        factor=5.06
        def xy(x,y):return origin[0]+factor*x,origin[1]+factor*y
        def path(g,c,stroke,width,alpha=1.):
            if g.is_empty:return
            d=[]
            for p in sh.get_parts(g):
                if p.geom_type!='Polygon':continue
                for ring in (p.exterior,*p.interiors):
                    d.append('M'+'L'.join('%.2f,%.2f'%xy(x,y)for x,y in ring.coords)+'Z')
            f(f'<path d="{"".join(d)}" fill="{c}" stroke="{stroke}" stroke-width="{width}" fill-rule="evenodd" opacity="{alpha}"/>')
        for i in range(-20,111,10):
            x,y=xy(i,-11.)
            line(x,y,x,xy(i,90.)[1],'#eef2f3')
            if i%20==0:txt(x,201.,str(i),12,'#405763','middle')
        for i in range(-10,91,10):
            x,y=xy(-25,i)
            line(x,y,xy(110.,i)[0],y,'#eef2f3')
            if i%20==0:txt(x-5.,y+4.,str(i),12,'#405763','end')
        path(film.grid.stackup(),'#edf2f3','#192f38',1.7)
        for k,p in sorted(b['fp'].items()):
            if p['l']!=(0 if side=='F'else 5) or k.startswith('MH'):continue
            if k=='U201':continue
            a=film.shape(p['court'])
            path(a,'#f9fbfb','#a2b0b5',.55)
        path(GNSS.intersection(box(40.,-10.,110.,55.)),'#f5dcaa','#956c21',.6,.8)
        path(RADIO,'#f5dcaa','#956c21',.6,.8)
        if side=='F':path(film.square(81.504766,23.,25.5,18.),'none','#835c29',1.2)
        txt(*xy(56.,10.),'GNSS',14,'#754611','middle',True)
        txt(*xy(99.,20.),'RF',14,'#754611','middle',True)
        path(spread.outline(side),'#a7cce1','#245b79',1.4,.73)
        path(spread.outside('local',side),'#337482','#194751',.7,.72)
        for item in read(name('supports')):
            if item['side']!=side:continue
            x,y=xy(float(item['x']),float(item['y']))
            f(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{factor*2.55:.2f}" stroke="#203e50" stroke-width="2" fill="#ffffff"/>')
            f(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{factor*2.2:.2f}" stroke="#203e50" stroke-width="0.8" fill="none"/>')
        for site,x,y,w,h,cw,ch,error in options(side):
            path(film.square(x,y,cw+.25,ch+.25,error),'#ffe1d1','#912e0d',1.2)
            path(film.square(x,y,w,h),'#c04614','#972e0a',1.0)
            tx,ty=xy(*TARGETS[site])
            u,v=xy(x,y)
            line(u,v,tx,ty,'#873819',1.5)
            wide=56 if len(site)>2 else 36
            boxat(tx-wide/2,ty-11,wide,22,'#842f13','none',3)
            txt(tx,ty+5,site,14,'#ffffff','middle',True)
        txt(x0+30.,748.,'X right   /   Y down   /   mm',15,'#536c77')
        x,y=x0+590.,742.
        line(x,y,x+10*factor,y,'#112d40',3.)
        line(x,y-4,x,y+4,'#112d40',2.)
        line(x+10*factor,y-4,x+10*factor,y+4,'#112d40',2.)
        txt(x+60.,748.,'10 mm',15,'#536c77')
        for l,(label,pos)in enumerate(zip(('ID','Center X, Y','Sheet W × H','Pocket W × H','XY error'),(22,105,266,439,625),strict=True)):
            txt(x0+pos,856.,label,16,'#355464',bold=True)
        line(x0+18.,867.,x0+724.,867.,'#b4c6cf')
        for n,(site,x,y,w,h,cw,ch,e)in enumerate(options(side)):
            short=lambda v:f'{v:.3f}'.rstrip('0').rstrip('.')
            values=[site,short(x)+', '+short(y),short(w)+' × '+short(h),short(cw)+' × '+short(ch),'±'+short(e)]
            for key,(value,pos)in enumerate(zip(values,(22,105,266,439,625),strict=True)):
                txt(x0+pos,892.+30.*n,value,17,'#842f13'if not key else '#183948',bold=key==0)
    for x,value,color in ((62,'Sheet and swept pocket','#c04614'),(417,'Raised spreader','#8fbbd7'),
          (710,'Outside thermal tabs','#337482'),(1040,'Radio reserves','#f5dcaa'),(1325,'Support bore','#203e50')):
        boxat(x,787,16,16,color)
        txt(x+26,802,value,17)
    line(45,1076,1555,1076,'#bfced5')
    txt(48,1113,'Coordinates are in the board datum. Use the contact and clearance tables for dimensions. Verify package travel and insulation before fit.',17)
    f('</svg>')
    (dest/'layout-HOLD.svg').write_text('\n'.join(z)+'\n')


def run(source,directory,dest):
    inputs()
    b=film.substrate(source)
    write(dest,'exclusions',gap_report())
    write(dest,'frame-field',area_report(b,directory))
    overview(b,dest)


if __name__=='__main__':run(*map(Path,sys.argv[1:]))
