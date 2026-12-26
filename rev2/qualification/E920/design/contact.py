"""Invert registration on actual SMT resistor and MLCC copper, mask and print.

This independent bearing calculation specifies a process to ask for. It
does not attribute any placement or print capability to a manufacturer.
"""
import sys
import math
import json
from pathlib import Path
from collections import Counter
from itertools import product
import shapely as sh
from shapely import affinity as aff
from reflow import E,check,authority,objects,flash,group,SPECS

# Extents from the sheets in MOUNTING.md. When only a package family
# is available, test an explicitly marked hypothesis rather than treating
# a generic dimension as a vendor guarantee.
LIMITS={
    # Lmin, Lmax, Wmin, Tmin (minimum inward conductive wrap)
    'CRCW0402':(.95,1.05,.45,.10),
    'CRCW0603':(1.5,1.65,.75,.10),
    'CRCW0805':(1.9,2.2,1.1,.10),
    'CRCW1206':(3.,3.3,1.45,.20),
    'CRCW2512':(6.1,6.5,3.,.40),
    'RNCF0603':(1.45,1.65,.70,.10),
    'RNCF0805':(1.85,2.15,1.10,.20),
    'WSLP0603':(1.266,1.774,.506,.127),
    'WSL1206':(2.946,3.454,1.346,.254),
    'WSL2512':(6.096,6.604,2.926,.508),
    'RN73H1J':(1.4,1.8,.70,.20),
    'TNPU0603':(1.5,1.7,.75,.10),
    'TNPU1206':(3.05,3.35,1.45,.25),
    'TNPW0603':(1.5,1.6,.75,.10),
    'TNPW0805':(1.9,2.1,1.10,.20),
    'TNPW1206':(3.,3.3,1.45,.25),
    'PLTU0805':(.074*25.4,.086*25.4,.045*25.4,.008*25.4),
    'ERA-3V':(1.45,1.75,.70,.10),
    'RT0603':(1.5,1.7,.70,.10),
    'RT0805':(1.9,2.1,1.15,.15),
    'RT1206':(3.,3.2,1.5,.20),
    'KTR03':(1.5,1.7,.70,.10),
    'PTFR0603':(1.4,1.8,.6,.10),
    'MCAST32MSB7226KPNA01':(2.9,3.5,2.3,.30),
}
FAMILY={
    'R06':(1.4,1.8,.6,.1),'R08':(1.8,2.2,1.05,.1),
    'R12':(3.,3.4,1.4,.15),'R25':(6.,6.6,2.9,.2),
    'C06':(1.4,1.8,.6,.2),'C08':(1.8,2.2,1.05,.2),
    'C12':(2.9,3.5,1.4,.25),'C32':(2.9,3.5,2.25,.25)
}
FAMILIES={
    'R06':('RT0603','RMCF0603','RC0603','ERA3','RTT03','PTFR0603','HVCB0603','CPF0603','KTR03'),
    'R08':('RT0805','ERA6','PTFR0805','RN73C2A','AR05'),
    'R12':('RT1206','RC1206','PHPA1206','ESR18'),'R25':('CRM2512',),
    'C06':('CL10','C1608','AC0603'),'C08':('CS2012','GCM219'),
    'C12':('C3216',),'C32':('C3225','CGA6','CL32','GRM32'),
}
# These six are electrolytic or polymer with different terminal geometry.
SEPARATE=('16SVT100M','TCJB476M010R0070','PXTE010M477E040STU')

def dimensions(k,p):
    g=group(k,p)
    if g=='RN73H1J':
        assert LIMITS[g]==SPECS[g][3:]
        return 'sheet',g,LIMITS[g]
    if g:return 'reflow',g,SPECS[g][3:]
    m=p['MPN']
    for tag,d in LIMITS.items():
        if m.startswith(tag):return 'sheet',tag,d
    candidates=[tag for tag,prefix in FAMILIES.items() if m.startswith(prefix)]
    assert len(candidates)==1,(k,m,candidates)
    return 'challenge',candidates[0],FAMILY[candidates[0]]

# One common nominal rectangle within actual mask opening, stencil
# aperture and land. At two degrees each actual terminal point moves
# in x by <=hi/2*(1-cos(angle))+h*sin(angle), where h is the chosen
# terminal half-width. Per-axis displacement is a worst-signed budget
# between the part and EACH layer, including dimensional/edge error.
# Project a 0.075 x 0.100 mm patch. Keep strict > in the threshold.
def budget(area,center,nominal,d,angle=2):
    lo,hi,w,t=d
    length,width=nominal
    at=center-length/2
    end=center+length/2
    assert w>.1 and t>.075
    theta=math.radians(angle)
    h=.05
    dx=hi/2*(1-math.cos(theta))+h*math.sin(theta)
    dy=hi/2*math.sin(theta)
    # A pair of axis-aligned rectangles enclosing a terminal plate and
    # an eroded aperture always share >=l if each interval is >=l and
    # its right end extends >=l beyond the opposite left end. Solve
    # these conditions exactly at both length limits. Use a lower bound
    # for the inscribed height and try a range of corner setbacks.
    best=(-1.,)
    for inset in (i*.0025+.001 for i in range(41)):
        left=at+inset
        right=end-inset
        vertices=sh.MultiLineString([[(x,-width),(x,width)]for x in (left,right)])
        hits=area.intersection(vertices)
        if not hasattr(hits,'geoms') or len(hits.geoms)!=2:continue
        y=min(min(-s.bounds[1],s.bounds[3])for s in hits.geoms)-.001
        if y<=h or not area.covers(sh.box(left,-y,right,y)):continue
        xlim=min(lo/2-left-.075,right-hi/2+t-.075,(right-left-.075)/2)-dx
        ylim=y-h-dy
        best=max(best,(min(xlim,ylim),xlim,ylim,inset,y))
    assert len(best)==5
    return best

