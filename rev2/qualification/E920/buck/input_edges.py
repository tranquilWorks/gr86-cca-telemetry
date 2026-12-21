"""Input-current harmonics of U121. All studies are engineering HOLD."""
from collections import defaultdict
from dataclasses import dataclass, asdict
import csv
from functools import lru_cache
from itertools import product
from pathlib import Path
import sys

import numpy as np
from inlet import HERE, require, write
from vin_route import TREE, deviation

# Correlated examples of copper+package hypotheses, not guaranteed or extracted L.
# ESR values in mOhm refer to each 10u package, ESL in nH excludes route.
@dataclass(frozen=True)
class Branches:
    copper: float
    ESR_mOhm: float
    ESL_nH: float
    lead: float
    shared_mOhm: float
    shared_nH: float
    harness_uH: float
    monitor_pF: float = 25.
    c123: float = 1.
    extra: int = 0

PATHS = {
    'short': Branches(.5, 1, .2, .3, .5, .03, 1),
    'middle': Branches(1., 5, .7, 1., 1., .15, 5),
    'long': Branches(1.1, 20, 2., 2., 3., .6, 10),
    'resonant': Branches(.5, 1, 2., 2., .5, .6, 1),
    'fast-monitor': Branches(1., 5, .7, 1., 1., .15, 5, 5),
    'lost-C123': Branches(1., 5, .7, 1., 1., .15, 5, c123=0),
    'two-C123': Branches(1., 5, .7, 1., 1., .15, 5, c123=2),
    'one-extra': Branches(1., 5, .7, 1., 1., .15, 5, extra=1),
    'four-extra': Branches(1., 5, .7, 1., 1., .15, 5, extra=4),
}
# Branch series inductance in nH on the named edges of vin_route.TREE.
IND = dict(p=4., v121=.03, b=2., c=.4, v123=.10, vin5=.55, d=.5, tap=40.,
           e=.85, qvin=1.8, v122=.8, v129=2.4, uvdiv=13.)
UFMAP = dict(v121=10., v122=10., v123=.1, v129=2.2, prot=2.2)
# Keep C123 relatively small and less inductive.
ESRF = dict(v121=1., v122=1., v123=3., v129=1.5, prot=1.5)
ESLF = dict(v121=1., v122=1., v123=.55, v129=1., prot=1.)
SWEEPS = ('short', 'middle', 'long', 'resonant')
LINES = (8., 10., 12., 15.713, 16.)
LOW = (6.389511, 6.140946, 6., 5.87)
FREQ = (440, 500, 560)
EDGE = (3., 10., 30., 80.)
DEMAND = .868025775


def network(profile, bank, sections=8):
    """Radial graph. Each link R+Ls. Terminal C with series R/L or pure R."""
    require(set(IND)=={b for a,b,r in TREE},'branch count')
    p=PATHS[profile]
    links=[]; shunts=[]
    for a,b,r in TREE:
        if b=='tap':
            # Pi line. Unknown reference impedance, delay and loss.
            for i in range(sections):
                node=b if i+1==sections else f'tap{i}'
                links.append((a,node,r*.001*p.copper/sections,IND[b]*1e-9*p.lead/sections))
                shunts.extend([(a,0.,0.,5e-12*p.lead/sections),
                               (node,0.,0.,5e-12*p.lead/sections)])
                a=node
        else:
            links.append((a,b,r*.001*p.copper,IND[b]*1e-9*p.lead))
    # R109+R110 and local C103. Source resistance 0.10 harness,
    # 0.12 F101, 0.10 incremental D101 and 0.12525 Q101 channel.
    links.extend([('drive','prot',.038,5e-9*p.lead),('tap','sense',182e3,0.)])
    shunts.extend([('prot',.44525,p.harness_uH*1e-6,0.),
                   ('sense',1e4,0.,0.),('sense',0.,0.,p.monitor_pF*1e-12),
                   ('uvdiv',180e3,0.,1e-9),('qvin',4.7e3,0.,bank*.1e-6),
                   ('qvin',0.,0.,25e-12),('qvin',680e3,0.,0.)])
    for v,c in UFMAP.items():
        multiplicity=p.c123 if v=='v123' else 1.
        if multiplicity:
            shunts.append((v,ESRF[v]*p.ESR_mOhm*.001/multiplicity,
                            ESLF[v]*p.ESL_nH*1e-9/multiplicity, c*bank*1e-6*multiplicity))
    if p.extra:
        shunts.append(('vin5',p.ESR_mOhm*.001/p.extra,
                       (p.ESL_nH+.4)*1e-9/p.extra,p.extra*10.*bank*1e-6))
    return links,shunts


