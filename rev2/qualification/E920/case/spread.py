"""Couple the optional shrouds to the native thermal graph, with no housing credit."""
from pathlib import Path
import math
import subprocess
import struct
import sys
import tempfile

import numpy as np
import shapely as sh
from shapely.geometry import box

from stand import require,read,write,inputs,name
import press
from film import substrate,grid,shape
import coupled
from chassis import profiles,LIMITS,sinks

PITCH=.5
REFERENCE=1.
CONDUCTIVITY=120.
TAB=box(20.,39.,57.,49.)
# Mid-plane proxy, with a two-sided external cold wall connected only
# over two lands on the OUTSIDE of the optional clamshell. As elsewhere,
# this article is a sensitivity, not a fabricated or released part.
VIEWS=('F','B')
SURFACES=(
 # case, t, in plane k, plate bond, gap convection, covered region, exposed film
 ('first',3.,120.,5000.,3.,'sheet',10.),
 ('thin',1.5,120.,5000.,3.,'sheet',10.),
 ('thick',6.,120.,5000.,3.,'sheet',10.),
 ('conductive',6.,166.,5000.,3.,'sheet',10.),
 ('hot',6.,120.,5000.,3.,'sheet',5.),
 ('vent',6.,120.,5000.,10.,'air',10.),
 ('trapped',6.,120.,5000.,0.,'off',10.),
 ('bridge',6.,120.,20000.,3.,'sheet',10.),
 ('poor',6.,120.,1000.,3.,'sheet',10.),
 ('forced',6.,120.,5000.,12.,'sheet',20.),
 ('local',3.,120.,5000.,3.,'sheet',10.),
 ('local_hi',6.,166.,5000.,3.,'sheet',10.),
 ('local_thin',1.5,120.,5000.,3.,'sheet',10.),
 ('local_vent',3.,120.,5000.,10.,'air',10.),
 ('local_duct',3.,120.,5000.,15.,'sheet',15.),
 ('local_air',3.,120.,5000.,15.,'air',15.),
 ('local_resistive',3.,120.,1000.,3.,'sheet',10.),
 ('local_bond',3.,120.,20000.,3.,'sheet',10.),
)


def outline(side):
    # Preserve conservative plan exclusions at both radios. Both
    # neighborhoods require RF confirmation regardless of XY clearance.
    g=box(-17. if side=='F'else -4.,1.,67.,49.)
    g=g.difference(box(43.,-20.,100.,20.))
    if side=='F':
        g=g.difference(box(-40.,-20.,20.,29.))
        g=g.difference(box(3.,36.,19.,41.))
        g=g.union(box(33.,-6.,42.,2.))
        g=g.union(box(66.,20.,72.5,30.))
        g=g.union(box(70.,16.5,72.5,21.))
    else:
        g=g.difference(box(-40.,-20.,14.,29.))
        g=g.difference(box(26.,-10.,50.,2.))
        g=g.difference(box(3.,36.,19.,41.))
    for s in read(name('supports')):
        if s['side']==side:
            x,y=float(s['x']),float(s['y'])
            # Round OUT to the half-mm mesh.
            g=g.difference(box(math.floor(2*(x-3.8))*.5,math.floor(2*(y-3.8))*.5,
                               math.ceil(2*(x+3.8))*.5,math.ceil(2*(y+3.8))*.5))
    require(g.geom_type=='Polygon'and g.is_valid and g.covers(TAB),'shell geometry')
    return g


def rooms(b):
    # Full population projections. These are XY traces. Every part
    # under the sheet still has a separate Z limit.
    for s in VIEWS:
        shell=outline(s)
        for ref,f in sorted(b['fp'].items()):
            if f['l']!=(0 if s=='F'else 5)and not ref.startswith(('J','F1','MH')):continue
            court=shape(f['court'])
            if court.is_empty:continue
            forbid=ref=='F1'or ref.startswith(('J','MH','U401'))
            distance=shell.distance(court)
            if distance>1.0 and not forbid:continue
            area=shell.intersection(court).area
            touch=distance<.5
            yield dict(side=s,ref=ref,distance_mm=distance,court_overlap_mm2=area,
                useful_Z_mm=7.50 if touch else '',reserved=forbid,clear=not (forbid and touch),
                status='HOLD')


