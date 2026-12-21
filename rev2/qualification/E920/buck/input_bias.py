"""Rechallenge the enable circuit using route-specific bias-lead hypotheses."""
from concurrent.futures import ThreadPoolExecutor
from itertools import product
from pathlib import Path
import os
import sys
import subprocess
import numpy as np
from inlet import write,require
from input_check import get
from input_board import artwork
from input_edges import SWEEPS,coefficients,points,time_domain
import input_spice
from input_spice import deck


R139=(4582.5,4817.5)


def cases(folder):
    probes=get('supervisor',folder)
    require([q['stack']for q in probes]==['nominal','7628B'],'supervisor lookup')
    for profile,t in product(SWEEPS,probes):
        # Trace capacitances derived from the uniform TEM line delay at
        # relative permittivity 2.5 and 4.5. Midpoint L and distributed
        # branch capacitance represented by symmetric pi sections.
        for name,eps,feed,package,return_leg in (
                ('short',2.5,.1,.2,'via'),('fitted',4.5,.25,.7,'via'),
                ('surface',4.5,.25,.7,'direct'),('wide',4.5,1.,2.,'direct'),
                ('bypass',4.5,5.,2.,'direct')):
            for clock,line in ((440,8.),(560,16.)):
                yield t,profile,name,eps,feed,package,return_leg,clock,line,8192
            if name=='fitted':
                for clock in (440,560):
                    yield t,profile,name,eps,feed,package,return_leg,clock,16.,16384


def simulate(path,t,profile,name,eps,cross,package,branch,k,line,n):
    cold=t['stack']=='nominal'
    mode='cold'if cold else'hot'
    load=.930
    scale=.35
    r139=R139[0 if cold else 1]
    bias=deck(profile,scale,k,n,mode,line,load)
    def f(key):return float(t[key])
    def pi(node,end,tag,nh,mm):
        # 30...300 mOhm per branch. No damping credit from Zener or
        # bias-input capacitance. Copper does not include the package.
        cap=mm*mm*eps*1000./(299.792458**2*nh)
        resistance=(.03 if cold else .3)*mm/f('source_mm')
        return (f'R{tag} {node} x{tag} {resistance}\nL{tag} x{tag} {end} {nh}n\n'
                f'C{tag}A {node} 0 {cap/2}p\nC{tag}B {end} 0 {cap/2}p\n')
    # The R139 tap is a separate real branch. Either end of the U121
    # feed is challenged. No claim is made about the unknown common
    # inductance beyond the extracted traces.
    origin='qvin' if name!='bypass' else 'vin5'
    lead=pi(origin,'sr','be',f('source_nH'),f('source_mm'))
    lead+=f'R139 sr sto {r139}\nCfringe sr sto {cross}p\n'
    lead+=pi('sto','land','after',f('from_R139_nH'),f('from_R139_mm'))
    lead+=pi('land','BIAS','ld',f('VDD_nH'),f('VDD_mm'))
    z=f('direct_return_nH')if branch=='direct'else f('barrel_nH')+f('return_tracks_nH')
    esr=.030 if cold else .100
    lead+=f'Rpad land cap1 {esr}\nLpad cap1 cap2 {z+package}n'
    require(bias.count('R139 qvin BIAS 4.7k')==1 and bias.count('C133 BIAS 0')==1,'bias anchor')
    bias=bias.replace('R139 qvin BIAS 4.7k',lead).replace('C133 BIAS 0','C133 cap2 0')
    path.mkdir(parents=True)
    (path/'tap.cir').write_text(bias)
    process=subprocess.run([os.environ.get('NGSPICE','ngspice'),'-n','-b','tap.cir'],
                cwd=path,timeout=90,capture_output=True,text=True)
    require(process.returncode==0 and 'Error:'not in process.stderr and
            'aborted'not in process.stdout,'supervisor ngspice')
    raw=np.loadtxt(path/'matrix.txt')
    dc=np.loadtxt(path/'bias.txt')[1:]
    h=raw[:,1::2]+1j*raw[:,2::2]
    require(len(raw)==n//2-1 and h.shape[1]==len(dc)==10 and
            abs(dc[-1]-1)<.0001 and np.isfinite(raw).all(),'bias transfer')
    dt=1.e3/(n*k)
    duty,ripple=points(line,load,k,True)
    for edge in (3.,10.,30.,80.):
        ih=coefficients(duty,ripple,load,raw[:,0],edge)
        pv,pg,tap,mon,qvin,en,out,ina,vdd,active=[
                dc[i]+time_domain(h[:,i]*ih,n) for i in range(10)]
        def dv(u):return np.max(np.abs(np.roll(u,-1)-u))/dt
        yield dict(stack=t['stack'],profile=profile,control=name,origin=origin,VIN=line,
               Cscale=scale,load_A=load,kHz=k,n=n,edge_ns=edge,R139=r139,C133_nF=100*scale,
               feed_pF=cross,epsilon=eps,return_path=branch,ESR=esr,package_nH=package,
               return_nH=z,direct_nH=f('VDD_nH'),pv_V_us=dv(pv),VDD_V_us=dv(vdd),
               spare_to_1_V_us=1.-dv(vdd),VDD_lo=np.min(vdd),VDD_hi=np.max(vdd),
               VDD_pp_mV=1.e3*np.ptp(vdd),rec_high_spare=36.-np.max(vdd),
               rec_low_spare=np.min(vdd)-1.8,VGS_spare=20.-np.max(abs(out-en)),
               EN_op_mV=1e3*min(np.min(en),np.min(pv-en)),
               EN_shift_mV=1e3*min(np.min(en-pg),np.min(pv-en+pg)),
               monitor_floor_mV=(input_spice.WARN_RATIO*np.min(mon)-input_spice.WARN_REF)*1000.)


def generate(folder,scratch):
    artwork.toolcheck()
    def one(row):
        i,case=row
        return list(simulate(scratch/str(i),*case))
    with ThreadPoolExecutor(max_workers=min(int(os.environ.get('SD_JOBS','2')),4))as pool:
        q=[row for group in pool.map(one,enumerate(cases(folder)))for row in group]
    write(folder/'pwm-bias-HOLD.csv',q)
    for control in sorted({r['control']for r in q}):
        sel=[r for r in q if r['control']==control]
        print(control,len(sel),max(r['VDD_V_us']for r in sel),max(r['VDD_pp_mV']for r in sel),
              sum(r['spare_to_1_V_us']<0 for r in sel))


if __name__=='__main__':generate(Path(sys.argv[1]),Path(sys.argv[2]))
