"""Read actual mask, silk and exposed copper near each proposed support."""
from collections import defaultdict
from itertools import groupby
from pathlib import Path
import math
import json
import sys
import gerbonara
import shapely as sh
from shapely.geometry import Point,box
from shapely.affinity import scale

from stand import E,T,KIT,inputs,sites,write,require,read
sys.path[:0]=[str(T),str(KIT)]
from cam_geometry import object_shape
import artwork
import grid
from foil import shape


def read_plot(path):
    return gerbonara.GerberFile.open(path).objects


def draw(item):
    from gerbonara.graphic_objects import Arc
    if not isinstance(item,Arc):return object_shape(item)
    # A dot made with two strokes whose width equals twice the radius
    # has a degenerate inside arc. Expand the centerline directly.
    primitive,=item.to_primitives()
    start=math.atan2(primitive.y1-primitive.cy,primitive.x1-primitive.cx)
    end=math.atan2(primitive.y2-primitive.cy,primitive.x2-primitive.cx)
    radius=math.hypot(primitive.x1-primitive.cx,primitive.y1-primitive.cy)
    require(abs(radius-math.hypot(primitive.x2-primitive.cx,primitive.y2-primitive.cy))<.000003,
            'noncircular plot arc')
    sign=-1. if primitive.clockwise else 1.
    turn=sign*((sign*(end-start))%(2*math.pi) or 2*math.pi)
    n=max(64,math.ceil(abs(turn)*math.sqrt(radius/.00008)))
    points=[(primitive.cx+radius*math.cos(start+i*turn/n),
             primitive.cy+radius*math.sin(start+i*turn/n)) for i in range(n+1)]
    return sh.LineString(points).buffer(primitive.width/2,quad_segs=64)


def layer(items,by_net=False):
    # Shadows obey native Gerber object order. A clear mask flash on
    # silk subtracts all earlier silk below that aperture.
    result=defaultdict(sh.GeometryCollection)
    for dark,sequence in groupby(items,key=lambda o:o.polarity_dark):
        groups=defaultdict(list)
        for item in sequence:
            geometry=draw(item)
            if geometry.is_empty:continue
            net=''
            if by_net:
                require(dark,'unexpected negative copper')
                attrs=item.attrs if isinstance(item.attrs,dict) else {}
                net=attrs.get('.N',('?',))[0]
            groups[net].append(geometry)
        for key,g in groups.items():
            regions=sh.union_all(g)
            if dark:result[key]=result[key].union(regions)
            else:result[key]=result[key].difference(regions)
    return {k:scale(v,yfact=-1,origin=(0,0))for k,v in result.items()}


def plots(directory,face):
    code='t' if face=='F' else 'b'
    copper,mask,silk=(read_plot(next(directory.glob('*.g'+code+ext)))for ext in ('l','s','o'))
    require(all(o.polarity_dark for o in mask) and
            sum(not o.polarity_dark for o in silk)==len(mask),'mask shadow')
    return layer(copper,True),layer(mask)[''],layer(silk)['']


def square(x,y,w,h,extra=0.):
    return box(x-.5*w-extra,y-.5*h-extra,x+.5*w+extra,y+.5*h+extra)


def substrate(extract):
    geometry=inputs()
    artwork.toolcheck()
    require(gerbonara.__version__=='1.6.3','Gerber tools')
    b=json.loads(extract.read_bytes())
    require(artwork.signature(b)==geometry['filled_K9_copper_sha256'],'K9 extract')
    return b


def nearest(pt,regions):
    d,tag=min((pt.distance(g),n)for n,g in regions.items())
    return tag,d


def layers(b,folder):
    for face,index in [('B',5),('F',0)]:
        copper,mask,silk=plots(folder,face)
        # K9 plots some merged pours without an X2 net attribute.
        # Assign the native names only after validating the entire
        # unassigned Gerber area against the actual physical fill.
        groups=defaultdict(list)
        for z in b['z']:
            if z['l']==index and not z['keep'] and z['fill']:
                groups[z['n']].append(shape(z['fill']))
        regions={n:sh.union_all(gg) for n,gg in groups.items()}
        unlabeled=copper.pop('?')
        delta=unlabeled.symmetric_difference(sh.union_all(list(regions.values()))).area
        require(delta<.000001,'copper regions do not match net attribution')
        for net,r in regions.items():
            copper[net]=r.union(copper.get(net,sh.GeometryCollection()))
        yield face,index,copper,mask,silk