def outside(key,side):
    if not key.startswith('local'):return TAB
    left=box(-16.,40.,1.,48.) if side=='F'else box(-3.,30.,2.,48.)
    right=box(48.,21.,66.,36.)
    center=box(20.,39.,57.,49.)
    g=sh.union_all([left,right,center])
    require(outline(side).covers(g),'outer land')
    return g


def validate_layer(m,side,g,tabs):
    x,y=np.meshgrid(m['x'],m['y'])
    mask=sh.contains_xy(g,x,y)
    tab=sh.contains_xy(tabs,x,y)
    require(m['pitch']==PITCH and abs(mask.sum()*PITCH**2-g.area)<1.e-9 and
            tab.sum()*PITCH**2==tabs.area and not np.any(tab&~mask),'covered surface')
    return mask,tab


def field(m,layer,side):
    q=next(r for r in read(name('bodies'))if r['site']==side and r['selected']=='True')
    x,y,w,d=(float(q[k])for k in ('x','y','active_width','active_height'))
    # Minimum cut dimension, with a separately guarded tip/body register.
    w-=.05
    d-=.05
    ids=coupled.cells(m,x,y,w,d)
    j,i=np.nonzero(ids)
    px=m['x'][i]
    py=m['y'][j]
    h=PITCH*.5
    a=np.clip(np.minimum(x+w/2,px+h)-np.maximum(x-w/2,px-h),0.,PITCH)
    b=np.clip(np.minimum(y+d/2,py+h)-np.maximum(y-d/2,py-h),0.,PITCH)
    area=a*b
    use=area>1.e-11
    require(abs(area.sum()-w*d)<1.e-8 and np.min(layer[ids][use])>=0,'package seat '+side)
    return layer[ids][use],area[use]/area[use].sum()


def frame(m,layout,spec,lands=outside):
    key,t,k,htab,hgap,covered,h=spec
    ix,bare=grid.thermal_mesh(m,h,'7628B','strip')
    offset=int(ix.max())+1
    n=offset
    layers={}
    bonds=[]
    external=[]
    shadows=[]
    def connect(a,b,g):
        a=np.asarray(a,dtype='<i4')
        edge=np.empty(len(a),dtype=grid.foil.EDGE)
        edge['a']=a
        edge['b']=b
        edge['g']=g
        require(np.all(edge['g']>0.)and np.min(edge['a'])>=0,'conductance')
        bonds.append(edge)
    # Remove the air under seats/loaded bodies and all insulating collars.
    blocked=coupled.remove_convection(m,ix,layout)
    shade_ids=[]
    for side in VIEWS:
        face=ix[0 if side=='F'else 5]
        use,tab=validate_layer(m,side,outline(side),lands(key,side))
        mapping=np.full_like(face,-1)
        mapping[use]=n+np.arange(int(use.sum()))
        n+=int(use.sum())
        layers[side]=mapping
        for a,b in ((mapping[:,:-1],mapping[:,1:]),(mapping[:-1,:],mapping[1:,:])):
            shared=(a>=0)&(b>=0)
            connect(a[shared],b[shared],k*t*.001)
        # The case bond accounts for the outer half of the sheet.
        external.append(mapping[tab])
        if covered!='air':
            live=use&(face>=0)
            live[live]&=~blocked[face[live]]
            shade_ids.append(face[live])
            shadows.append(mapping[live])
            if hgap>0.:
                connect(face[live],mapping[live],hgap*PITCH**2*1.e-6*m['area'][live])
    conductance=PITCH**2/(1.e6/htab+500.*t/k)
    for land in external:connect(land,n,conductance)
    if shade_ids:blocked[np.concatenate(shade_ids)]=True
    remove=(bare['b']==-1)&blocked[bare['a']]
    require(remove.sum()==blocked.sum(),'panel shade')
    bonds.append(bare[~remove])
    # Each board contact includes both the thermal insulating sandwich
    # and 12 mm / 315 W/(m.K) equivalent neck, in series with the inner
    # half-sheet. No credit for spreading from the initial deposit.
    specific=press.STACK+12000./315.+500.*t/k
    for q in layout:
        board=ix[0 if q['face']=='F'else 5][q['ids']]
        surface=layers[q['face']][q['ids']]
        take=q['area']>0.
        require(np.min(surface[take])>=0,'boss outside plate '+q['site'])
        connect(board[take],surface[take],q['area'][take]/specific)
    package={s:field(m,layers['F'],s)for s in ('U201','D1111')}
    connect(np.array([n]),-1,1./REFERENCE)
    return ix,offset,n+1,np.concatenate(bonds),package,layers,specific


