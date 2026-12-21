"""No credited supervisor delay at the start of an abrupt accelerating collapse."""
from itertools import product
from pathlib import Path
import sys
import numpy as np
from input_threshold import thresholds
from input_pair import errors
from inlet import require,write
from input_watch import warning,LEGS,LEGACY


def rc_scales(choice,release,band):
    return product((.035,.156),(.94*release,1.06*release),((1-band)*choice,(1+band)*choice),(1-band,1+band),(0.,.000006,.000012,.000060))


def matrix(r,variations,c135):
    # Physical time in microseconds, C in uF. Treat MOSFET capacitive feed
    # from the falling drain pessimistically. Assume no rise in current
    # over the gate leakage allowance. Include Miller current separately.
    r1,r2,r3,r4,r5,r7=(r['R'+str(i)]for i in (133,134,135,132,125,139))
    g=np.array([[1/r7+1/r4,-1/r4,0.],[-1/r4,1/r4+1/r5+1/r3,-1/r3],
                [0.,-1/r3,1/r3+1/r2+1/r1]])
    u=np.linalg.solve(g,np.array([1/r7,0.,1/r1]))
    v0=np.linalg.solve(g,-np.array([r['bias_uA']*1.e-6,r['OUT_nA']*1.e-9,r['IN_nA']*1.e-9]))
    split=r['spread']in ('selected43','highKOA','abuseKOA')
    if split:
        age={'selected43':.002,'highKOA':.0035,'abuseKOA':.0045}[r['spread']]
        a=33200.+errors(age)[0]*(1 if r1>43200. else -1)
        b=r1-a
        require(abs(b-10000.)<=23.551,'midpoint sign')
        g=np.pad(g,((0,1),(0,1)))
        g[2,2]+=1/b-1/r1
        g[2,3]=g[3,2]=-1/b
        g[3,3]=1/a+1/b
        u=np.linalg.solve(g,np.array([1/r7,0.,0.,1/a]))
        v0=np.linalg.solve(g,-np.array([r['bias_uA']*1.e-6,r['OUT_nA']*1.e-9,r['IN_nA']*1.e-9,0.]))
    require(abs(u[2]*r['drop']+v0[2]-.403)<1.e-9 and
            abs(u[1]*6.+v0[1]-r['intercept'])<1.e-9,'matrix DC disagreement')
    cs=[]
    for cb,f1,f2,f3,gd in variations:
        k=c135*1.e-6*f3
        cs.append([[cb,0.,0.],[0.,.001*f1+k+gd,-k],[0.,-k,.001*f2+k]])
    cs=np.array(cs)
    if split:
        cs=np.pad(cs,((0,0),(0,1),(0,1)))
        cs[:,3,3]=1.e-6
    a=np.matmul(np.linalg.inv(cs),g)
    lam,q=np.linalg.eig(a)
    require(np.all(lam>0)and np.isreal(q).all(),'pole enclosure')
    feed=np.array([[0.,gd,0.] for *_,gd in variations])
    if split:feed=np.pad(feed,((0,0),(0,1)))
    z=u-np.einsum('kij,kj->ki',np.linalg.inv(cs),feed)
    weights=q*np.einsum('kij,kj->ki',np.linalg.inv(q),z)[:,None,:]/lam[:,None,:]
    def drop(t,rate):
        return rate*(t[:,None]*u-np.einsum('kij,kj->ki',weights,-np.expm1(-lam*t[:,None])))[:,:3]
    return u[:3],v0[:3],drop