def axis_room(x,y,w,h,keep):
    lo=0.
    hi=8.
    area=square(x,y,w,h)
    require(not area.intersects(keep),'blocked contact')
    # Reduce to the Minkowski distance for axis-aligned growth, including
    # independent X and Y shifts. Include the boundary on the unsafe side.
    for _ in range(32):
        r=(hi+lo)*.5
        if square(x,y,w,h,r).intersects(keep):hi=r
        else:lo=r
    return math.floor(lo*1.e6)*1.e-6


def cavity(x,y,w,h,keep):
    # Allow 0.20 mm center error in each axis, 0.10 nominal collar,
    # 0.025 mm radial manufacturing, 0.075 film + 0.025 angular,
    # and retain independent 0.075 mm clearance. Seek a rectangular
    # pocket including the displacement volume at full compression.
    def all_shapes():
        for dx in range(41):
            for dy in range(41):
                a,b=w+.05*dx,h+.05*dy
                if keep.intersects(square(x,y,a,b,.5)):break
                yield ((a-.05)*(b-.05),min(a-w,b-h),a,b)
    _,_,a,b=max(all_shapes())
    return round(a,3),round(b,3)


def mounts(b,face,court,metal,mask,silk,border):
    for ref,f in sorted(b['fp'].items()):
        if not ref.startswith('MH'):continue
        pad,=[p for p in b['p']if p['ref']==ref]
        require(pad['drill']==[4.4,4.4]and pad['attr']==3 and not pad['n'],'mount')
        x,y=f['xy']
        p=Point(x,y)
        hole=p.buffer(2.25)
        area=mask.difference(hole)
        nearest_part,d=nearest(p,{k:v for k,v in court.items()if k!=ref})
        net,cu=nearest(p,metal)
        yield dict(ref=ref,side=face,x=x,y=y,ID=pad['drill'][0],
            edge_mm=p.distance(border.boundary),court=nearest_part,court_mm=d,
            mask_mm=p.distance(area),silk_mm=p.distance(silk),net=net,copper_mm=cu,status='HOLD')


def barrel_checks(b,face,mask):
    book={(float(r['x_mm']),float(r['y_mm'])):r for r in read(E/'factory/via-drills-HOLD.csv')}
    face_records={(float(r['x']),float(r['y'])):r for r in read(E/'checks/via-requests-HOLD.csv')
                      if r['side']==('Top' if face=='F' else 'Bottom')}
    require(len(book)==68,'via treatment')
    openings=list(sh.get_parts(mask))
    index=sh.STRtree(openings)
    for v in b['v']:
        x,y=v['xy']
        c=Point(x,y)
        m=openings[index.nearest(c)]
        d=c.distance(m)
        bore=d-v['d']*.5
        rim=d-v['w']*.5
        historical=bore<=.251+1.e-9
        assignment=book.get((x,y),{})
        require(historical==((x,y) in face_records),'face inventory')
        if historical:
            r=face_records[x,y]
            require(abs(float(r['drill_mask_mm'])-max(0.,bore))<.00000051 and
                r['net']==v['n']==assignment['net'],'independent opening')
            # Original annulus calculation clips negative bore clearance.
            require(abs(float(r['annulus_mask_mm'])-(max(0.,bore)+.5*(v['d']-v['w'])))<.00000051,
                    'nominal annulus')
        stage=assignment.get('recommended_process','outside previous subset')
        yield dict(x=x,y=y,side=face,net=v['n'],diameter=v['d'],land=v['w'],
                mask_center_mm=d,bore_clear_mm=round(bore,8),land_clear_mm=round(rim,8),
                aperture_mm2=c.buffer(v['d']*.5,quad_segs=64).intersection(m).area,
                nominal_prior=historical,legacy=bool(assignment),stage=stage,status='HOLD')
    require(len(face_records)>0,'missing face records')


