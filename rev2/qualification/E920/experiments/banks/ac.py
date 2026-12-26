"""Coupled terminal return ratio with measured series impedances and issued control dynamics."""
import numpy as np
from profiles import m,bank,cases,panels,crossed,BASE,PAIR,PAIRS,tag
from math import pi
from functools import lru_cache

SEL=np.array([1,2,3,5,6,7])
AC=m.b_sweep.LOOP

def impedances(data,part,temp,omega,hz,bias,scale):
    """Frequency in Hz. Return a diagnostic complex impedance in ohms.

    Preserve the real measured term and the high-frequency inductance.
    Interpolate log R and omega*X separately on the log-frequency axis.
    Apply a series inverse-capacitance change anchored at the selected
    low-frequency reference. This is a pressure model for loss of charge.
    """
    grid=np.array(m.FREQUENCIES)
    v=np.array([data[part,temp,bias,f][0] for f in grid])
    x=np.log(omega/(2.*pi))
    # Hold ESR and inverse capacitance fixed below 100 Hz. The unity
    # and phase crossings are checked separately for interpolation range.
    real=np.exp(np.interp(x,np.log(grid),np.log(v.real)))
    inv=np.interp(x,np.log(grid),v.imag*(2.*pi*grid))
    delta=(1./scale-1.)*1e6/data[part,temp,bias,hz][1]
    return real+1j*(inv-delta)/omega


def series(data,t,row,z,kind):
    # Branch order C155,201,204,801,156,157,179. Combine the remote
    # switched path in parallel with C801 only after its actual switch.
    a,b,c,d,e,f,g,h=t.cap
    cs=(a,e,f,g,b,c,d)
    common=(row['ESR_mOhm']+z*row['ESL_nH'])*1.e-3
    if kind=='equiv':
        each=[(1.2 if i==0 or i>=4 else 1.)*common+1/(z*q) for i,q in enumerate(cs)]
        sd=common+1/(z*row['SD_uF']) if row['SD_uF'] else None
    else:
        m.require(t.source=='TY','measured series inputs')
        omega=z.imag*1e6
        bias=3. if kind=='3V' else 3.46
        base={part:impedances(data,part,t.temp,omega,t.hz,bias,.90*t.age) for part in (m.M22,m.M47)}
        selected=t.sites[0]+t.sites[1]
        def cap(k):
            # Apply the optional fixture/contact stress to the fitted
            # characteristic. The board matrix is always present.
            x=base[m.M47 if k in selected else m.M22]
            return x+(common if kind=='extra' else 0.)
        def bypass(c,ex):
            q=ex*.80*.85*t.age*t.small
            return 1./(1./c+1./(common+1./(z*q)))
        each=[bypass(cap('C155'),.1),bypass(cap('C201'),6.4),cap('C204'),
              common+1./(z*g),cap('C156'),cap('C157'),cap('C179')]
        sd=bypass(cap('C803'),.1) if row['SD_uF'] else None
    if sd is not None:
        zs=row['series_SD_ohm']+z*.005+sd
        each[3]=each[3]*zs/(each[3]+zs)
    return np.stack(each,axis=1)


def response(row,mats,z,imp):
    # Unknowns are C155 voltage and six branch currents, with unit
    # inductor excitation. Retain all shared copper terms including
    # pickup on both sides of the R155/R157 pair.
    R,L,P,Q=map(np.asarray,mats)
    Z=R[None,:,:]+z[:,None,None]*L[None,:,:]
    A=np.ones((len(z),7,7),dtype=complex)
    A[:,0,0]=1./imp[:,0]
    A[:,1:,0]=-1.
    A[:,1:,1:]=Z[:,SEL][:,:,SEL]
    diag=np.arange(1,7)
    A[:,diag,diag]+=imp[:,1:]
    rhs=np.ones((len(z),7,1),dtype=complex)
    rhs[:,1:,0]=-Z[:,SEL,0]
    sol=np.linalg.solve(A,rhs)[:,:,0]
    cur=np.zeros((len(z),8),dtype=complex)
    cur[:,0]=1.
    cur[:,SEL]=sol[:,1:]
    term=sol[:,0,None]+np.einsum('abc,ac->ab',P[None,:,:]+z[:,None,None]*Q[None,:,:],cur)
    ff=z*row['parallel_top_ohm']*row['Cff_pF']*1.e-6
    return term[:,0],(term[:,2]+ff*term[:,3])/(1.+ff)


