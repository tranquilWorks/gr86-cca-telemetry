"""Concurrent recharge at F101/F1101. Reuse the protected system and instrument the raw branches."""
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import csv,io,os,subprocess,sys,tempfile
import numpy as np
HERE=Path(__file__).resolve().parent
OLD=HERE.parents[1]/'E920'
sys.path.insert(0,str(OLD/'case'))
import source as s

def trial(spec):
    profile,kind,edge,load,cap,dt,repeat,top=spec
    lead,=[r for r in s.read(s.B/'watch-tvslead-HOLD.csv') if r['candidate']=='candidate' and r['width']=='0.8']
    setup=('repeat' if repeat else 'step','paired',profile,kind,top,edge,load,cap,dt)
    params=s.PROFILES[profile]
    result=dict(path=profile,display=kind,transition_V=top,edge_us=edge,load_A=load,C_uF=cap,
                dt_us=dt,repetitions=1+repeat,harness_ohm=params[0],harness_uH=params[1],bank=params[2])
    original=s.protected.solve
    def instrument(*a,observe,**k):
        def read(t,*q):
            prior=observe(t,*q)
            raw,blocked,vin,main,box,remote=q[0],q[1],q[3],q[10],q[16],q[17]
            _,end,start=s.program(*[setup[i] for i in (0,4,5)])
            # Hot rectangular-window RMS is not the square root of the
            # average at unequal simulator steps. Integrate each linear
            # interval analytically. Include the second transition.
            cut=start*1.e-6
            mask=t>cut
            tt=np.r_[cut,t[mask]]
            h=np.diff(tt)
            assert len(h)>50 and min(h)>0 and abs(tt[-1]*1e6-end)<.005
            def cycle(x):return np.r_[np.interp(cut,t,x),x[mask]]
            def energy(x):return np.sum(h*(x[:-1]**2+x[1:]**2+x[:-1]*x[1:])/3)
            m,d=cycle(main),cycle(remote)
            both=m+d
            result.update(raw_min_V=min(raw),raw_max_V=max(raw),vin_min_V=min(vin),
                max_input_to_regulator_V=max(raw-vin),max_input_to_box_V=max(raw-box),
                source_ramp_V_ms=1000*abs(12.6-top)/edge,nominal_display_recharge_A=cap*abs(12.6-top)/edge,
                crest_main_A=m[np.argmax(abs(both))],crest_display_A=d[np.argmax(abs(both))],
                crest_delay_us=1e6*(tt[np.argmax(abs(both))]-cut),
                noncoincidence_mA=1000*(max(abs(m))+max(abs(d))-max(abs(both))),
                dQ_display_uC=1e6*np.trapezoid(d-load,tt),
                display_peak_charge_uC=1e6*np.trapezoid(np.maximum(d-load,0),tt))
            for name,u,limit,rms in [('F101',m,.790,.590),('F1101',d,.890,.740),('both',both,1.790,None)]:
                i2=energy(u)
                true=(i2/(tt[-1]-tt[0]))**.5
                p=name+'_'
                result.update({p+'peak_A':max(abs(u)),p+'peak_spare_mA':1000*(limit-max(abs(u))),
                    p+'rms_A':true,p+'A2s':i2,p+'peak_us':1e6*(tt[np.argmax(abs(u))]-cut)})
                if rms:
                    result[p+'rms_spare_mA']=1000*(rms-true)
                    result[p+'energy_at_120mohm_mJ']=i2*120
            return prior
        return original(*a,observe=read,**k)
    try:
        with tempfile.TemporaryDirectory() as work:
            a=s.test(instrument,Path(work),lead,setup)
    finally:
        # test() restores its caller's callback. Restore the uninstrumented
        # solver between jobs when a worker is reused.
        s.protected.solve=original
    assert all(np.isfinite(k) for k in result.values() if not isinstance(k,str))
    for line,tag in [('F101','F101'),('F1101','F1101'),('both','F1')]:
        assert abs(result[line+'_peak_A']-a[tag+'_periodic_peak_A'])<1e-9
        assert abs(result[line+'_rms_A']-a[tag+'_cycle_A'])<.0001
    assert abs(abs(result['crest_main_A']+result['crest_display_A'])-result['both_peak_A'])<1.e-10
    result.update(vin_rise_V_us=a['slew_up'],vin_fall_V_us=a['slew_down'],display_rejoin_mV=a['cycle_box_delta_mV'],
                  regulator_rejoin_mV=a['cycle_VIN_delta_mV'],full_F101_peak_A=a['peak_F101'],
                  full_F1101_peak_A=a['F1101'],full_both_peak_A=a['peak_both'],status='HOLD')
    return result

def specs():
    for profile,mode in s.MODELS:
        for edge in (20.,1000.):
            for dt in (.125,.05):
                yield (profile,mode,edge,.7,120.,dt,0,12.2)
            yield (profile,mode,edge,.7,120.,.125,1,12.2)
        for edge in (100.,200.,240.,250.,300.,500.):
            yield (profile,mode,edge,.7,120.,.125,0,12.2)
        if mode=='delay':
            for edge in (244.,245.,246.,247.,248.,249.,250.):
                yield (profile,mode,edge,.7,120.,.05,0,12.2)
        for amp,cap in ((.5,47.),(.7,47.),(.7,470.),(.75,120.)):
            yield (profile,mode,20.,amp,cap,.125,0,12.2)
        yield (profile,mode,4000.,.7,120.,.25,0,16.)

if __name__=='__main__':
    if not __debug__ or sys.argv[1:] not in ([],['--write']):raise SystemExit('enable assertions')
    s.inputs()
    assert 'ngspice-39' in subprocess.check_output([os.environ['NGSPICE'],'-v'],text=True)
    with ProcessPoolExecutor(max_workers=int(os.getenv('GR86_THREADS','6'))) as pool:
        rows=list(pool.map(trial,specs()))
    buf=io.StringIO()
    w=csv.DictWriter(buf,list(rows[0]),lineterminator='\n')
    w.writeheader()
    for r in rows:
        w.writerow({k:format(v,'.10g') if isinstance(v,float) else v for k,v in r.items()})
    f=HERE/'inlet-HOLD.csv'
    if sys.argv[1:]:f.write_text(buf.getvalue())
    assert f.read_text()==buf.getvalue()
    for edge in (20,100,200,300,500,1000):
        regular=[r for r in rows if r['load_A']==.7 and r['C_uF']==120. and r['edge_us']==edge]
        print(edge,len(regular),[round(float(min(r[k+'_spare_mA'] for r in regular)),3) for k in
              ['F101_peak','F1101_peak','both_peak','F101_rms','F1101_rms']])