def impedance(profile,bank,s,sections=8):
    """AC volts per ampere into PVIN relative to board ground."""
    links,shunts=network(profile,bank,sections)
    edges=defaultdict(list); y=defaultdict(float)
    for a,b,r,l in links:
        z=r+l*s
        edges[a].append((b,z))
        edges[b].append((a,z))
    for v,r,l,c in shunts:
        y[v]+=1/(r+l*s+(1/(s*c) if c else 0.))
    ratios=[]; visited=set()
    def visit(a,parent):
        require(a not in visited,'radial network')
        visited.add(a)
        for b,z in edges[a]:
            if b!=parent:
                visit(b,a)
                gain=1/(1+z*y[b])
                ratios.append((a,b,gain))
                y[a]=y[a]+y[b]*gain
    visit('vin5',None)
    require(set(y)==visited and set(edges)==visited,'floating node')
    u={'vin5':1/y['vin5']}
    for a,b,gain in reversed(ratios):
        u[b]=u[a]*gain
    p=PATHS[profile]
    u['pvin']=u['vin5']+p.shared_mOhm*.001+p.shared_nH*1e-9*s
    u['fuse']=u['prot']/(.44525+p.harness_uH*1e-6*s)
    u['feed']=(u['drive']-u['prot'])/(.038+5e-9*p.lead*s)
    for v,r,l,c in shunts:
        if c and (v in UFMAP or v=='vin5'):
            u[v+'i']=u[v]/(r+l*s+1/(s*c))
    return u