def inspect(native,directory,dest):
    b=substrate(native)
    holes=[]
    drills=[]
    plots=[]
    contacts=[]
    lids=[]
    paths=[]
    border=grid.stackup()
    vias=[(v['n'],Point(v['xy']).buffer(v['w']*.5,quad_segs=64))for v in b['v']]
    bores=sh.union_all([Point(v['xy']).buffer(.5*v['d']+.025,quad_segs=64)for v in b['v']])
    for face,index,metal,mask,silk in layers(b,directory):
        drills+=list(barrel_checks(b,face,mask))
        copper=sh.union_all(list(metal.values()))
        require(len(metal)>200 and mask.intersection(copper).area>200.,'orientation and density')
        plots.append(dict(face=face,nets=len(metal),copper_mm2=copper.area,mask_mm2=mask.area,
           silk_mm2=silk.area,exposed_mm2=mask.intersection(copper).area,
           overlap_silk_mm2=silk.intersection(mask).area,ring_clear=sum(not g.intersects(mask)for _,g in vias),
           bore_clear=sum(not Point(v['xy']).buffer(.5*v['d']).intersects(mask) for v in b['v']),
           min_bore_gap_mm=min(Point(v['xy']).distance(mask)-.5*v['d'] for v in b['v']),
           via_count=len(vias),solver='KiCad 9.0.9',status='HOLD'))
        courts={r:shape(f['court'])for r,f in b['fp'].items()
                if f['l']==index or r.startswith(('MH','J'))or r=='F1'}
        holes+=list(mounts(b,face,courts,metal,mask,silk,border))
        obstacles=sh.union_all([*courts.values(),mask,border.boundary])
        rf=sh.union_all([box(68.,-30.,150.,100.),box(44.,-30.,68.,19.)])
        high=set('RAW_12V FUSED_12V DISPLAY_FUSED_RAW DISPLAY_RECTIFIED REV_BLOCKED_12V INPUT_GATE '
                 'INPUT_GATE_DRIVE DISPLAY_GATE DISPLAY_GATE_DRV 5V_SW 3V3_SW'.split())
        hot=sh.union_all([g for n,g in metal.items()if n in high])
        protected=sh.union_all([rf,hot.buffer(.25),obstacles,*[
            shape(z['poly'])for z in b['z']if z['l']==index and z['keep'] and z['poly']]])
        sh.prepare(protected)
        for tag,(part,side,x,y,w,h)in sites().items():
            if face!=side:continue
            pad=square(x,y,w,h)
            nearest_part,d=nearest(pad,{k:v for k,v in courts.items()if k!=tag})
            if tag in ('U201','D1111'):
                # These bosses touch the package, never the bare substrate.
                lids.append(dict(site=tag,x=x,y=y,width=w,height=h,
                    edge_mm=pad.distance(border.boundary),other=nearest_part,court_mm=d,
                    nearest_mask_mm=pad.distance(mask),nominal_part_x=b['fp'][tag]['xy'][0],
                    nominal_part_y=b['fp'][tag]['xy'][1],angle=b['fp'][tag]['angle'],status='HOLD'))
                continue
            room=axis_room(x,y,w,h,protected)
            cw,ch=cavity(x,y,w,h,protected)
            # The minimum die-cut rectangle is guaranteed at any
            # location within ±.225 mm per axis. Material outside its
            # swept union cannot remove contact from that rectangle.
            import press
            aw,ah=press.choose(w,h,min(cw,press.WIDTH.get(tag,cw)),ch)
            projected=square(x,y,aw-.05,ah-.05,.225)
            maxbox=square(x,y,w,h,.225)
            require(maxbox.covers(projected),'projected cut exceeds board footprint')
            covered=[n for n,g in vias if g.intersects(maxbox)]
            contacts.append(dict(site=tag,ref=part,side=side,x=x,y=y,width=w,height=h,mm2=w*h,
                room_axis_mm=room,pocket_width=cw,pocket_height=ch,edge_mm=pad.distance(border.boundary),
                other=nearest_part,court_mm=d,nearest_mask_mm=pad.distance(mask),
                nearest_hot_mm=pad.distance(hot),rf_mm=pad.distance(rf),
                nearest_silk_mm=pad.distance(silk),ink_mm2=pad.intersection(silk).area,
                ink_upper_mm2=maxbox.intersection(silk).area,via_count=len(covered),
                via_nets=' '.join(sorted(set(covered))),bore_upper_mm2=maxbox.intersection(bores).area,
                window_loss_mm2=maxbox.intersection(silk.union(bores)).area,
                minimum_cut_width=aw-.05,minimum_cut_height=ah-.05,
                swept_loss_mm2=projected.intersection(sh.union_all([silk,bores,mask])).area,
                copper_mm2=pad.intersection(copper).area,
                opposite=' '.join(sorted(r for r,f in b['fp'].items()if f['l']!=index and
                              shape(f['court']).intersects(maxbox))),status='HOLD'))
            # Spatial sensitivity only. An enlarged window is not an exact
            # calculation of the fringing field or the chassis potential.
            for margin in (0.,.20,.5,1.):
                g=square(x,y,w,h,margin)
                for net,m in sorted(metal.items()):
                    cut=g.intersection(m)
                    if cut.area<=1.e-10:continue
                    paths.append(dict(site=tag,side=side,net=net,expansion_mm=margin,
                             overlap_mm2=cut.area,aperture_mm2=cut.intersection(mask).area,
                             aperture_class='nearby'if margin else 'nominal',status='HOLD'))
    for key,rows in [('bores',drills),('films',plots),('supports',holes),('board',contacts),('lids',lids),('fields',paths)]:
        write(dest,key,rows)


if __name__=='__main__':inspect(*[Path(t)for t in sys.argv[1:]])
