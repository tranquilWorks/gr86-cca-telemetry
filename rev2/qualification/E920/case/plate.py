"""Linear contact-force screens on the native outline. No fabrication authority.

Use N, mm, MPa. On each rectangular cell the degrees of freedom are
w, theta_x, theta_y. The plate normal is represented by the two slopes.
The shear terms interpolate the edge means along each transverse axis.
"""
from pathlib import Path
from itertools import product
import sys
import math
import ctypes as C

import numpy as np
import shapely as sh
from stand import T,inputs,digest,require,read,write,name
from press import COLUMNS,MID,GMIN,GMAX
from film import substrate,grid

BACKENDS={
    '/usr/lib/x86_64-linux-gnu/lapack/liblapack.so.3.11.0':
        '72db5f4e45b7d85c756f1dcba10220bc843239c2b40ffcdd7da5d3c728a0ccac',
    '/usr/lib/x86_64-linux-gnu/blas/libblas.so.3.11.0':
        '8d5488a64515f34451bd893877d813c342efdd0e98962e16b21e25095cd1e2af',
}


def stiffness(h,E,t,nu):
    D=E*t**3/(12.*(1.-nu**2))
    shear=E*t*(5./6.)/(2.*(1.+nu))
    B=D*np.array(((1.,nu,0.),(nu,1.,0.),(0.,0.,.5*(1.-nu))))
    gauss=(.5-.5/math.sqrt(3.),.5+.5/math.sqrt(3.))
    def shape(x,y):
        return np.array(((1.-x)*(1.-y),x*(1.-y),(1.-x)*y,x*y))
    K=np.zeros((12,12))
    for x,y in product(gauss,repeat=2):
        dx=np.array((y-1.,1.-y,-y,y))/h
        dy=np.array((x-1.,-x,1.-x,x))/h
        gamma=np.zeros((2,12))
        gamma[0,0::3]=dx
        gamma[1,0::3]=dy
        gamma[0,1::3]=-shape(.5,y)
        gamma[1,2::3]=-shape(x,.5)
        curl=np.zeros((3,12))
        curl[0,1::3]=dx
        curl[1,2::3]=dy
        curl[2,1::3]=dy
        curl[2,2::3]=dx
        K+=h*h*.25*(curl.T@B@curl+shear*gamma.T@gamma)
    eig=np.linalg.eigvalsh(K)
    require(np.max(np.abs(eig[:3]))<1.e-8 and eig[3]>1.,'element rank')
    require(np.max(np.abs(K-K.T))<1.e-9,'element symmetry')
    return K


def solve_band(ab,load):
    # Symmetric positive definite band storage. The local matrix is
    # symmetric, so each global pair occupies exactly one lower diagonal.
    require(ab.flags.f_contiguous and load.flags.f_contiguous,'matrix storage')
    for path,known in BACKENDS.items():
        require(digest(path)==known, 'pinned LAPACK/BLAS image')
    lapack=C.CDLL(next(iter(BACKENDS)))
    def i(x):return C.byref(C.c_int(x))
    order=ab.shape[1]
    info=C.c_int(-1)
    lapack.dpbsv_(C.c_char_p(b'L'),i(order),i(ab.shape[0]-1),i(load.shape[1]),
                 C.c_void_p(ab.ctypes.data),i(ab.shape[0]),C.c_void_p(load.ctypes.data),
                 i(order),C.byref(info),C.c_size_t(1))
    require(info.value==0 and np.all(np.isfinite(load)),('factorization',info.value))


