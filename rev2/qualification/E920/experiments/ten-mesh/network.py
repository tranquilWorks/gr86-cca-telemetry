"""Small-signal ripple at every fitted trial capacitor, with a second KVL check."""
import routes as r
from routes import h,m,np
from math import pi
import integrator as ig
import mixed
import tens as t
import profiles
import ac

def impedances(data,b,row,z,loss):
    scale=b.t.cap[2]/data[m.M22,b.t.temp,3.46,b.t.hz][1]
    z22=ac.impedances(data,m.M22,b.t.temp,z.imag*1e6,b.t.hz,3.46,scale)
    z10=t.base_series(data,b,z.imag*1e6/(2.*pi))*.001
    c=ig.unpack(b,row['SD_uF'])
    baseline=(row['ESR_mOhm']+z*row['ESL_nH'])*.001
    def mounted(zt):
        return zt.real*loss.r_scale+1j*zt.imag+(.001*loss.added_mOhm+
                z*.001*(loss.element_nH+loss.common_nH))
    v=np.tile(mounted(z10)[:,None],(1,r.N))
    v[:,6]=mounted(z22)
    v[:,3]=baseline+1./(z*c[3])
    for k in (0,1,4):
        extra=c[k]-b.unit
        if extra>1.e-8:
            v[:,k]=1./(1./v[:,k]+1./(baseline+1./(z*extra)))
    h.check(np.all(v.real>0.),'positive ceramic real part')
    return v


def solve(row,line,z,imp,places):
    """Solve by cap currents with voltage at L151.2 as a Lagrange multiplier."""
    R,H=r.terminals(row,places)
    keep=[i for i in range(r.N) if row['SD_uF']>0. or i not in r.SW]
    n=len(keep)
    sel=np.ix_(keep,keep)
    Z=R[sel]+z[:,None,None]*H[sel]
    self_ix=np.arange(n)
    Z[:,self_ix,self_ix]+=imp[:,keep]
    q=np.linalg.solve(Z,np.ones((len(z),n,1)))[:,:,0]
    pre=1./q.sum(axis=1)
    q*=pre[:,None]
    qfull=np.zeros((len(z),r.N),complex)
    qfull[:,keep]=q
    P=r.selector(row)
    V=pre[:,None]-qfull@(P@R[:,:r.N]).T-z[:,None]*(qfull@(P@H[:,:r.N]).T)
    h.check(np.max(abs(V[:,0]-pre))<1.e-11,'L151 excitation')

    # Compare to the independent branch equations actually exported to
    # the switched solver. This also checks both connected socket terms.
    a=np.array(list(map(float,line.split()[36:52]))).reshape(2,8)
    base=np.zeros((2,r.N))
    base[:,:8]=a
    (RB,HB),obs,_,_=r.project(row,*base,places)
    currents=np.linalg.solve(r.K,qfull.T).T
    volts=currents@RB.T+z[:,None]*(currents@HB.T)+(qfull*imp)@r.K
    # The first KVL row includes the unit excitation. Disconnected rows
    # are excluded because their isolated voltage has no physical drive.
    volts[:,0]-=pre
    err=np.max(abs(volts[:,keep]))
    vobs=(imp[:,[0]]*qfull[:,[0]]+currents@obs[:,0,:].T+z[:,None]*(currents@obs[:,1,:].T))
    err=max(err,np.max(abs(vobs-V)))
    h.check(err<1e-10,'branch versus terminal transfer')
    ff=z*row['parallel_top_ohm']*row['Cff_pF']*1.e-6
    term=base.sum(axis=0)
    h.check(abs(term.sum()-row['high_A'])<1e-8,'commanded AC current')
    current=r.move(term,places)
    current[:r.N]+=term
    drop=(P[2]-P[0])@R@current
    return pre,(V[:,2]+ff*V[:,3])/(1.+ff),float(drop),float(err)


def case(data,b,row,line,loss,n,places):
    z=np.array([2j*pi*.01*(.495*row['f_kHz']/.01)**(k/n)*.001 for k in range(n+1)])
    imp=impedances(data,b,row,z,loss)
    voltage,sense,drop,err=solve(row,line,z,imp,places)
    load=row['high_A']
    rate=.9 if row['T_path_C']<0 else 2.
    xr=load*(row['LS_ohm']-.061*rate)
    v=row['ref_V']+drop+row["FB_error_V"]+xr
    y=row['vin_V']+xr-load*(row['HS_ohm']-.093*rate)
    sample=iter(zip(z,voltage,sense))
    def ports(s):
        hz,a,c=next(sample)
        h.check(abs(hz-s)<1.e-11,'AC grid')
        return complex(a),complex(c)
    out,raw=m.s.linearize(dict(row,ref_V=v,vin_V=y),load,n,ports=ports)
    out['Ton_margin_us']-=.060
    out['ac']=bool(m.s.loop_ok(out) and out['ILmax_A']<2.9)
    h.check(out['first_unity_kHz']>.1 and len(raw)==n+1 and raw[0][0]==.01,'spectral bounds')
    out.update(id=row['id'],T_path_C=row['T_path_C'],location_mV=drop*1e3)
    return out,err


def trials(data):
    builds={b.name:b for b in mixed.trials(data)}
    def series(test,losses,places=r.STOCK):
        for loss in losses:
            yield builds[test],loss,places
    for test in ('mixed','mixedUpper','life70','warm','rated','slow','pressure620'):
        yield from series(test,t.LOSSES if test in ('mixed','mixedUpper') else (t.BASE,))
    yield from series('mixed',(t.BASE,),r.Assumptions(grid=.05))
    for pg in ('U151.3','U151.4'):
        yield from series('mixed',(t.BASE,),r.Assumptions(pgnd=pg))
    for g in (0.,2.):
        yield from series('mixed',(t.BASE,),r.Assumptions(gscale=g))


def panel(data):
    for b,loss,places in trials(data):
        full=b.name in ('mixed','mixedUpper','life70') and places==r.STOCK and loss in (t.BASE,t.CROSS,t.HIGH)
        for tag,n in [('selected',600)]+([('crossed',300)] if full else []):
            tests=profiles.cases(b.t,True,custom=profiles.crossed() if tag=='crossed' else None)
            pairs=[case(data,b,x,line,loss,n,places) for x,line in tests]
            rows=[a for a,_ in pairs]
            print('spectral',b.name,loss.label,tag,len(rows),sum(not a['ac'] for a in rows),flush=True)
            out=b.summary()|places.text()|ac.summary(b.t,loss.label,tag,n,rows)
            yield out|dict(KVL_error_below_100pV=True,drop_low_mV=min(a['location_mV'] for a in rows),
                           drop_high_mV=max(a['location_mV'] for a in rows))

