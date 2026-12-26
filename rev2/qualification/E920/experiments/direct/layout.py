"""Read 256 placement, copper keepouts and component courtyards in place."""
from math import hypot
from itertools import product
from xml.etree.ElementTree import parse
import json
import re


def wiring(root):
    nets={n.get('name').split('/')[-1]:set(q.get('ref')+'.'+q.get('pin') for q in n.findall('node'))
          for n in parse(root/'checks/native.xml').findall('.//nets/net')}
    expected={
        'RAW_12V':'F1.3 F101.1 F1101.1',
        'FUSED_12V':'F101.2 D101.2',
        'REV_BLOCKED_12V':'D101.1 Q101.2 D105.1',
        'PROTECTED_12V':'Q101.3 R109.1 U101.7 D103.1',
        'BUCK_FEED':'R109.2 R110.1',
        '5V_VIN':'R110.2 U121.21 R812.1 R133.1 C121.1 C122.1 C123.1 C129.1',
        '+5V':'R128.2 U1401.12 U1401.13 C1402.1 C1408.1 R1408.1 R906.1',
        'SENSOR_REG':'C1404.1 C1405.1 C1406.1 C1407.1 C1409.1 C502.1 U1401.7 U1401.8 U501.1 R1409.1 R531.1',
        'SENSOR_GOOD':'U1402.1 R204.2 R1405.1 U1403.2 U202.3',
        'SENSOR_ENABLE':'R1405.2 R1406.1 C1412.1 U1401.14',
        'DUMP_RELEASE':'U1403.4 R1407.1',
        'SENSOR_DUMP':'Q1401.3 Q1402.1 R1408.2 C1411.1',
        'SENSOR_BLEED':'Q1402.3 R1409.2',
        'OIL_EFUSE_OUT':'U501.15 R507.1',
        'OIL_5V':'R507.2 J701.1 J702.1 J703.1 J704.1 R1218.1 C507.1 R521.1'
    }
    parts=json.loads((root/'parts.json').read_bytes())
    assert parts['U1401']['MPN']=='TPS63070RNMR'
    assert parts['U501']['MPN']=='TPS26600PWPR'
    for name,targets in expected.items():
        assert set(targets.split())<=nets[name],name
        yield dict(net=name,pins=len(nets[name]),checked=' '.join(sorted(targets.split())))


def bbox(points):
    x,y=zip(*points)
    return min(x),min(y),max(x),max(y)


def geometry(raw,places):
    # Tight local search box on the front, with a second surrounding
    # band. Existing rotations are all multiples of 90 degrees here.
    xy={p['ref']:(float(p['x_mm']),float(p['y_mm'])) for p in places if p['face']=='F'}
    boxes={}
    for q in raw.split('\n\t(footprint ')[1:]:
        a=q.split('\n\t)')[0]
        ref=re.search(r'\(property "Reference" "([^"]+)"',a)[1]
        if ref not in xy:continue
        x,y=xy[ref]
        if not (30<x<62 and 55<y<80):continue
        pos=list(map(float,re.search(r'\(at ([^)]*)',a)[1].split()))
        assert abs(x-pos[0])+abs(y-pos[1])<1e-4
        rot=(pos+[0])[2]%360
        assert rot in (0,90,180,270)
        pts=[]
        for item in a.split('\n\t\t(fp_')[1:]:
            if '(layer "F.CrtYd")' not in item:continue
            pts0=[(float(u),float(v)) for u,v in re.findall(r'\((?:start|end|center) ([\d.-]+) ([\d.-]+)\)',item)]
            assert len(pts0)==2
            if item.startswith('circle'):
                (p,q),(r,s)=pts0
                radius=hypot(r-p,s-q)
                pts0=[(p-radius,q-radius),(p+radius,q+radius)]
            else:
                assert item.startswith(('line','rect'))
            for u,v in pts0:
                dx,dy={0:(u,v),90:(v,-u),180:(-u,-v),270:(-v,u)}[rot]
                pts.append((x+dx,y+dy))
        assert pts,ref
        boxes[ref]=bbox(pts)
    assert len(boxes)>=36 and 'U1301' in boxes
    # A bounding rectangle over a copper-only restriction is a conservative
    # screen for our pad and route area. It is not a new mechanical rule.
    zones={}
    for j,item in enumerate(raw.split('(keepout')[1:]):
        intro,polygon=item.split('(polygon',1)
        if '(footprints not_allowed)' not in intro and '(tracks not_allowed)' not in intro:
            continue
        poly=polygon.split('(pts',1)[1].split('\n\t\t\t)')[0]
        pts=[(float(u),float(v)) for u,v in re.findall(r'\(xy ([\d.-]+) ([\d.-]+)\)',poly)]
        zones['keepout-'+str(j)]=bbox(pts)
    assert any(b==(51.,59.45,54.,61.95) for b in zones.values())
    assert any(b==(47.7,0.,61.3,17.4) for b in zones.values())
    u501=next(p for p in places if p["ref"]=="U501" and p["face"]=="B")
    xy["U501"]=float(u501["x_mm"]),float(u501["y_mm"])
    return xy,boxes,zones