class Mesh:
    def __init__(self,x,y,active,h,E,t,nu):
        j,i=np.nonzero(active)
        nodes=np.c_[j*(len(x)+1)+i,j*(len(x)+1)+i+1,
                    (j+1)*(len(x)+1)+i,(j+1)*(len(x)+1)+i+1]
        ids,rev=np.unique(nodes,return_inverse=True)
        self.nodes=rev.reshape(nodes.shape)
        self.x=x[0]+(ids%(len(x)+1)-.5)*h
        self.y=y[0]+(ids//(len(x)+1)-.5)*h
        self.cx=x[i]
        self.cy=y[j]
        self.h=h
        self.thickness=t
        self.free=np.ones((len(ids),3),dtype=bool)
        self.K=stiffness(h,E,t,nu)

    def force(self,cx,cy,w,d):
        def integrals(axis,a,L):
            lo=np.clip((a-L/2.-axis)/self.h+.5,0.,1.)
            hi=np.clip((a+L/2.-axis)/self.h+.5,0.,1.)
            right=(hi**2-lo**2)*.5
            return (hi-lo-right,right)
        x=integrals(self.cx,cx,w)
        y=integrals(self.cy,cy,d)
        f=np.zeros(len(self.x))
        for i in range(4):
            np.add.at(f,self.nodes[:,i],x[i%2]*y[i//2]*self.h**2)
        require(.80*w*d<f.sum()<1.0001*w*d,'contact outside mesh')
        return f/f.sum()

    def solve(self,f):
        nrhs=f.shape[1]
        N=len(self.x)*3
        dof=(3*self.nodes[:,:,None]+np.arange(3)).reshape(-1,12)
        width=int(np.max(dof[:,-1]-dof[:,0]))+1
        band=np.zeros((width,N),dtype='d',order='F')
        ok=self.free.ravel()
        for a in range(12):
            i=dof[:,a]
            for b in range(a+1):
                j=dof[:,b]
                value=self.K[a,b]
                wanted=ok[i]&ok[j]
                # A fixed local corner maps to a distinct global node
                # for every regular cell. No collisions within this pair.
                band[(i-j)[wanted],j[wanted]]+=value
        band[0,~ok]=1.
        load=np.zeros((N,nrhs),dtype='d',order='F')
        load[0::3]=f
        load[~ok]=0.
        solve_band(band,load)
        del band
        displ=load.reshape(len(self.x),3,nrhs)
        reactions=np.zeros((N,nrhs))
        for c in range(12):
            reactions[dof[:,c]]+=np.einsum('i,eij->ej',self.K[c],load[dof])
        reactions[0::3]-=f
        residual=float(np.max(np.abs(reactions[ok])))
        require(residual<1.e-7,('free-node residual',residual))
        reactions[ok]=0.
        imbalance=f+reactions[0::3]
        balance=float(np.max(np.abs(imbalance.sum(axis=0))))
        mx=self.x@imbalance+reactions[1::3].sum(axis=0)
        my=self.y@imbalance+reactions[2::3].sum(axis=0)
        moment=float(np.max(np.abs((mx,my))))
        H=f.T@displ[:,0]
        symmetry=float(np.max(np.abs(H-H.T)))
        require(balance<1.e-6 and moment<1.e-4 and symmetry<1.e-7,'load equilibrium')
        self.debug=(residual,balance,moment,symmetry)
        return displ,reactions[0::3]


def references():
    for problem,h in product(('tip','square'),(2.,1.,.5)):
        L=40.
        width=10. if problem=='tip'else L
        nu=0. if problem=='tip'else .20
        E,t=18000.,1.60
        G=E*(5./6.)/(2.*(1.+nu))
        x,y=np.arange(.5*h,L,h),np.arange(.5*h,width,h)
        m=Mesh(x,y,np.ones((len(y),len(x)),dtype=bool),h,E,t,nu)
        force=np.zeros(len(m.x))
        if problem=='tip':
            m.free[m.x==0.,:]=False
            right=m.x==L
            force[right]=1./len(y)
            force[right & ((m.y==0.)|(m.y==width))]*=.5
            expected=L**3/(3.*E*(width*t**3/12.))+L/(G*width*t)
            expected_theta=L**2/(2.*E*(width*t**3/12.))
            response,_=m.solve(force[:,None])
            z=response[right,0,0]
            require(np.ptp(z)<1.e-8 and np.max(abs(response[right,1,0]-expected_theta))<1.e-8,
                    'cantilever rotation')
            value=float(np.mean(z))
        else:
            x0=(m.x==0.)|(m.x==L)
            y0=(m.y==0.)|(m.y==L)
            m.free[x0|y0,0]=False
            m.free[x0,2]=False
            m.free[y0,1]=False
            k=math.pi/L
            force=h*h*np.sin(k*m.x)*np.sin(k*m.y)
            force[x0|y0]=0.
            D=E*t**3/(12.*(1.-nu**2))
            expected=1./(D*(2.*k*k)**2)+1./(G*t*(2.*k*k))
            response,_=m.solve(force[:,None])
            value=float(response[(m.x==20.)&(m.y==20.),0,0][0])
        yield dict(check=problem,pitch_mm=h,calculated_mm=value,closed_form_mm=expected,
                  rel_error=value/expected-1.,status='HOLD')


def native(b,h,E,t,nu,setting):
    body=grid.stackup()
    left,top,right,bottom=body.bounds
    x=np.arange(math.floor(left)+.5*h,right,h)
    y=np.arange(math.floor(top)+.5*h,bottom,h)
    X,Y=np.meshgrid(x,y)
    active=sh.contains_xy(body,X,Y)
    mounts={}
    for p in b['p']:
        d=max(p['drill'])
        if d<.8:continue
        px,py=p['xy']
        # Exclude the larger drilled areas as circles of major diameter.
        # A bracket with no connector openings is retained.
        if p['ref'].startswith('MH'):mounts[p['ref']]=(px,py)
        elif setting=='solid':continue
        active&=(X-px)**2+(Y-py)**2>(d/2.)**2
    require(len(mounts)==6,'fixture annuli')
    m=Mesh(x,y,active,h,E,t,nu)
    owners={}
    for name,(x,y)in sorted(mounts.items()):
        if setting=='four'and '14' in name:continue
        # Approximate a narrow annular seat by 16 sampled bearings.
        # The reaction acts through the nearest active node in each sector.
        angle=2.*math.pi*np.arange(16)/16
        a=x+2.35*np.cos(angle)
        c=y+2.35*np.sin(angle)
        distance=np.hypot(a[:,None]-m.x,c[:,None]-m.y)
        points=np.unique(np.argmin(distance,axis=1))
        require(len(points)>=6 and np.max(np.min(distance,axis=1))<1.30*h,'support representation')
        m.free[points,0]=False
        if setting=='clamped':
            m.free[points,1:]=False
        owners[name]=points
    return m,owners




def contact_loads():
    selected={r['site']:r for r in read(name('sheet')) if r['site'] in COLUMNS}
    lids={r['site']:r for r in read(name('bodies')) if r['selected']=='True'}
    for site in (*COLUMNS,'D1111','U201'):
        if site in selected:
            q=selected[site]
            front=q['face']=='F'
            a,b=float(q['sheet_w']),float(q['sheet_h'])
        else:
            q=lids[site]
            front=True
            a,b=float(q['active_width']),float(q['active_height'])
        x,y=float(q['x']),float(q['y'])
        yield site,x,y,a,b,-1. if front else 1.


def native_solve(b,h,E,t,nu,setting):
    m,owners=native(b,h,E,t,nu,setting)
    plan=list(contact_loads())
    loads=np.array([m.force(x,y,w,d) for _,x,y,w,d,_ in plan]).T.copy()
    fields,seat=m.solve(loads)
    print(h,E,t,nu,setting,len(m.x),m.debug,flush=True)
    return m,owners,plan,loads,fields,seat

MODELS=[(h,18000.,1.60,.20,'nominal')for h in (1.,.75,.5)]
MODELS+=[(h,12000.,1.44,.25,'soft')for h in (.75,.5)]
MODELS+=[(.75,24000.,1.76,.18,'stiff')]
MODELS+=[(.75,18000.,1.60,.20,kind)for kind in ('solid','four','clamped')]
PRESSURES=(4.13,12.39,25.,50.,100.)


def limits(a,weight,lo,hi):
    center=.5*(hi+lo)*(a@weight)
    width=.5*(hi-lo)*(np.abs(a)@np.abs(weight))
    return center-width,center+width


def peak(a,weight,lo,hi):
    left,right=limits(a,weight,lo,hi)
    return np.maximum(-left,right)


def deformation(m,r):
    # Tensor surface strain from element center rotations times t/2.
    # Edge normal shear and local package/land peaks are not inferred.
    delta=(.25*m.thickness)/m.h
    a,b,c,d=(r[m.nodes[:,j],1:,:]for j in range(4))
    dx=(b-a+d-c)*delta
    dy=(c-a+d-b)*delta
    return dx[:,0],dy[:,1],.5*(dx[:,1]+dy[:,0])


def survey(b,model,tables):
    h,E,t,nu,setting=model
    desc=dict(setting=setting,pitch_mm=h,E_MPa=E,t_mm=t,nu=nu)
    m,owners,plan,loads,fields,seat=native_solve(b,*model)
    order=[pt[0]for pt in plan]
    H=loads.T@fields[:,0]
    eig=np.linalg.eigvalsh(.5*(H+H.T))
    require(np.min(eig)>0.,'passive load compliance')
    for a,site in enumerate(order):
        for j,ref in enumerate(order):
            tables['compliance'].append(dict(**desc,site=site,force_site=ref,
                normal_um_N=1000.*H[a,j],status='HOLD'))
    count=len(m.x)
    # Report which numerical ceilings were checked. The actual floating
    # residuals are logged separately, never credited as a physical margin.
    tables['boundary'].append(dict(**desc,nodes=count,cells=len(m.nodes),seats=len(owners),
        bounds='1e-7 free N and Nmm, 1e-6 sum N, 1e-4 moment Nmm, 1e-7 mm per N',
        least_compliance_um_N=1000.*float(eig[0]),largest_um_N=1000.*float(eig[-1]),
        equilibrium=all(v<lim for v,lim in zip(m.debug,(1e-7,1e-6,1e-4,1e-7))),
        status='HOLD'))
    strain=deformation(m,fields)
    F=np.array([direction*.001*(w+.05)*(d+.05)for _,_,_,w,d,direction in plan])
    for test,low,high in [('installed',.75,1.25),('one_side',0.,1.25/.70)]:
        # Independent interval linear extremization, no random sampling.
        g=peak(fields[:,0],F,low,high)
        l=np.argmax(g)
        ceilings=[peak(a,F,low,high)for a in strain]
        e=np.maximum(ceilings[0],ceilings[1])+ceilings[2]
        q=np.argmax(e)
        for kPa in PRESSURES:
            tables['bend'].append(dict(**desc,case=test,pressure_kPa=kPa,
                force_all_N=kPa*high*float(np.sum(abs(F))),
                max_displacement_mm=kPa*float(g[l]),x=m.x[l],y=m.y[l],
                surface_microstrain_bound=1.e6*kPa*float(e[q]),
                center_x=m.cx[q],center_y=m.cy[q],status='HOLD'))
        for a,site in enumerate(order):
            # Include every node of every square carrying this pressure.
            # Bound deviations from the translating contact average, thus
            # also covering off-axis tipping in this board-only model.
            local=fields[loads[:,a]>0,0]-H[a,:]
            bound=float(np.max(peak(local,F,low,high)))
            travel=float(peak(H[a],F,low,high))
            slack=(GMAX-GMIN)*.5-.010
            body={'D1111':.61,'U201':.30}.get(site,.0)
            solder=.10 if body else .0
            for kPa in PRESSURES:
                stroke=body+2.*(solder+.10+.010+travel*kPa)
                tables['tracking'].append(dict(**desc,case=test,site=site,pressure_kPa=kPa,
                    force_N=kPa*high*abs(F[a]),peak_travel_mm=travel*kPa,
                    local_error_mm=bound*kPa,local_spare_mm=slack-bound*kPa,
                    limiting_kPa=slack/bound,required_travel_mm=stroke,
                    compressed_interval=slack>bound*kPa,status='HOLD'))
        for ref,s in owners.items():
            force=np.sum(seat[s,:],axis=0)
            lowseat,highseat=limits(force,F,low,high)
            area=[float(x['seat_area_mm2'])for x in read(name('mounting'))
                  if x['ref']==ref and x['diameter']=='5.1' and x['center_radial_mm']=='0.1']
            require(len(area)==2 and min(area)>0.,ref)
            for kPa in PRESSURES:
                tables['fixture'].append(dict(**desc,case=test,mount=ref,pressure_kPa=kPa,
                    min_N=kPa*float(lowseat),max_N=kPa*float(highseat),
                    average_MPa=kPa*float(max(-lowseat,highseat))/min(area),
                    status='HOLD'))


def run(native,destination):
    inputs()
    b=substrate(native)
    tables={k:[]for k in ('boundary','compliance','bend','tracking','fixture')}
    write(destination,'analytical',references())
    for model in MODELS:survey(b,model,tables)
    for tag,rows in tables.items():write(destination,tag,rows)




def misregistered(b):
    # Enumerate center + four placement corners independently at all ten
    # bosses. A scalar influence sums its own extremum over all ten source
    # groups. This covers every independent member of the discrete set
    # without assuming common-sign forces or a single rigid offset.
    plan=list(contact_loads())
    shifts=((0.,0.),(-1.,-1.),(-1.,1.),(1.,-1.),(1.,1.))
    F=np.array([direction*.001*(w+.05)*(d+.05)for _,_,_,w,d,direction in plan])
    for h,E,t,nu,setting in [MODELS[1],MODELS[3]]:
        m,owners=native(b,h,E,t,nu,setting)
        unit=[]
        for site,x,y,w,d,_ in plan:
            limit={'D1111':.30,'U201':.50}.get(site,.225)
            for i,j in shifts:
                unit.append(m.force(x+i*limit,y+j*limit,w,d))
        loads=np.array(unit).T.copy()
        fields,seat=m.solve(loads)
        print('placed',h,setting,m.debug,flush=True)
        def magnitude(A):
            # Forces range from absent to 1.25 kPa per reference kPa
            # over the entire 1/0.70 incompressible spread area.
            V=A.reshape((-1,len(plan),len(shifts)))*F[None,:,None]
            left=np.minimum(0.,np.min(V,axis=2)).sum(axis=1)
            right=np.maximum(0.,np.max(V,axis=2)).sum(axis=1)
            return np.maximum(-left,right)*(1.25/.70)
        maximum=float(np.max(magnitude(fields[:,0])))
        reactions=max(float(magnitude(np.sum(seat[s],axis=0))[0])for s in owners.values())
        H=loads.T@fields[:,0]
        for a,(site,*_)in enumerate(plan):
            sub=slice(a*5,a*5+5)
            avg=float(np.max(magnitude(H[sub])))
            worst=0.
            at=None
            for j in range(5):
                ii=5*a+j
                local=fields[loads[:,ii]>0,0]-H[ii]
                value=float(np.max(magnitude(local)))
                if value>worst:worst=value;at=j
            require(at is not None,'offset response')
            slack=(GMAX-GMIN)*.5-.010
            for p in PRESSURES:
                yield dict(setting=setting,pitch_mm=h,pressure_kPa=p,positions=5**len(plan),site=site,
                    bound_center_mm=avg*p,bound_local_mm=worst*p,shift_index=at,max_board_mm=maximum*p,
                    mount_force_N=reactions*p,limiting_kPa=slack/worst,local_spare_mm=slack-p*worst,
                    compatible=slack>p*worst,status='HOLD')


if __name__=='__main__':
    source,dest=map(Path,sys.argv[1:])
    run(source,dest)
    write(dest,'shift',misregistered(substrate(source)))