@lru_cache(maxsize=3)
def responses(profile,bank,kHz,n,sections):
    s=2j*np.pi*kHz*1000*np.arange(1,n//2)
    return s,impedance(profile,bank,s,sections)


def points(vin,amps,kHz,hot):
    rh,rl,dcr,L=(.150,.085,.042,14.08) if hot else (.095,.045,.0247,22.)
    duty=(5.+amps*(dcr+rl))/(vin-amps*(rh-rl))
    ripple=duty*(vin-5.-amps*(rh+dcr))*1000/(L*kHz)
    require(0.<duty<1. and ripple>0.,'continuous high-side pulse')
    return duty,ripple


def coefficients(duty,ripple,amps,f,edge):
    # Linear-ramp pulse over [0,D]. Exact Fourier series before convolution.
    x=np.arange(1,len(f)+1)*duty
    sinc=np.sinc(x)
    deriv=(np.cos(np.pi*x)-sinc)/(np.pi*x)
    i=duty*(amps*sinc+.5j*ripple*deriv)*np.exp(-1j*np.pi*x)
    # Convolve with a finite, normalized raised cosine of full width 2*edge.
    # The step response spans 10–90% in approximately 0.964 * edge.
    z=f*edge*2e-9
    return i*(np.sinc(z)+.5*(np.sinc(z-1)+np.sinc(z+1)))


def time_domain(u,n):
    return np.fft.irfft(np.r_[0.,u,0.],n=n,norm='forward')


def solve(profile,bank,kHz,edge,vin,amps,hot=True,n=8192,sections=8,details=False,*,warning_ratio=19.2,warning_upper=7.846719):
    duty,ripple=points(vin,amps,kHz,hot)
    s,z=responses(profile,bank,kHz,n,sections)
    hs=coefficients(duty,ripple,amps,s.imag/(2*np.pi),edge)
    ac=-hs*z['pvin']
    dt=1000./(n*kHz)
    v=time_domain(ac,n)
    p=PATHS[profile]
    # Treat all selected common-return AC as AGND to PGND displacement.
    # Report the additional DC drop separately from the anchored PVIN.
    pg=p.shared_mOhm*.001*amps*duty+time_domain(hs*(p.shared_mOhm*.001+s*p.shared_nH*1e-9),n)
    ppk=np.max(abs(pg))
    storage=(22.2+.1*p.c123+10.*p.extra)*bank
    slope=(np.roll(v,-1)-v)/dt
    tap=time_domain(-hs*z['tap'],n)
    seen=time_domain(-hs*z['sense']*warning_ratio,n)
    row=dict(profile=profile,bank=bank,kHz=kHz,edge_ns=edge,VIN=vin,
             load_A=amps,hot=int(hot),n=n,sections=sections,
             duty=duty,off_ns=(1.-duty)*1e6/kHz,ILpk_A=amps+.5*ripple,
             ILfloor_A=amps-.5*ripple,HSmean_A=duty*amps,
             pvin_min_V=vin+np.min(v),pvin_max_V=vin+np.max(v),pvin_pp_mV=np.ptp(v)*1e3,
             peak16_spare_mV=(16.-vin-np.max(v))*1e3,
             min_powered_V=min(vin+np.min(v)-3.5,60.-vin-np.max(v)),
             return_peak_mV=ppk*1e3,return_rec_mV=(.1-ppk)*1e3,
             return_abs_mV=(.3-ppk)*1e3,
             pvin_low_mV=-np.min(v)*1e3,
             HS_drop_mV=-np.min(time_domain(ac*np.sinc(np.arange(1,n//2)*duty),n))*1e3,
             rise_V_us=np.max(slope),fall_V_us=-np.min(slope),
             rise_margin=.020-np.max(slope),fall_margin=.250+np.min(slope),
             first_bound=abs(ac[0])*2*np.sin(np.pi/n)/dt,
             first_continuous=abs(s[0]*ac[0])*1e-6,
             C_perfect_uF=storage,
             C_required_uF=duty*amps/.020,
             C_ideal_rise_V_us=duty*amps/storage,
             tap_lead_mV=-np.min(tap)*1e3,tap_lag_mV=np.max(tap)*1e3,
             seen_lead_mV=-np.min(seen)*1e3,seen_lag_mV=np.max(seen)*1e3,
             monitor_early_mV=(vin-warning_upper+np.min(seen))*1e3,
             sense_pp_mV=np.ptp(seen)*1e3/warning_ratio)
    for node in ('feed','fuse','v121i','v122i','v123i','v129i','proti'):
        u=hs*z.get(node,0.)
        row[node+'_RMS_mA']=1e3*np.sqrt(2.*np.sum(np.abs(u)**2))
    require(row['first_bound']<=min(row['rise_V_us'],row['fall_V_us'])+1e-10,'derivative inequality')
    if not details: return row
    filtered=[]
    for width in (.1,.5,1.,5.,20.,100.,350.):
        low=time_domain(ac/(1+s/(2*np.pi*width*1e6)),n)
        edgev=(np.roll(low,-1)-low)/dt
        filtered.append(dict(**{key:row[key] for key in list(row)[:9]},MHz=width,
                            pvin_pp_mV=np.ptp(low)*1e3,
                            rise_V_us=np.max(edgev),fall_V_us=-np.min(edgev)))
    return row,filtered,(v,tap,seen,hs,z)


def produce(dest,*,compute=solve,demand=DEMAND,low_lines=LOW,prefix='pwm'):

    main=[]; low=[]; filters=[]; controls=[]; refinement=[]
    for profile,bank,kHz in product(PATHS,(.35,1.,1.56),FREQ):
        if profile not in SWEEPS and kHz==500:
            continue
        for vin,edge in product(LINES+low_lines,EDGE):
            if profile in SWEEPS:
                if vin in low_lines:
                    for amps in (demand,.93):
                        low.append(compute(profile,bank,kHz,edge,vin,amps,n=16384))
                else:
                    row,filtered,_=compute(profile,bank,kHz,edge,vin,demand,n=16384,details=True)
                    main.append(row)
                    if vin in (8.,10.,15.713) and kHz==440:
                        filters.extend(filtered)
                    for amps,hot in ((.38,False),(.93,True),(.93,False)):
                        controls.append(compute(profile,bank,kHz,edge,vin,amps,hot,n=16384))
            elif vin in (6.389511,8.,10.,15.713):
                controls.append(compute(profile,bank,kHz,edge,vin,demand,n=16384))
    nominal=sorted(main,key=lambda r:r['rise_margin'])[:2]
    nominal+=sorted(main,key=lambda r:r['return_rec_mV'])[:2]
    nominal+=sorted(main,key=lambda r:r['rise_margin'])[-2:]
    nominal+=sorted(main,key=lambda r:r['monitor_early_mV'])[:2]
    nominal+=sorted(low,key=lambda r:r['seen_lag_mV'])[-2:]
    nominal+=sorted(controls,key=lambda r:r['pvin_pp_mV'])[-2:]
    cases=dict.fromkeys((r['profile'],r['bank'],r['kHz'],r['edge_ns'],r['VIN'],
                         r['load_A'],bool(r['hot'])) for r in nominal)
    for case in cases:
        for n,sections in ((4096,8),(8192,8),(16384,8),(32768,8),(65536,8),
                           (32768,16),(32768,32)):
            refinement.append(compute(*case,n=n,sections=sections))
    for name,data in [('pwm-inlet',main),('pwm-low',low),('pwm-controls',controls),
                      ('pwm-bandwidth',filters),('pwm-resolution',refinement)]:
        write(dest/(prefix+name[3:]+'-HOLD.csv'),data)
        print(name,len(data),flush=True)
    return main,low,controls


if __name__=='__main__':
    require(np.__version__=='2.2.4' and sys.version_info[:3]==(3,13,5),'use pinned Python/NumPy')
    deviation()
    produce(Path(sys.argv[1]))
