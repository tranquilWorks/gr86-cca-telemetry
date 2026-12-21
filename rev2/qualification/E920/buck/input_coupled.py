"""Conditional PWM perturbation in the physical shunt and collapse models."""
from concurrent.futures import ThreadPoolExecutor
import csv
from functools import lru_cache
from itertools import product
import os
from pathlib import Path
import subprocess
import sys
import numpy as np

import collapse
from inlet import HERE,write,require
import physical
import recorder
import y_route
from input_edges import responses,time_domain,points,coefficients,DEMAND

@lru_cache(maxsize=8)
def kernel(profile,bank,kHz,edge,lag,n):
    s,z=responses(profile,bank,kHz,n,8)
    T=1000./kHz
    u=s.imag/(2*np.pi)*edge*2e-9
    smooth=np.sinc(u)+.5*(np.sinc(u-1.)+np.sinc(u+1.))
    q=s*1e-6
    gain=-z['pvin']*smooth*np.exp(-q*lag*.001)/(q*q*T)
    return np.stack([time_domain(gain,n),time_domain(gain/q,n)],axis=1)


def independent_test(profile,bank,kHz,edge,n):
    # Check the integral kernel against the independent pulse Fourier
    # coefficients over an integer sample interval, at a noninteger duty.
    s,z=responses(profile,bank,kHz,n,8)
    duty,ripple=points(10.,DEMAND,kHz,True)
    ih=coefficients(duty,ripple,DEMAND,s.imag/(2*np.pi),edge)
    flux=time_domain(-z['pvin']*ih*1e6/s,n)
    T=1000./kHz
    w=kernel(profile,bank,kHz,edge,0,n)
    delay=duty*n
    shifted=np.roll(w,int(delay),axis=0)
    later=np.roll(shifted,1,axis=0)
    lag=shifted+(later-shifted)*(delay-int(delay))
    slope=ripple/(T*duty)
    exact=(DEMAND-.5*ripple)*(w[:,0]-lag[:,0])+slope*(w[:,1]-lag[:,1]-T*duty*lag[:,0])
    return float(np.max(abs(exact-flux)))


def put(folder,profile,bank,kHz,edge,lag,comparator,n):
    folder.mkdir(parents=True,exist_ok=True)
    k=kernel(profile,bank,kHz,edge,lag,n) if n else np.empty((0,2))
    with (folder/'kernel.bin').open('wb') as f:
        np.array([n,1000./kHz,float(comparator)],dtype='<f8').tofile(f)
        k.astype('<f8').tofile(f)


def patch(original,cut):
    s=y_route.harness(original)
    def edit(a,b):
        nonlocal s
        require(s.count(a)==1,'input integration anchor '+a)
        s=s.replace(a,b)
    text=(HERE/'input_response.hpp').read_text()
    edit('using namespace std;',text+'\nusing namespace std;')
    edit('Files logs(argv[2]);','Files logs(argv[2]);\n    ripple.read(argv[2]);')
    edit('run(c,dt,logs);','''if(abs(c.period()-ripple.period)>1e-9)
            throw runtime_error("clock input mismatch");
        run(c,dt,logs);ripple.save(argv[2]);''')
    edit('        if(fire) {','''        if(fire)ripple.start(il,m1,ontime,requested,c.slope,L);
        if(fire) {''')
    edit('                double next=il+h*','''                if(hs)gate+=ripple.step(subtime+h,h);
                double next=il+h*''')
    if cut:s=collapse.instrument(s)
    return s


def read_stats(folder):
    fields=(folder/'response').read_text().split()
    return dict(zip(('commands','unresolved','timing_residual_ns','shift_ns','pin_correction_mV',
                     'current_correction_mA'),map(float,fields),strict=True))