def timing(rate,level,r,choice,release=1.,c135=22.,band=.06):
    scales=list(rc_scales(choice,release,band))
    u,v0,drop=matrix(r,scales,c135)
    x=u*level+v0
    bounds=np.array([1.8,2.4+1.25+.030,.403])
    lo=np.zeros(len(scales))
    hi=np.full(len(scales),min(40000.,(level-3.5)/rate))
    for _ in range(36):
        t=.5*(hi+lo)
        keep=np.min(x-bounds-drop(t,rate),axis=1)>0.
        lo,hi=np.where(keep,t,lo),np.where(keep,hi,t)
    y=x-drop(hi,rate)
    clear={d:x-bounds-drop(np.full(len(scales),d),rate)for d in (2.2,2.45,3.)}
    for i,(cb,f1,f2,f3,gd)in enumerate(scales):
        cause=np.argmin(y[i]-bounds)
        yield dict(C133_uF=cb,C141_pF=f1*1000,C134_pF=f2*1000,C135_pF=f3*c135,
             gate_feed_pF=gd*1.e6,initial_release_V=x[1],initial_sense_V=x[2],
             release_V=y[i,1],sense_V=y[i,2],instant_us=lo[i],risk=('bias','follower','sense')[cause],
             spare_22_us=lo[i]-2.2,spare_245_us=lo[i]-2.45,spare_3_us=lo[i]-3.,
             gate_at3_mV=clear[3.][i,1]*1.e3,sense_at3_mV=clear[3.][i,2]*1.e3)


def launch(folder):
    from input_check import get
    ripple=get('ripple',folder,'watch-')
    lag=max(float(r['lag_mV'])for r in ripple if float(r['VIN'])<=7.)*.001
    lag=max(lag,.040)
    results=[]
    for name,resistor,stack,legs in [('prior',18000.,'installed',LEGACY),
                              ('short',18700.,'fitted',LEGS),('rejected',19100.,'fitted',LEGS),('178k',19100.,'selected178',LEGS),('wide',19100.,'selected43',LEGS),('candidate',19100.,'selected43',LEGS)]:
        corners=[r for r in thresholds(resistor,stack)if r['threshold']==.403]
        r1=max(corners,key=lambda z:z['drop'])
        r2=max(corners,key=lambda z:(3.68-z['intercept'])/z['gradient'])
        require(r1['drop']>6.5,'directed polarity')
        pairs=[(1.,1.)]if name=='prior'else[(x,1.)for x in (1.,1.5,2.2,3.3,4.7)]
        if name=='178k':pairs.extend([(6.8,1.),(6.8,1.5),(3.3,2.2),(4.3,2.2),(4.7,2.2),(5.6,2.2),(6.8,2.2),(8.2,2.2)])
        if stack=='selected43':pairs=[(4.7,2.2),(5.1,2.2),(5.6,2.2)]
        for age,logic,(option,release) in product((.001,.002),(3.,3.11605),pairs):
            primary=(option,release)==((5.1,2.2)if stack=='selected43'else(4.7,2.2))
            if option!=1. and not primary and (logic!=3.11605 or age!=.002):continue
            v=warning(legs,logic,age)[1]
            stair=lag if name!='prior'else .035
            initial=v-.008-stair
            for sweep,value in [('sense',r1),('follower',r2)]:
                for rate in (.00025,.02,.10,.25):
                    if option!=1. and not primary and rate!=.25:continue
                    for row in timing(rate,initial,value,option,release,150. if stack=='selected43'else 22.,.02 if name=='candidate'else .06):
                        results.append(dict(network=name,logic_V=logic,age_ppm=age*1.e6,
                          initial_line_V=initial,warning_OD_V=v,dc_mV=8.,lag_mV=stair*1.e3,
                          stack=stack,signed=sweep,C134_nom_nF=option,C141_nom_nF=release,fall_V_us=rate,**row))
    for option,release in pairs:
        for feed in (0.,6.,12.,60.):
            q=min((r for r in results if r['C134_nom_nF']==option and r['C141_nom_nF']==release and r['network']=='candidate'and
                r['logic_V']==3.11605 and r['age_ppm']==2000. and r['gate_feed_pF']==feed),
                   key=lambda a:a['instant_us'])
            print(option,release,feed,q['instant_us'],q['risk'],q['gate_at3_mV'],q['sense_at3_mV'])
    write(folder/'watch-kink-HOLD.csv',results)


if __name__=='__main__':launch(Path(sys.argv[1]))