def measure(data,t,row,kind,n=300,ports=None):
    mult,duty,h=row['copper_scale'],row['topA_weight'],row['source_mesh_mm']
    mats=m.s.matrices(row['series_mOhm']*.001,row['shape'],row['sheet_scale_or_line_nH_mm'],mult,duty,h)
    trace=m.s.pickup.read("3V3_SOURCE",m.s.SOURCE,h,"mOhm")
    load=row["high_A"]
    drop=(trace[0][5]*duty+trace[0][7]*(1-duty))*mult*.001*load+row["FB_error_V"]
    scale=.9 if row["T_path_C"]<0 else 2.
    v=row["ref_V"]+drop+load*(row["LS_ohm"]-.061*scale)
    y=row["vin_V"]+load*(row["LS_ohm"]-.061*scale-row["HS_ohm"]+.093*scale)
    z=np.array([2j*pi*.01*(.495*row["f_kHz"]/.01)**(i/n)*.001 for i in range(n+1)])
    im=series(data,t,row,z,kind) if ports is None else ports(z)
    voltage,sense=response(row,mats,z,im)
    step=iter(zip(z,voltage,sense))
    def ports(s):
        f,left,right=next(step)
        m.require(abs(f-s)<1e-12,'AC frequency grid')
        return complex(left),complex(right)
    out,raw=m.s.linearize(dict(row,ref_V=v,vin_V=y),load,n,ports=ports)
    out['Ton_margin_us']-=.060
    out['ac']=bool(m.s.loop_ok(out) and out['ILmax_A']<2.9)
    out['id']=row['id']
    out['T_path_C']=row['T_path_C']
    m.require(out['first_unity_kHz']>.1 and raw[0][0]==.01,'low-frequency endpoint')
    return out


def summary(t,kind,profile,n,rows):
    result=t.summary()|dict(Z=kind,sweep=profile,samples=n,cases=len(rows),
                         misses=sum(not row['ac'] for row in rows),
                         records_sha256=m.b_sweep.digest(rows))
    for metric in AC:
        r=min(rows,key=lambda v:v[metric])
        result[metric]=r[metric]
        result[metric+'_id']=r['id']
    result['low_unity_kHz']=min(r['first_unity_kHz'] for r in rows)
    result['high_unity_kHz']=max(r['first_unity_kHz'] for r in rows)
    for t,name in ((-40,'cold'),(125,'hot')):
        sub=[x for x in rows if x['T_path_C']==t]
        m.require(sub,'temperature coverage')
        result[name+'_count']=len(sub)
        result[name+'_misses']=sum(not x['ac'] for x in sub)
        for k in ('phase_reserve_deg','gain_reserve_dB'):
            result[name+'_'+k]=min(x[k] for x in sub)
    return result


def verify_interpolation(data):
    fs=np.array(m.FREQUENCIES)
    for p in (m.M22,m.M47):
        for t in (-55,-40,0,25,60,85,125):
            for v in (3.,3.46):
                wanted=np.array([data[p,t,v,f][0] for f in fs])
                measured=impedances(data,p,t,2*pi*fs,1000,v,1.)
                m.require(np.max(np.abs(wanted-measured))<1.e-12,'knot readback')


def solve(data):
    verify_interpolation(data)
    out=[]
    for t in panels(data):
        tags=['equiv']
        grid=cases(t,True)
        if t.source=='TY' and t.card=='self':
            tags+=['terminal','extra']
        for kind in tags:
            rows=[measure(data,t,row,kind) for row,_ in grid]
            if kind=='equiv':
                for (row,_),new in zip(grid,rows):
                    reference=m.remote.loop(row)
                    m.require(max(abs(reference[k]-new[k]) for k in AC)<1.e-8,'independent KCL')
            out.append(summary(t,kind,'primary',300,rows))
    for sites in (BASE,PAIR):
        for name,kwargs in (('mid',{}),('aged',dict(age=.85,k801=.4,hz=50000)),('hot',dict(temp=125))):
            t=bank(data,name,sites,**kwargs)
            grid=cases(t,True,custom=crossed())
            for kind in ('equiv','terminal','extra','3V'):
                rows=[measure(data,t,row,kind,300) for row,_ in grid]
                out.append(summary(t,kind,'cross',300,rows))
                worst={min(rows,key=lambda r:r[k])['id'] for k in AC}
                # Retest signed extrema at four times the point density.
                finer=[measure(data,t,row,kind,1200) for row,_ in grid if row['id'] in worst]
                # Include both thermal signs even for a single-sign extremum.
                for temp in (-40,125):
                    if not any(row['T_path_C']==temp for row in finer):
                        row=next(r for r,_ in grid if r['T_path_C']==temp)
                        finer.append(measure(data,t,row,kind,1200))
                out.append(summary(t,kind,'refine',1200,finer))
    return out