def profiles():
    # Off, then nominal and fast clocks across route and pin extremes.
    # Shift the output by half of the full-width pulse in the 'causal' case.
    yield 'none','middle',.35,3.,0.,0,0
    yield 'typ','middle',1.,10.,0.,1,16384
    yield 'causal','middle',.35,3.,3.,1,16384
    yield 'fast','short',.35,3.,0.,1,16384
    yield 'long','long',.35,3.,0.,1,16384
    yield 'high-Q','resonant',.35,3.,0.,1,16384
    yield 'fixed-comparator','resonant',.35,3.,0.,0,16384
    yield 'slow','long',1.56,80.,0.,1,16384


def generate(cut):
    candidates=list(y_route.cases())
    if not cut:
        for pick,vin,clock,phase in product((0,72),(8.,10.,15.713,16.),(490.,775.),(0.,.5)):
            q=candidates[pick]
            for name,profile,bank,edge,lag,cmp,n in profiles():
                yield dict(q,changes=dict(q['changes'],local_V=vin,pwm_kHz=clock,
                      phase_cycles=phase),group=name),dict(test=name,pick=pick,VIN=vin,
                      profile=profile,bank=bank,kHz=440,edge_ns=edge,lag_ns=lag,feedback=cmp,n=n)
        # Finer integration and independent line, command and feedback signs.
        for pick,vin,freq,dt in product((24,72),(8.,16.),(440,500,560),(25.,10.)):
            q=candidates[pick]
            for name,profile,bank,edge,lag,cmp,n in profiles():
                if name not in ('none','high-Q','causal'): continue
                upper=freq==560
                yield dict(q,changes=dict(q['changes'],local_V=vin,pwm_kHz=775.,phase_cycles=.25,
                     divider_extreme=1 if upper else -1,reference_V=1.017 if upper else .987,
                     Cff_pF=41.34 if upper else 36.66,maxstep_us=dt*.001,fs_MHz=freq*.001),
                     group=name),dict(test=name,pick=pick,VIN=vin,profile=profile,bank=bank,kHz=freq,
                     edge_ns=edge,lag_ns=lag,feedback=cmp,n=n*2 if dt==10 else n)
        return
    for pick,vin,rate,offset in product((0,72),(8.,16.),(.02,.10,.20225,.25),(0,1)):
        q=candidates[pick]
        clock=490. if pick==0 else 775.
        for name,profile,bank,edge,lag,cmp,n in profiles():
            yield dict(q,changes=dict(q['changes'],local_V=vin,pwm_kHz=clock,glitch=offset,
                  dip_V=rate),group=name),dict(test=name,pick=pick,VIN=vin,profile=profile,
                  bank=bank,kHz=440,edge_ns=edge,lag_ns=lag,feedback=cmp,n=n,
                  fall_V_us=rate,offset_us=offset*.75,clock_kHz=clock)


def prepare(folder,batch,cut):
    folder.mkdir(exist_ok=True,parents=True)
    for i,(job,m) in enumerate(batch):
        put(folder/str(i),m['profile'],m['bank'],m['kHz'],m['edge_ns'],m['lag_ns'],m['feedback'],m['n'])


def run(folder,batch,cut=False):
    original=recorder.harness
    try:
        recorder.harness=lambda:patch(original,cut)
        prepare(folder,batch,cut)
        if cut:return falling(folder,batch)
        rows=physical.solve(folder,[j for j,m in batch])
        data=[]
        for i,((job,meta),row) in enumerate(zip(batch,rows,strict=True)):
            r=dict(meta,**read_stats(folder/str(i)))
            r.update(row)
            data.append(r)
        return data
    finally:
        recorder.harness=original