def solve(solver,b,m,layout,spec,lands=outside):
    ix,first,count,edges,package,layers,specific=frame(m,layout,spec,lands)
    heat=dict(profiles())
    points={k:grid.electrode(b,k,m,ix)for k in dict.fromkeys([*heat['fitted'],*LIMITS])if k!='distributed'}
    pads=[sinks.diode_pad(b,n,m,ix)for n in ('1','2')]
    drive=np.zeros((8,count),dtype='<f8')
    for index,k in enumerate(('fitted','screen')):
        for ref,w in heat[k].items():
            if ref=='D1111':continue
            if ref=='distributed':
                for j in (0,5):drive[index,ix[j][m['active']]]+=w/(2.*m['active'].sum())
            else:
                p,ratio=points[ref]
                drive[index,p]+=ratio*w
        require(abs(drive[index].sum()+heat[k]['D1111']-sum(heat[k].values()))<1.e-9,'power')
    ports=[*pads,points['U201'],(np.array([count-1]),np.ones(1)),package['U201'],package['D1111']]
    for row,(p,weights)in zip(drive[2:],ports,strict=True):
        row[p]=weights
        require(abs(row.sum()-1.)<1.e-9,'unit flux')
    packet=struct.pack('<3i',count,len(edges),len(drive))+edges.tobytes()+drive.tobytes()
    q=subprocess.run([solver],input=packet,capture_output=True)
    require(q.returncode==0,q.stderr.decode())
    raw=np.frombuffer(q.stdout,dtype='<f8').reshape(len(drive),count+3)
    temps=raw[:,3:]
    G=temps[2:]@drive[2:].T
    reciprocity=float(np.max(abs(G-G.T)))
    require(reciprocity<1.e-6 and np.min(np.linalg.eigvalsh((G+G.T)*.5))>0.,'passive map')
    quality=dict(case=spec[0],nodes=count,edges=len(edges),iterations=float(raw[:,0].max()),
        max_residual_W=float(max(abs(raw[:,1]))),balance_W=float(max(abs(raw[:,2]))),
        reciprocity_K_W=reciprocity,specific_K_mm2_W=specific,plate_area_front_mm2=outline('F').area,
        plate_area_rear_mm2=outline('B').area,tab_F_mm2=lands(spec[0],"F").area,tab_B_mm2=lands(spec[0],"B").area,
        mass_g_if_Al=(outline('F').area+outline('B').area)*2.70*spec[1]*.001,status='HOLD')
    return heat,points,ports,temps,first,layers,quality


RANGES=(.10,.20,.30,.50,.75,1.,1.5,2.)
PAIRS=((30.,45.),(32.,48.),(35.,50.),(35.,55.),(35.,65.),
       (35.,75.),(40.,50.),(50.,50.),(50.,75.),(100.,500.))


