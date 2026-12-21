"""Bound interaction of R133 and R185 feedthrough with the real warning tap.

Independent open-circuit three-port. Use the complete six-element warning
ladder and the voltage from an arbitrary passive UV load with RC branches.
Keep every adverse warning case, including the thin C811 controls.
"""
from functools import lru_cache
from itertools import product
from pathlib import Path
import sys
import numpy as np
from input_uvbranch import solve,pulse
from input_pickup import N,injected,edge
from input_pair import errors
from input_check import sha,read
from inlet import write,HERE,require

SOURCE=HERE.parent/'interlock/input-feedthrough-HOLD.csv'
SOURCE_HASH='a5a7b701f7df65a0314b1b45c09a7efee40f1d60fe5444b64ec71ee619bb0456'
POINTS=(.14,.50)
HARMONICS=np.arange(1,N//2)


@lru_cache(None)
def frequency(k):
    return 2j*np.pi*k*1000.*HARMONICS


@lru_cache(None)
def unloaded(profile,bank,k):
    lines,shunts=edge.network(profile,bank,8)
    lines.remove(('tap','sense',182000.,0.))
    shunts=[q for q in shunts if q[0]not in ('sense','uvdiv')]
    s=frequency(k).astype(np.clongdouble)
    v,t,u=(solve(lines,shunts,s,port)for port in ('vin5','tap','uvdiv'))
    for a,b in ((v['tap'],t['vin5']),(v['uvdiv'],u['vin5']),(t['uvdiv'],u['tap'])):
        require(np.max(np.abs(a-b))<1.e-9,'three-port reciprocity')
    return tuple(z.astype(complex)for z in (v['tap'],v['uvdiv'],t['tap'],t['uvdiv'],u['uvdiv']))


def ladder(s,upper,trim,bottom,mid,end,up,low,across,shunt=0.):
    # Star elimination of the midpoint to obtain input conductance,
    # terminal voltage and divider ratio. Capacitances are in pF.
    a=1./upper+s*(up*1.e-12)
    b=1./trim+s*(low*1.e-12)
    c=1./bottom+s*(end*1.e-12)+shunt
    j=s*(mid*1.e-12)
    series=1./(a+b+j)
    feed=a*b*series+s*(across*1.e-12)
    load=c+b*j*series
    h=feed/(load+feed)
    return a*j*series+h*load,h


def monitor(row,s):
    a,b,c,d=(float(row[n])for n in ('R812','R819','R813','R821'))
    Cm,Ct,Cn,Ca,Cb,Cx=(float(row[n])for n in ('mid_pF','end_pF','return_pF',
        'shunt812_pF','shunt819_pF','direct_pF'))
    y,h=ladder(s,a,b,c+1./(1./d+s*Cn*1.e-12),Cm,Ct,Ca,Cb,Cx)
    return y,h*(1.+(a+b)/(c+d))


def explicit(s):
    dr,dt=errors(.0045)
    for n,p in enumerate((.030,.078,.12)):
        pole=1. if n!=1 else -1.
        r=2870.*(1.+pole*.00425)
        y,h=ladder(s,33200.+pole*dr,10000.-pole*dt,r,(.3,1.,1.5)[n],
               (5100.+150.)*(1.+pole*.06),p,.15-p,.020,1./19.2e6)
        yield y


def phase_bound(z,s,load_pF):
    # RC current through the port is a weighted sum of edge currents.
    # For a 1 V drive and Y = G+jB, Re(Y)+Im(Y) equals the sum of each
    # |edge drop|²*(g+b) over the whole RC network. Cauchy on the
    # incident edges gives |Y|² <= sum_in(g+b)*(Re(Y)+Im(Y)).
    # Therefore |Y| <= sqrt(2)*(G_in+B_in). Since Re(1/Y)>=0,
    # |z + 1/Y| >= hypot(Re(z),max(1/|Y|max - |Im(z)|,0)).
    eta=np.sqrt(2.)*(1./(33200.-errors(.0045)[0])+np.imag(s)*load_pF*1.e-12)
    return 1./np.hypot(z.real,np.maximum(1./eta-np.abs(z.imag),0.))


def extremum(row,which,h,key):
    freq=key[-1]
    out=-injected(freq,float(row[which+'_line_V']),float(row[which+'_edge_ns']))*h
    samples=edge.time_domain(out,N)
    peak=(np.max(samples)if which=='lag'else -np.min(samples))
    allowance=np.sum(abs(out)*(np.pi*HARMONICS/N)**2)
    return (peak+allowance)*1000.


def evaluate(i,row):
    parts={k:monitor(row,frequency(k))for k in edge.FREQ}
    choice={direction:(row[direction+'_profile'],float(row[direction+'_bank']),int(row[direction+'_kHz']))
            for direction in ('lag','lead')}
    scale_error=0.
    bound=[0.,0.]
    exact=np.zeros(3)
    port=1.e9
    reference=0.
    for key in product(edge.SWEEPS,(.35,1.,1.56),edge.FREQ):
        k=key[-1]
        s=frequency(k)
        t,u,tt,tu,uu=unloaded(*key)
        m,f=parts[k]
        closed=1./(1.+tt*m)
        src=t*closed
        uv=u-tu*m*src
        z=uu-tu**2*m*closed
        require(np.min(z.real)>0.,'passive open impedance')
        port=min(port,np.min(z.real))
        trans=f*tu*closed*uv
        prior=1./(43200.+1./(5.1e-9*s)+z)
        nominal=f*src-prior*trans
        for kind,match in choice.items():
            if match==key:
                scale_error=max(scale_error,abs(extremum(row,kind,nominal,key)-float(row[kind+'_mV'])))
        weight=2.e3*pulse(k)*np.abs(trans)
        for n,p in enumerate(POINTS):
            limit=phase_bound(z,s,p)
            if n==0:target=limit
            bound[n]=max(bound[n],np.sum(weight*(limit+np.abs(prior))))
        if key==('resonant',.35,500):
            for n,y in enumerate(explicit(s)):
                actual=1./(1./y+z)
                require(np.all(np.abs(actual)<=target),'specific UV response exceeds bound')
                exact[n]=np.sum(weight*np.abs(prior-actual))
    require(0<=scale_error<=.00001 and 0.<max(exact)<=bound[0]<=bound[1],'three-port check')
    lag=float(row['lag_mV']);lead=float(row['lead_mV'])
    return dict(index=i,group=row['group'],selected=row['selected'],sign=row['sign'],
        waveforms=int(row['count']),lag_mV=lag,lead_mV=lead,reference_error_mV=scale_error,
        min_real_impedance_ohm=port,test_30fF_mV=exact[0],test_78fF_mV=exact[1],
        test_120fF_mV=exact[2],bound_140fF_mV=bound[0],bound_500fF_mV=bound[1],
        spare_late_mV=40.-lag-bound[0],spare_early_mV=42.-lead-bound[0],
        upper_late_mV=40.-lag-bound[1],upper_early_mV=42.-lead-bound[1],decision='HOLD')


def run(dest,pilot):
    require(sha(SOURCE)==SOURCE_HASH,'coupled monitor input')
    require(np.finfo(np.longdouble).nmant>=63,'reduced port precision')
    out=[]
    for i,r in enumerate(read(SOURCE)):
        if pilot and i not in (0,16,288,304,671):continue
        result=evaluate(i,r)
        out.append(result)
        if pilot or i%16==0:print(i,*[result[k]for k in ('bound_140fF_mV','bound_500fF_mV',
                                   'reference_error_mV','spare_early_mV')],flush=True)
    if not pilot:write(dest/'watch-bodies-HOLD.csv',out)


if __name__=='__main__':run(Path(sys.argv[1]),'pilot'in sys.argv[2:])
