"""Re-evaluate the passive plate with guarded sheet contact footprints."""
import math
from pathlib import Path
import sys
import tempfile
import numpy as np
import shapely as sh
from shapely.geometry import Point
from stand import require,inputs,read,write,name,T
from press import COLUMNS,STACK
from film import substrate,plots,square,grid,artwork
import chassis
import transfer
import extension
import lid


def solid(b,directory):
    # Delete every silk-ink polygon and drilled core even if tented.
    # Enlarging a core radially by 25 um keeps the drill allowance.
    bores=sh.union_all([Point(v['xy']).buffer(.5*v['d']+.025,quad_segs=64)for v in b['v']])
    for face in ('F','B'):
        _,mask,silk=plots(directory,face)
        yield face,sh.union_all([bores,mask,silk])


def cells(m,x,y,w,d):
    h=m['pitch']
    return ((np.abs(m['x']-x)<.5*(w+h))[None,:] &
            (np.abs(m['y']-y)<.5*(d+h))[:,None])


def panels(m,void,mode,active):
    h=m['pitch']
    # Use a rectangular stock sheet. Clip both the footprint and the
    # 0.50 mm cell against every ineligible polygon in the local plot.
    for r in read(name('sheet')):
        if r['site'] not in active:continue
        face=r['face']
        x,y,w,d,u,v=(float(r[k])for k in ('x','y','sheet_w','sheet_h','wall_max_w','wall_max_h'))
        allowed=cells(m,x,y,u+.45,v+.45)
        w-=.05
        d-=.05
        if mode=='guaranteed':
            w-=.45
            d-=.45
        elif mode!='centered':
            signs={'nw':(-1,-1),'se':(1,1),'sw':(-1,1),'ne':(1,-1)}
            dx,dy=signs[mode]
            x+=dx*.225
            y+=dy*.225
        select=cells(m,x,y,w,d)
        require(not np.any(select & ~allowed),'pocket bounds')
        j,i=np.nonzero(select)
        px=m['x'][i]
        py=m['y'][j]
        stock=square(x,y,w,d).difference(void[face])
        shapes=sh.box(px-h/2.,py-h/2.,px+h/2.,py+h/2.)
        area=sh.area(sh.intersection(shapes,stock))
        require(abs(float(np.sum(area))-stock.area)<1.e-7,'clipped contact conservation')
        # In addition scale by local surviving board occupancy. The
        # hole loss deliberately receives no restored sidewall credit.
        live=m['active'][select]
        g=(area*m['area'][select])[live]
        require(0.<g.sum()<=w*d+1.e-7,r['site'])
        yield dict(site=r['site'],face=face,poly=(w,d),allowed=allowed,ids=(j[live],i[live]),
                   area=g,actual=stock.area)


def remove_convection(m,ix,layout):
    # Suppress cooling on every cell touched by any pocket, by the
    # footprint rectangles of both loaded packages or by the seats.
    covered=np.zeros(int(ix.max())+1,dtype=bool)
    def block(face,selection):
        ids=ix[0 if face=='F' else 5][selection]
        covered[ids[ids>=0]]=True
    for piece in layout:block(piece['face'],piece['allowed'])
    for r in read(name('supports')):
        block(r['side'],cells(m,float(r['x']),float(r['y']),5.35,5.35))
    block('F',cells(m,81.504766,23.,26.5,19.))
    block('F',cells(m,-9.95,43.45,8.,7.))
    return covered


def patch_contact(m,ix,mesh,layout,specific,plate):
    sink=int(ix.max())+1
    covered=remove_convection(m,ix,layout)
    retain=(mesh['b']!=-1)|(~covered[mesh['a']])
    require(int((~retain).sum())==int(covered.sum()),'convection removal')
    links=[]
    for piece in layout:
        ids=ix[0 if piece['face']=='F' else 5][piece['ids']]
        hot=piece['area']>0.
        g=piece['area'][hot]/specific
        item=np.empty(len(g),dtype=grid.foil.EDGE)
        item['a']=ids[hot]
        item['b']=sink
        item['g']=g
        links.append(item)
        require(covered[item['a']].all() and np.all(item['g']>0.),'thermal overlap')
    all_pins=np.concatenate([a['a']for a in links])
    require(len(set(all_pins))==len(all_pins),'guarded contacts collide')
    join=np.array([(sink,-1,1./plate)],dtype=grid.foil.EDGE)
    return np.concatenate([mesh[retain],*links,join]),sum(a['g'].sum()for a in links)


def respond(solver,b,m,layout,film,interface,r):
    model={}
    require(not list(chassis.assess(solver,b,m,layout,film,interface,r,[],[],model)),
            'basis solve')
    return model