def clearance(a,b):
    return max(a[0]-b[2],a[1]-b[3],b[0]-a[2],b[1]-a[3])


def envelope(at,w,h,turn):
    if turn:w,h=h,w
    x,y=at
    return x-w/2-.25,y-h/2-.25,x+w/2+.25,y+h/2+.25


def placement(raw,places,full):
    xy,boxes,zones=geometry(raw,places)
    ux,uy=xy['U1401']
    lx,ly=xy['L1401']
    limit={k:v for k,v in {**boxes,**zones}.items() if k not in ('U1401','L1401')}
    # TI DRC land width 2.8+.6, DGN 4.4+1.4, DDA 5.4+1.55.
    # Magnetics use body-only proxy. Exact lands still required.
    opts=(
        ('LM5165 + TDK',3.4,3.1,6.5,6.2),
        ('LM5165 + WE',3.4,3.1,5.8,5.8),
        ('LM5165 + LP',3.4,3.1,3.9,3.9),
        ('TPS7B8250 DGN',5.8,3.1,0.,0.),
        ('TPS7B4254 DDA',6.95,5.,0.,0.),
    )
    for path,w,h,m,n in opts:
        for urot,lrot in product((False,True),(False,True) if m!=n else (False,)):
            def bounds(x,y):
                return envelope((x,y),w,h,urot)
            def winding(x,y):
                return envelope((x,y),m,n,lrot)
            def assessment(ic,coil):
                costs={k:min(clearance(ic,v),clearance(coil,v) if coil else 100.)
                       for k,v in limit.items()}
                if coil:costs['U-L']=clearance(ic,coil)
                return costs
            ic,coil=bounds(ux,uy),winding(lx,ly) if m else None
            at=assessment(ic,coil)
            # 0.25mm grid within 1.5mm of EACH existing center. Filter
            # primitives separately, then cross for empty proxy sites.
            def options(f,x,y):
                for a,b in product(range(-6,7),repeat=2):
                    dx,dy=a*.25,b*.25
                    t=f(x+dx,y+dy)
                    if min(clearance(t,v) for v in limit.values())>=-1e-8:
                        yield (hypot(dx,dy),dx,dy,t)
            u_opts=list(options(bounds,ux,uy))
            l_opts=list(options(winding,lx,ly)) if m else [(0,0,0,None)]
            ok=[(u[0]+l[0],u[1],u[2],l[1],l[2]) for u,l in product(u_opts,l_opts)
                if not m or clearance(u[3],l[3])>=-1e-8]
            best=min(ok) if ok else ('','','','','')
            if full and ok:
                dx,dy,ex,ey=best[1:]
                assert min(assessment(bounds(ux+dx,uy+dy),winding(lx+ex,ly+ey) if m else None).values())>=-1e-8
            yield dict(scenario=path,quarter_turn_IC=urot,quarter_turn_L=lrot,local_courts=len(boxes),
                hard_keepout_boxes=len(zones),centered_min_mm=min(at.values()),
                centered_U_L_mm=at.get('U-L',''),centered_U1301_mm=at['U1301'],
                centered_obstacles=' '.join(k for k in sorted(at) if at[k]<-1e-8),
                paired_offsets=len(ok),best_total_move_mm=best[0],
                IC_dx=best[1],IC_dy=best[2],L_dx=best[3],L_dy=best[4],
                U121_to_U1401_center_mm=hypot(ux-xy['U121'][0],uy-xy['U121'][1]),
                U501_to_U1401_center_mm=hypot(ux-xy['U501'][0],uy-xy['U501'][1]))