def observations(spec,data,receiver):
    heat,points,ports,temps,first,layers,quality=data
    # Replace only the environmental link, keeping each metal plate
    # finite and both exposed tabs at the same receiving wall temperature.
    change=1./receiver-1./REFERENCE
    denom=1.+change*temps[5,-1]
    require(denom>0.,'ambient conductance')
    t=temps-(change/denom*temps[:,-1])[:,None]*temps[5]
    require(float(np.min(t))>=-1.e-7,'passive shell')
    def at(temp,n):
        ii,w=ports[n]
        return float(temp[ii]@w)
    def u(temp):return at(temp,2)-at(temp,4)
    a=t[4]-t[6]
    u11=u(a)
    require(u11>0.,'active interface')
    specific=quality['specific_K_mm2_W']
    for f in (0.,.25,.30,.50,.70,.75,1.):
        def d(temp):return f*at(temp,0)+(1.-f)*at(temp,1)-at(temp,5)
        diode=f*t[2]+(1.-f)*t[3]
        b=diode-t[7]
        v22=d(b)
        cross=u(b)
        require(abs(d(a)-cross)<1.e-6 and u11*v22>cross*cross,'reciprocity')
        for i,label in enumerate(('fitted','screen')):
            p=heat[label]
            lin=t[i]+diode*p['D1111']
            hot=u(lin)
            warm=d(lin)
            require(min(hot,warm)>0.,'package source')
            for ru,rd in PAIRS:
                aa=u11+ru
                bb=v22+rd
                det=aa*bb-cross**2
                x=(hot*bb-cross*warm)/det
                y=(warm*aa-cross*hot)/det
                require(min(x,y)>0.,'package path')
                z=lin-a*x-b*y
                require(abs(u(z)-x*ru)<1.e-6 and abs(d(z)-y*rd)<1.e-6,'post heat')
                excess=z[-1]/receiver
                require(0.<excess<sum(p.values()),'external path')
                budget={}
                for ref,(limit,theta,_)in LIMITS.items():
                    inside=float(np.max(z[points[ref][0]]))
                    budget[ref]=limit-60.-inside-theta*p.get(ref,0.)
                budget['D1111_J']=25.+budget['D1111']-10.*p['D1111']
                worst=min(budget,key=budget.get)
                margin=budget[worst]
                guard=43.4-(65.-budget['U121'])/p['U121']
                # If the resistance requested is physically less than
                # the direct insulation and metal budget, retain the
                # temperatures but never classify it as compatible.
                spareu=ru-specific/12.8225
                spared=rd-specific/7.4925
                ok=(min(margin,guard,spareu,spared)>0. and x<=p['U201'] and y<=.75*1.15)
                yield dict(profile=label,fraction=f,U_K_W=ru,D_K_W=rd,
                    available_U_K_W=spareu,available_D_K_W=spared,U_W=x,D_W=y,
                    case_W=excess,wall_C=60.+z[-1],top_C=60.+float(np.max(z[first:-1])),
                    neck_U_C=60.+at(z,4),neck_D_C=60.+at(z,5),limiting=worst,spare_K=margin,
                    U121_spare_K_W=guard,D1111_lead_C=100.-budget['D1111'],
                    U201_land_C=85.-budget['U201'],C407_pad_C=85.-budget['C407'],
                    F1101_pad_C=105.-budget['F1101'],within=bool(ok),status='HOLD')


def summarize(spec,data,details):
    key,t,k,htab,hgap,covered,h=spec
    for receiver in RANGES:
        rows=list(observations(spec,data,receiver))
        for ru,rd in PAIRS:
            pick=[q for q in rows if q['U_K_W']==ru and q['D_K_W']==rd]
            require(len(pick)==14,'frontier coverage')
            least=min(pick,key=lambda q:q['spare_K'])
            base=dict(model=key,sheet_mm=t,k_W_mK=k,tab_W_m2K=htab,h_gap=hgap,shadow=covered,
                      air_W_m2K=h,wall_K_W=receiver)
            if ru==35. and rd==50.:
                details.extend(dict(**base,**p)for p in pick)
            yield dict(**base,U_K_W=ru,D_K_W=rd,allowed_U_K_W=least['available_U_K_W'],
                allowed_D_K_W=least['available_D_K_W'],tested=len(pick),
                compatible=sum(r['within']for r in pick),limiting=least['limiting'],
                profile=least['profile'],cathode_fraction=least['fraction'],spare_K=least['spare_K'],
                spare_U121_K_W=min(q['U121_spare_K_W']for q in pick),
                lowest_ambient_C=60.+min(least['spare_K'],min(q['U121_spare_K_W']*
                    data[0][q['profile']]['U121']for q in pick)),
                **{c:max(r[c]for r in pick)for c in ('wall_C','case_W','top_C','U201_land_C',
                    'D1111_lead_C','C407_pad_C','F1101_pad_C')},status='HOLD')


def run(source,directory,dest,surfaces=SURFACES):
    inputs()
    b=substrate(source)
    write(dest,'rooms',rooms(b))
    m=grid.foil_map(b,.5)
    void=dict(coupled.solid(b,directory))
    layout=list(coupled.panels(m,void,'guaranteed',press.COLUMNS))
    quality=[]
    frontier=[]
    details=[]
    with tempfile.TemporaryDirectory()as temp:
        solver=grid.compile_solver(Path(temp))
        for spec in surfaces:
            data=solve(solver,b,m,layout,spec)
            quality.append(data[-1])
            cohort=list(summarize(spec,data,details))
            for r in cohort:
                if (r['U_K_W'],r['D_K_W'])==(35.,50.) and r['wall_K_W']in (.1,.5,1.):
                    print(r['model'],r['wall_K_W'],r['compatible'],r['limiting'],r['spare_K'],
                          r['spare_U121_K_W'],flush=True)
            frontier.extend(cohort)
    write(dest,'plate-check',quality)
    write(dest,'spread',frontier)
    write(dest,'plate-paths',details)


if __name__=='__main__':run(*map(Path,sys.argv[1:]))
