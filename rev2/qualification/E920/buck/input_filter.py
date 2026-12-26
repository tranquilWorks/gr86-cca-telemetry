"""U123 supply branch and independent tests of direct PVIN controls."""
from concurrent.futures import ThreadPoolExecutor
from itertools import product
import os
from pathlib import Path
import subprocess
import sys
import numpy as np
from input_edges import PATHS,SWEEPS,points,coefficients,time_domain,responses
from input_spice import deck
from input_board import artwork
from inlet import require,write

# Capacitor series R/L include pads and the return loop. Sweep direct
# coupling across R139 separately from DC resistance. Charge before VDD
# validation, amplitude at VDD and the upstream slope are distinct tests.
FEEDS={
    'ideal':(4582.5,0.,0.,0.),
    'short':(4582.5,.01,.5,.25),
    'loaded':(4817.5,.10,2.,1.),
    'pessimistic':(4582.5,.30,5.,5.),
    'bypass':(1.,.01,.5,.25)
}


def supply(path,profile,mech,vin,bank,feed,clock,load,n):
    r,esr,esl,cx=FEEDS[feed]
    text=deck(profile,bank,clock,n,mech,vin,load)
    def edit(a,b):
        nonlocal text
        require(text.count(a)==1,'filter anchor')
        text=text.replace(a,b)
    edit('R139 qvin BIAS 4.7k',f'R139 qvin BIAS {r}'+(f'\nCox qvin BIAS {cx}p' if cx else ''))
    if esr:
        edit('C133 BIAS 0',f'Rin BIAS cx {esr}\nLin cx cap {esl}n\nC133 cap 0')
    path.mkdir(exist_ok=True,parents=True)
    (path/'filter.cir').write_text(text)
    p=subprocess.run([os.environ.get('NGSPICE','ngspice'),'-n','-b','filter.cir'],
                     cwd=path,timeout=90,capture_output=True,text=True)
    require(p.returncode==0 and 'Error:'not in p.stderr and 'aborted'not in p.stdout,'filter ngspice')
    raw=np.loadtxt(path/'matrix.txt')
    bias=np.loadtxt(path/'bias.txt')[1:]
    mat=raw[:,1::2]+1j*raw[:,2::2]
    require(len(raw)==n//2-1 and mat.shape[1]==len(bias)==10 and
            abs(bias[-1]-1)<.0001 and np.isfinite(raw).all(),'U123 transfer')
    step=1.e3/(n*clock)
    duty,ripple=points(vin,load,clock,True)
    for edge in (3.,10.,30.,80.):
        ih=coefficients(duty,ripple,load,raw[:,0],edge)
        pv,pg,tap,mon,qvin,en,out,ina,vdd,active=[
                bias[i]+time_domain(mat[:,i]*ih,n) for i in range(10)]
        def rate(u):return np.max(np.abs(np.roll(u,-1)-u))/step
        yield dict(profile=profile,filter=feed,mode=mech,VIN=vin,bank=bank,load_A=load,
              kHz=clock,n=n,edge_ns=edge,R139=r,C133_nF=bank*100,feed_pF=cx,
              resistance=esr,series_nH=esl,pvin_V_us=rate(pv),qvin_V_us=rate(qvin),
              VDD_V_us=rate(vdd),cap_margin_to_1_V_us=1.-rate(vdd),
              empty_40V_bound_V_us=40./(r*bank*.1),
              VDD_lo=np.min(vdd),VDD_hi=np.max(vdd),VDD_pp_mV=1000.*np.ptp(vdd),
              VDD_abs_spare=40.-np.max(vdd),VDD_rec_spare=36.-np.max(vdd),
              VDD_min_spare=np.min(vdd)-1.8,VGS_spare=20.-np.max(abs(out-en)),
              OUTA_spare=25.-np.max(out),INA_spare=6.5-np.max(ina),
              EN_rec_mV=min(np.min(en),np.min(pv-en))*1000.,
              EN_moving_mV=min(np.min(en-pg),np.min(pv-en+pg))*1000.,
              monitor_floor_mV=(19.2*np.min(mon)-7.846719)*1000.)


def filters():
    for profile,feed,clock,mode,line in product(SWEEPS,FEEDS,(440,560),('cold','hot'),(8.,16.)):
        yield profile,mode,line,.35,feed,clock,.930,8192
    for profile,feed,bank in product(SWEEPS,FEEDS,(.35,1.56)):
        yield profile,'cold',10.,bank,feed,440,.871180775,16384


def extra():
    # No common feed or return credit in the ideal and short-lead
    # thought experiments. The shared case cannot bypass the modeled
    # PGND displacement. No capacitance is actually added to this board.
    n=16384
    load=.930
    for profile,vin,k,edge in product(SWEEPS,(8.,10.,16.),(440,560),(3.,10.,30.,80.)):
        step=1.e3/(n*k)
        duty,ripple=points(vin,load,k,True)
        s,z=responses(profile,.35,k,n,8)
        hs=coefficients(duty,ripple,load,s.imag/(2*np.pi),edge)
        p=PATHS[profile]
        common=p.shared_mOhm*.001+p.shared_nH*1.e-9*s
        for name,count in product(('ideal','isolated','shared'),(0,1,4,8,16,32,64,128)):
            g=0. if name!='shared' else common
            cap=1/(s*3.5e-6)+(0. if name=='ideal' else .001+s*.2e-9)
            V=-hs*(g+1./(1./(z['pvin']-g)+count/cap))
            ac=time_domain(V,n)
            slow=(np.roll(ac,-1)-ac)/step
            rise,fall=np.max(slow),-np.min(slow)
            trigger=abs(V[0])*2*np.sin(np.pi/n)/step
            require(trigger<=min(rise,fall)+1.e-10,'mean-free first harmonic')
            cnew=15.6*count
            yield dict(profile=profile,VIN=vin,kHz=k,edge_ns=edge,load_A=load,
                  model=name,count=count,extra_typ_uF=10*count,
                  extra_low_uF=count*3.5,extra_high_uF=cnew,
                  rise_V_us=rise,fall_V_us=fall,first_bound=trigger,pp_mV=np.ptp(ac)*1e3,
                  first_Z_max_mOhm=.020e9/abs(hs[0]*s[0]),
                  peak_pp_necessary_mV=20000./k,
                  rise_ok=rise<=.020,fall_ok=fall<=.25,
                  simultaneous_extra_charge_A=.020*cnew,
                  spare_to_790mA_A=.790-.020*cnew,
                  all_input_C_at_790mA_V_us=.790/(cnew+22.3*1.56),
                  R_only_necessary_mOhm=.020*edge/(load+.5*ripple),
                  L_only_necessary_pH=2*.020*edge*edge/(np.pi*(load+.5*ripple)))


def run(dest,scratch):
    artwork.toolcheck()
    def worker(job):
        i,args=job
        return list(supply(scratch/str(i),*args))
    with ThreadPoolExecutor(max_workers=min(int(os.environ.get('SD_JOBS','2')),4))as pool:
        rows=[q for pack in pool.map(worker,enumerate(filters()))for q in pack]
    write(dest/'pwm-filter-HOLD.csv',rows)
    table=list(extra())
    write(dest/'pwm-extra-HOLD.csv',table)
    print(len(rows),'bias',len(table),'direct bypass hypotheses')


if __name__=='__main__':run(Path(sys.argv[1]),Path(sys.argv[2]))