def falling(folder,batch):
    sim=recorder.compile_sim(folder)
    with (HERE/'stimuli.csv').open() as f:
        source={r['case']:r for r in csv.DictReader(f)}
    def run_drop(it):
        i,(job,meta)=it
        d=folder/str(i)
        record=dict(source[job['source']],**job['changes'])
        record['study']='1X'
        record.update(sd_edge=job['edge']*job['ct']*(1-job['tol']*.01),
            settle=job['wait']*1000,defer=0,fast=1,card=job['card'],**job['network'])
        write(d/'test.csv',[record])
        run=subprocess.run([sim,d/'test.csv',d],check=True,capture_output=True,text=True,timeout=300)
        v=list(map(float,run.stdout.split()))
        require(len(v)==5 and v[0]>0 and v[1]>0,'drop did not exit')
        r=dict(meta,**read_stats(d))
        for key,value in zip(('PAST','XY','CORE','overcurrent','guardedXY'),v,strict=True):
            r[key+'_us']=value
        first,label=min((value,k)for k,value in r.items()if k.endswith('_us')
                        and k not in ('fall_V_us','offset_us') and value>0)
        r.update(first_us=first,cause=label[:-3])
        return r
    with ThreadPoolExecutor(max_workers=min(int(os.environ.get('SD_JOBS','2')),4)) as pool:
        return list(pool.map(run_drop,enumerate(batch)))


def timing(loss,low,expected=24):
    # Apply both a constant 8 mV late tap and a coherent positive
    # monitor ripple envelope, even though their worst phases may differ.
    # RC monitor pole delay already belongs to the end-to-end budget.
    for i,r in enumerate(loss):
        selected=[row for row in low if row['profile']==r['profile'] and
             float(row['edge_ns'])==r['edge_ns'] and float(row['bank'])==r['bank']]
        require(len(selected)==expected,'all low-line sweeps')
        lag=max(float(q['seen_lag_mV']) for q in selected) if r['n'] else 0.
        trough=max(float(q['pvin_low_mV']) for q in selected) if r['n'] else 0.
        for target,delay in product((6.389510579,6.140945856),(1.3,2.2,2.45,3.,10.)):
            level=target-.008-lag*.001
            trigger=(r['VIN']-level)/r['fall_V_us']
            margin=r['first_us']-trigger-delay-.025-1/.44
            six=(level-6.)/r['fall_V_us']-delay
            yield dict(row=i,test=r['test'],profile=r['profile'],VIN=r['VIN'],
                 fall_V_us=r['fall_V_us'],warning_V=target,tap_penalty_mV=8.,
                 PWM_lag_mV=lag,low_line_trough_mV=trough,delay_us=delay,
                 trigger_us=trigger,first_us=r['first_us'],cause=r['cause'],
                 spare_us=margin,to6_mean_us=six,to6_raw_us=six-trough*.001/r['fall_V_us'])


def check_kernels(dest):
    data=[]
    for profile,bank,kHz,edge,n in product(('short','middle','long','resonant'),(.35,1.56),
                            (440,500,560),(3.,10.,80.),(16384,32768)):
        error=independent_test(profile,bank,kHz,edge,n)
        data.append(dict(profile=profile,bank=bank,kHz=kHz,edge_ns=edge,n=n,
                         integral_error_Vus=error,current_error_uA=error/14.08*1e6))
    write(dest/'pwm-kernel-HOLD.csv',data)


def produce(dest,folder,mode):
    require(np.__version__=='2.2.4' and sys.version_info[:3]==(3,13,5),'use pinned Python/NumPy')
    check_kernels(dest)
    if mode in ('all','service'):
        service=run(folder/'candidate',list(generate(False)))
        write(dest/'pwm-transfer-HOLD.csv',service)
        print('Input to transfer',len(service),flush=True)
    if mode in ('all','fall'):
        loss=run(folder/'cut',list(generate(True)),True)
        with (dest/'pwm-low-HOLD.csv').open()as file:
            low=list(csv.DictReader(file))
        write(dest/'pwm-loss-HOLD.csv',loss)
        warning=list(timing(loss,low))
        write(dest/'pwm-warning-HOLD.csv',warning)
        print('Input to loss',len(loss),len(warning),flush=True)


if __name__=='__main__':
    produce(Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3] if len(sys.argv)>3 else 'all')
