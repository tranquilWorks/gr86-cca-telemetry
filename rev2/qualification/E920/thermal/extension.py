"""Screen optional insulated bosses against native surfaces and thermal limits."""
import sys,json,tempfile
from pathlib import Path
from itertools import product
import shapely as sh
from shapely.geometry import Point,box
import artwork,grid,chassis,lid
from common import HERE,require,read,compare

# Front and rear contacts are independent only geometrically. All
# interfaces share one sink and have its simultaneous temperature rise.
# Order allows the smaller interventions to be tested independently.
EXTRA=(
 ('U121','B.Cu',46.,28.5,2.,10.),
 ('F101','B.Cu',3.,29.5,6.,6.),
 ('C407','F.Cu',35.5,-4.,4.,4.),
 ('U121','F.Cu',46.5,30.5,5.,6.),
 ('U201','B.Cu',65.,31.,2.,2.),
 ('U151','F.Cu',27.5,1.5,10.,2.),
)


def more(b,base):
    outline=grid.stackup()
    occupied={s:chassis.obstacles(b,s)for s in (0,5)}
    for p in base:
        require(p['face']=='B.Cu','base face')
        x=p['x_mm'];y=p['y_mm']
        occupied[5]=occupied[5].union(box(x,y,x+p['width_mm'],y+p['height_mm']).buffer(.25))
    for i,(near,face,x,y,w,h)in enumerate(EXTRA,1):
        side={'B.Cu':5,'F.Cu':0}[face]
        patch=box(x,y,x+w,y+h)
        gap=patch.distance(occupied[side])
        border=patch.distance(outline.boundary)
        require(outline.contains(patch)and border>=2 and gap>=.75,'optional contact clearance')
        opposite=[k for k,v in sorted(b['fp'].items())if v['l']!=side and v['court']
                   and grid.foil.shape(v['court']).intersects(patch)]
        via=[q['n'] for q in b['v']if patch.intersects(Point(q['xy']).buffer(q['w']/2+.1))]
        occupied[side]=occupied[side].union(patch.buffer(.25))
        yield dict(position=i,near=near,x_mm=x,y_mm=y,width_mm=w,height_mm=h,face=face,
             clearance_mm=gap,edge_mm=border,area_mm2=w*h,vias=len(via),
             via_nets=' '.join(sorted(set(via))),opposite=' '.join(opposite),status='HOLD')


def settings(pilot=False):
    if pilot:
        for extra in (2,4,6):
            yield extra,10.,3000.,2.
        return
    for extra,film,interface in product((2,3,4,6),(5.,10.,20.),(3000.,5000.)):
        yield extra,film,interface,2. if interface==3000. else 1.
    for film in (5.,10.,20.):
        yield 6,film,1500.,3.


def instrument(b,base,add,pilot=False):
    with tempfile.TemporaryDirectory()as temp:
        m=grid.foil_map(b,.5)
        solver=grid.compile_solver(Path(temp))
        for count,h,g,r in settings(pilot):
            model={}
            layout=base+add[:count]
            require(not list(chassis.assess(solver,b,m,layout,h,g,r,[],[],model)),'extra matrix')
            data=list(lid.cases(model,h,g,r))
            require(len(data)==784,'thermal perturbations')
            for ru,rd in product((35.,100.),(35.,50.,75.,100.,150.,250.,500.)):
                subset=[q for q in data if q['U_K_W']==ru and q['D_K_W']==rd]
                strong=[q for q in subset if q['voltage_V']==1.15]
                require(len(strong)==14 and len(subset)==56,'split coverage')
                low=min(strong,key=lambda q:q['spare_K'])
                included=sum(r['area_mm2']for r in layout)
                maxplate=max(q['plate_C']for q in strong)
                power=sum(model['power']['screen'].values())
                row=dict(extra=count,spots=len(layout),mm2=included,film=h,contact_W_m2K=g,plate_K_W=r,
                    can_K_W=ru,rectifier_K_W=rd,passing=sum(r['conditional']for r in subset),all_rows=len(subset),
                    passing_hot=sum(r['conditional']for r in strong),hot_rows=len(strong),
                    U121_K_W=min(q['U121_spare_K_W']for q in strong),
                    D1111_junction_K=min(q['D_junction_spare_K']for q in strong),
                    U201_C=max(q['U_pad_C']for q in strong),
                    D1111_lead_C=max(q['D_lead_C']for q in strong),
                    F1101_C=max(q['fuse_pad_C']for q in strong),max_sink_C=maxplate,
                    max_sink_W=(maxplate-60.)/r,screen_W=power,area_at_same_film_cm2=1.e4/(h*r),
                    worst_profile=low['profile'],worst_cathode_share=low['cathode_fraction'],
                    governing=low['lowest'],spare_K=low['spare_K'],
                    reciprocity=max(q['reciprocity']for q in subset),decision='HOLD')
                if ru==35. and rd==50.:print(count,h,g,r,*[round(row[k],5)for k in
                    ('passing_hot','U121_K_W','spare_K','U201_C','D1111_lead_C','max_sink_W')],flush=True)
                yield row


def main(board,update,pilot):
    artwork.toolcheck()
    b=json.loads(board.read_bytes())
    require(artwork.signature(b)==read(HERE/'geometry-HOLD.csv')[0]['filled_K9_copper_sha256'],
            'optional contact copper')
    base=list(chassis.placement(b))
    compare('contacts-HOLD.csv',base)
    add=list(more(b,base))
    results=list(instrument(b,base,add,pilot))
    if not pilot:
        compare('extra-contact-HOLD.csv',add,update)
        compare('extra-path-HOLD.csv',results,update)


if __name__=='__main__':main(Path(sys.argv[1]),'--write'in sys.argv,'pilot'in sys.argv)