def paths(model,r,film):
    rows=list(lid.cases(transfer.adjust(model,r),film,0.,r))
    require(len(rows)==784,'two-port count')
    for u,d in ((35.,35.),(35.,50.),(35.,75.),(35.,100.),(100.,500.)):
        hot=[q for q in rows if q['U_K_W']==u and q['D_K_W']==d and q['voltage_V']==1.15]
        require(len(hot)==14,'thermal ensemble')
        least=min(hot,key=lambda t:t['spare_K'])
        ulimit=min(t['U121_spare_K_W']for t in hot)
        jlimit=min(t['D_junction_spare_K']for t in hot)
        s=min(t['conservative_path']for t in hot)
        top=max(q['plate_C']for q in hot)
        case=(top-60.)/r
        require(case<sum(model['power']['screen'].values()),'plate energy')
        yield dict(plate_K_W=r,U_K_W=u,D_K_W=d,runs=len(hot),
            within=sum(q['conditional']for q in hot),hot=least['lowest'],
            least_spare_K=least['spare_K'],U121_spare_K_W=ulimit,
            D1111_junction_spare_K=jlimit,transfer_le_source=bool(s),
            case_C=top,case_W=case,U201_land_C=max(t['U_pad_C']for t in hot),
            D1111_lead_C=max(t['D_lead_C']for t in hot),F1101_land_C=max(t['fuse_pad_C']for t in hot),
            compatible=all(q['conditional']for q in hot),status='HOLD')


def reference(solver,b,m):
    base=list(chassis.placement(b))
    extra=list(extension.more(b,base))
    model=respond(solver,b,m,base+extra[:4],10.,2500.,transfer.BASE)
    checks=[r for r in read(T/'transfer-HOLD.csv')
            if float(r['interface'])==2500. and int(r['extra'])==4]
    require(len(checks)==30,'transfer checks')
    for r in transfer.RESISTANCE:
        for trial in paths(model,r,10.):
            check,=[q for q in checks if float(q['plate_K_W'])==r and
                float(q['U_can_K_W'])==trial['U_K_W']and float(q['D_case_K_W'])==trial['D_K_W']]
            delta=max(abs(trial[k]-float(check[k]))for k in
                      ('case_C','U121_spare_K_W','least_spare_K'))
            require(delta<.000001 and trial['within']==int(check['conditional']),'transfer replay')
            yield dict(**trial,matches_previous=True)


def run(native,directory,destination):
    inputs()
    b=substrate(native)
    void=dict(solid(b,directory))
    footprints=[]
    outputs=[]
    direct=[]
    with tempfile.TemporaryDirectory()as temp:
        solver=grid.compile_solver(Path(temp))
        m=grid.foil_map(b,.5)
        write(destination,'contact-replay',reference(solver,b,m))
        original=chassis.contact
        # Reuse the same six right-hand sides with a local replacement
        # boundary in this process. Neither source tree is edited.
        chassis.contact=patch_contact
        try:
            for mode in ('centered','nw','ne','sw','se','guaranteed'):
                full=list(panels(m,void,mode,COLUMNS))
                require(len(full)==8,mode)
                for p in full:
                    w,h=p['poly']
                    footprints.append(dict(mode=mode,site=p['site'],side=p['face'],width=w,height=h,
                        actual_mm2=p['actual'],active_mm2=float(p['area'].sum()),
                        air_removed_on_face_mm2=float(p['allowed'].sum())*.25,status='HOLD'))
                choices=[(10.,0.,'all')]
                if mode in ('centered','guaranteed'):
                    choices+=[(10.,50.,'all'),(10.,125.,'all'),(10.,0.,'rear'),
                             (5.,0.,'all'),(20.,0.,'all'),(35.,0.,'all')]
                for film,extra,side in choices:
                    layout=[p for p in full if side=='all' or p['face']=='B']
                    specific=STACK+extra
                    model=respond(solver,b,m,layout,film,specific,transfer.BASE)
                    meta=dict(mode=mode,contacts=side,film_W_m2K=film,specific_K_mm2_W=specific)
                    if film==10. and side=='all' and extra==0.:
                        replay=respond(solver,b,m,layout,film,specific,1.)
                        error=float(np.max(abs(replay['temps']-transfer.adjust(model,1.)['temps'])))
                        require(error<1.e-6,'finite shell reference')
                        direct.append(dict(**meta,plate_K_W=1.,direct_error_K=error,status='HOLD'))
                    for r in transfer.RESISTANCE:
                        for q in paths(model,r,film):
                            outputs.append(dict(**meta,**q))
                            if r==1. and q['U_K_W']==35. and q['D_K_W']==50.:
                                print(mode,side,film,extra,q['within'],q['hot'],q['least_spare_K'],flush=True)
        finally:chassis.contact=original
    write(destination,'thermal-contacts',footprints)
    write(destination,'coupling',outputs)
    write(destination,'direct',direct)


if __name__=='__main__':run(*map(Path,sys.argv[1:]))