def sweep(region,d,delta):
    """Independently clip complete rotated lower terminals at the corners.
    Take each extrinsic shift on the combined register with no self-centering.
    Bounding extent below 75 um precludes even one qualifying axial chord.
    """
    lo,hi,w,t=d
    area=1.e6
    axis=1.e6
    for size,dx,dy,theta in product((lo,hi),(-delta,delta),(-delta,delta),(-2,2)):
        # Inverse transform the Gerber to the component's own axes.
        rotated=aff.rotate(aff.translate(region,-dx,-dy),-theta,origin=(0,0))
        terminal=sh.box(size/2-t,-w/2,size/2,w/2)
        patch=rotated.intersection(terminal)
        area=min(area,patch.area)
        axis=min(axis,patch.bounds[2]-patch.bounds[0] if not patch.is_empty else 0.)
    return area,axis

def main(work,write):
    b,ident=authority(work)
    parts=json.loads((E/'parts.json').read_text())
    plots={l:tuple(objects(work/'readback/films',e+s) for s in 'sp') for l,e in ((0,'t'),(5,'b'))}
    rows=[]
    omitted=[]
    for ref,p in sorted(parts.items()):
        if ref[0] not in 'RC' or p.get('Assembly')!='FACTORY_SMT' or p['dnp']:continue
        if p['MPN'] in SEPARATE:
            omitted.append(ref)
            continue
        code,g,d=dimensions(ref,p)
        f=b['fp'][ref]
        pads=sorted((p for p in b['p']if p['ref']==ref and p['num']),key=lambda p:p['num'])
        assert [p['num'] for p in pads]==['1','2']
        for i,pad in enumerate(pads):
            assert pad['shape'] in (1,4) and pad['l']==[f['l']] and len(pad['poly'])==1
            pos=pad['xy']
            m,ink=(flash(layer,pos) for layer in plots[f['l']])
            c=sh.Polygon(pad['poly'][0])
            region=c.intersection(m).intersection(ink)
            assert region.is_valid and region.covers(sh.Point(pos))
            angle=f['angle']+(180 if not i else 0)
            x,y=f['xy']
            def local(s):
                return aff.rotate(aff.translate(s,-x,-y),angle,origin=(0,0))
            land=local(region)
            center=local(sh.Point(pos))
            assert center.x>0 and abs(center.y)<.002,(ref,center)
            length,width=pad['size']
            l,_,z,_=land.bounds
            bmax,ax,tr,r,h=budget(land,(l+z)/2,(z-l,width),d)
            area=ink.area/(.120*ink.length)
            assert area>=.66
            if code=='reflow':assert bmax>.175
            assert bmax>.100,(ref,bmax)
            a,xmin=sweep(land,d,.100)
            assert a>.075*.100 and xmin>.075
            u,xe=sweep(land,d,.175)
            if bmax>.175:assert u>.075*.100 and xe>.075
            if ref in ('R133','R814','R816'):assert xe<.075
            # Sign matters. Keep all failed challenges in the report.
            rows.append(dict(ref=ref,pin=pad['num'],MPN=p['MPN'],basis=code,model=g,
                Lmin=d[0],Lmax=d[1],Wmin=d[2],wrap_min=d[3],gap=2*center.x-length,
                length=length,width=width,print_ratio_120um=area,inset=r,height=h*2,
                axial_limit=ax,transverse_limit=tr,combined_limit=bmax,
                margin_100um=bmax-.1,margin_125um=bmax-.125,margin_175um=bmax-.175,
                min_area_at_100um_mm2=a,min_extent_at_100um_mm=xmin,
                min_area_at_175um_mm2=u,min_extent_at_175um_mm=xe,status='HOLD'))
    assert len(rows)==686 and len(omitted)==6
    for col in ('combined_limit','axial_limit','transverse_limit','print_ratio_120um'):
        v=min(rows,key=lambda r:r[col])
        print('Bearing',col,v['ref'],v[col])
    counts={key:sum(r[key]<=0 for r in rows)for key in ('margin_100um','margin_125um','margin_175um')}
    assert counts['margin_100um']==0 and counts['margin_175um']>0 and counts['margin_125um']>0
    print('Requests',counts)
    check('contact-HOLD.csv',rows,write)
    check('contact-HOLD.json',dict(**ident,electrolytic_separate=omitted,basis=Counter(r['basis']for r in rows),
         minimum_patch_mm=[.075,.100],maximum_yaw_deg=2,corners=32*len(rows),at_or_below_control=counts,manufacturing='HOLD'),write)

if __name__=='__main__':
    assert __debug__ and sys.argv[2:] in ([],['--write'])
    main(Path(sys.argv[1]).resolve(),len(sys.argv)==3)
