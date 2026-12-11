"""Check via-in-land contacts against plotting apertures and plated drill hits from a reopened KiCad 9 board."""
import argparse,csv,hashlib,json,re
from pathlib import Path
from shapely import LineString,MultiPoint,Point,Polygon,STRtree,box,make_valid,union_all
from shapely.affinity import translate,rotate

def film(p,kind):
    s=p.read_text()
    if '%FSLAX46Y46*%' not in s or '%MOMM*%' not in s or '%LPC*%' in s:raise ValueError('unsupported Gerber coordinates or polarity')
    if kind=='mask':
        regions=re.findall(r'(?ms)^G36\*\n(.*?)^G37\*',s);shapes=[]
        for region in regions:
            if region.count('D02*')!=1 or re.search(r'G0[23]\*',region):raise ValueError('complex mask contour')
            points=re.findall(r'X(-?\d+)Y(-?\d+)D0[12]\*',region)
            if len(points)!=region.count('D01*')+1:raise ValueError('unhandled mask drawing')
            shapes.append(make_valid(Polygon([(int(x)*1e-6,int(y)*1e-6) for x,y in points])))
        assert len(shapes)==s.count('G36*') and 'D03*' not in s
        return shapes,[]
    macros={}
    for name,params in re.findall(r'(?m)^%AM(FreePoly\d+)\*\n4,1,([^\n]+?)\*%',s):
        count,*args=params.split(',');assert args.pop()=='$1';vals=list(map(float,args));assert len(vals)==(int(count)+1)*2
        macros[name]=Polygon(list(zip(vals[::2],vals[1::2])))
    apertures={}
    for number,name,args in re.findall(r'^%ADD(\d+)(\w+),([^*]+)\*%',s,re.M):
        v=list(map(float,args.split('X')))
        if name=='RoundRect':
            assert len(v)==10 and v[-1]==0
            shape=MultiPoint(list(zip(v[1:9:2],v[2:9:2]))).convex_hull.buffer(v[0],quad_segs=48)
        elif name=='R':shape=box(-v[0]/2,-v[1]/2,v[0]/2,v[1]/2)
        elif name=='O':
            radius=min(v)/2;a=v[0]/2-radius;b=v[1]/2-radius
            shape=LineString([(-a,-b),(a,b)]).buffer(radius,quad_segs=48)
        elif name in macros:shape=rotate(macros[name],v[0],origin=(0,0))
        else:raise ValueError(name)
        apertures[int(number)]=shape
    current=ref=None;shapes=[];names=[]
    for line in s.splitlines():
        if m:=re.fullmatch(r'D(\d+)\*',line):current=int(m[1])
        if m:=re.fullmatch(r'%TO.C,([^*]+)\*%',line):ref=m[1]
        if line=='%TD*%':ref=None
        if m:=re.fullmatch(r'X(-?\d+)Y(-?\d+)D03\*',line):
            if current not in apertures:raise ValueError(current)
            shapes.append(translate(apertures[current],int(m[1])*1e-6,int(m[2])*1e-6));names.append(ref)
    assert len(shapes)==s.count('D03*') and 'D01*' not in s and 'G36*' not in s
    return shapes,names

def test(photos,contacts,out):
    out.mkdir(parents=True,exist_ok=True);report={};all_rows=[]
    with contacts.open() as f:rows=list(csv.DictReader(f))
    drill,=photos.glob('*-PTH.drl');src=drill.read_text();assert 'METRIC' in src and 'absolute / metric / decimal' in src
    holes=[];sizes={int(k):float(v) for k,v in re.findall(r'^T(\d+)C([\d.]+)$',src,re.M)}
    for line in src.splitlines():
        if m:=re.fullmatch(r'T(\d+)',line):tool=int(m[1])
        if m:=re.fullmatch(r'X(-?[\d.]+)Y(-?[\d.]+)',line):holes.append((float(m[1]),float(m[2]),sizes[tool]))
    for layer,side in [('F.Cu','F'),('B.Cu','B')]:
        mask,=photos.glob('*-'+side+'_Mask.*');paste,=photos.glob('*-'+side+'_Paste.*')
        masksh,_=film(mask,'mask');stencil,names=film(paste,'paste');mt,pt=STRtree(masksh),STRtree(stencil)
        for r in rows:
            if r['layer']!=layer:continue
            xx,yy,dia=float(r['x_mm']),-float(r['y_mm']),float(r['drill_mm'])
            x,y,diam=next(i for i in holes if abs(i[0]-xx)<=.00051 and abs(i[1]-yy)<=.00051 and abs(i[2]-dia)<.00001)
            disc=Point(x,y).buffer(diam/2,quad_segs=60);m=union_all([masksh[i] for i in mt.query(disc)])
            own=r['pin'].split('.')[0];pads=[stencil[i] for i in pt.query(disc) if names[i]==own];land=union_all(pads)
            intersection=disc.intersection(land).area
            all_rows.append(dict(pin=r['pin'],layer=layer,via_uuid=r['uuid'],drill_x_mm=x,drill_y_mm=-y,diameter_mm=diam,
                paste_over_drill_mm2=round(intersection,7),drill_under_own_paste_pct=round(intersection/disc.area*100,3),
                drill_exposed_by_mask_pct=round(disc.intersection(m).area/disc.area*100,3)))
        report[side]=dict(mask_contours=len(masksh),paste_flashes=len(stencil),mask_sha256=hashlib.sha256(mask.read_bytes()).hexdigest(),
                          paste_sha256=hashlib.sha256(paste.read_bytes()).hexdigest())
    assert len(all_rows)==len(rows)
    with (out/'drill-and-stencil.csv').open('w') as f:
        w=csv.DictWriter(f,fieldnames=list(all_rows[0]),lineterminator='\n');w.writeheader();w.writerows(all_rows)
    report.update(plated_file=drill.name,drill_sha256=hashlib.sha256(drill.read_bytes()).hexdigest(),land_contacts=len(rows),
                  direct_stencil_contacts=sum(q['paste_over_drill_mm2']>0 for q in all_rows),distinct_bores=len({q['via_uuid'] for q in all_rows}))
    (out/'plot-check.json').write_text(json.dumps(report,indent=2)+'\n')
    print(report)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('photos','contacts','out'):p.add_argument(n,type=Path)
    test(**vars(p.parse_args()))
