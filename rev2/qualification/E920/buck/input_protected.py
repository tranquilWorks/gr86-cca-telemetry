"""Challenge raw cut-off on the two D105 geometries with the grade A24 bias clamp.

The source has a specified Thevenin waveform. The display branch is a
bounded current load, so no TVS or additional capacitance on it earns credit.
The D105 lead is the issued .8-width projection plus a common unknown term.
All clamped-current and voltage estimates are model sensitivities.
"""
from itertools import product
from pathlib import Path
import sys
import numpy as np
from inlet import write,require
from input_check import get
from input_clamp import solve

# Wire R and L, capacitor scale, fault lag, FET capacitance, low-loss control,
# D105 envelope, D122 anchor at 5 mA, D122 slope.
PROFILES={
 'short':(.10,1.,.35,6.,'typical','normal','110/min',22.,30.),
 'long':(.25,10.,1.56,6.,'typical','normal','110/max',26.99,220.),
 'loss':(.10,10.,.35,20.,'light','low','110/max',26.99,220.),
 'fast':(.1,1.,.35,20.,'archive','low','110/min',26.99,220.),
 'full':(.1,1.,1.56,6.,'archive','normal','110/max',22.,30.),
 'slow':(1.,10.,1.56,20.,'archive','normal','110/min',22.,30.)}


def run_case(folder,lead,extra,profile,source,rise,display,step):
    z,wire,bank,delay,fet,mode,clamp,anchor,slope=PROFILES[profile]
    lead_nH=float(lead['image_nH'])
    intercept=anchor-.005*slope
    pulse=80. if profile=='fast'and source>16. else 20.
    t1=20.+rise
    t2=t1+pulse
    t3=t2+rise
    def adjust(s):
        def replace(prefix,new):
            nonlocal s
            old=[r for r in s.splitlines()if r.startswith(prefix)]
            require(len(old)==1,'fixture '+prefix)
            s=s.replace(old[0]+'\n',new+'\n')
        replace('VBAT BAT breturn ',f'VBAT BAT breturn PWL(0 12.6 20u 12.6 {t1:.12g}u {source} {t2:.12g}u {source} {t3:.12g}u 12.6)')
        replace('.tran ',f'.tran {step}u {t3+100.:.12g}u 0 {step}u')
        replace('Bdisplay RAW_12V ',f'Bdisplay RAW_12V 0 I={{{display}*clip(v(RAW_12V)/6.,0,1)}}')
        replace('B122 BIAS ',f'B122 BIAS 0 I={{max((v(BIAS)-{intercept})/{slope},0)+1u*clip(v(BIAS)/1.8,0,1)}}\nC122z BIAS 0 55p')
        return s

    def observe(t,raw,blocked,out,vin,vgs,bias,gate,sense,en,active,seriesA,
                avalanche,stage,fet,ov,tvs,vc,isnub,u101,node,ovpin,uvpin):
        require(t[-1]>=(t3+100.)*.99999e-6,'incomplete discharge')
        above=vin>=3.5
        dt=np.diff(t)
        good=(dt>1.e-11)&above[:-1]&above[1:]
        slew=np.diff(vin)[good]*1.e-6/dt[good]
        require(slew.size>25,'voltage derivatives')
        actual=seriesA+display*np.clip(raw/6.,0.,1.)
        grade=np.maximum((bias-intercept)/slope,0.)+1.e-6*np.clip(bias/1.8,0.,1.)
        r139=((vin-bias)**2)/4700.
        rms=lambda i:float(np.sqrt(np.trapezoid(i*i,t)/(t[-1]-t[0])))
        return dict(route=lead['candidate'],projection=lead['projection'],image_nH=lead_nH,
             body_return_nH=extra,profile=profile,D122_ref_V=anchor,D122_slope=slope,
             D122_clip_mA=1000.*max(grade),D122_uJ=1.e6*np.trapezoid(bias*grade,t),
             R139_W=max(r139),R139_uJ=1.e6*np.trapezoid(r139,t),Vbias=max(bias),Vrelease=max(gate),
             rise_us=rise,display_A=display,raw_min=min(raw),raw_max=max(raw),
             source_interval_us=t[-1]*1.e6,peak_F1=max(abs(actual)),peak_F101=max(abs(seriesA)),
             F101_RMS=rms(seriesA),F1_RMS=rms(actual),F101_800mA=.79-max(abs(seriesA)),
             F1_1800mA=1.79-max(abs(actual)),RMS_600mA=.59-rms(seriesA),
             D101_drop=max(node-blocked),D101_margin=.700-max(node-blocked),D101_720=.72-max(node-blocked),
             D101_rev=150.-max(blocked-node),protected_peak=max(out),VIN5_min=min(vin),
             VIN5_max_spare=16.-max(vin),VIN5_recommended=60.-max(vin),VIN5_absolute=65.-max(vin),
             VGS_Q121=max(abs(gate-en)),EN_to_return=min(en[above]),EN_to_VIN=min((vin-en)[above]),
             slew_up=slew.max(),slew_down=-slew.min(),off=bool(np.any(active<.5)),
             D103_spare=38.6-max(avalanche),D103_mJ=1000.*np.trapezoid(out*avalanche,t),
             D103_peak_W=max(out*avalanche),decision='HOLD')
    return solve(folder,source,fet,lead_nH+extra,clamp,z=z,wire=wire,bank=bank,
                 delay=delay,pulse=pulse,step=step,mode=mode,corner='A24',
                 adjust=adjust,observe=observe)


def cases(leads):
    for v,profile,extra,lead in product((24.,36.,40.,60.,101.,177.),PROFILES,(4.,24.),leads):
        yield lead,extra,profile,v,.1,0.,.025
    # Coarse and fine integrations at the vulnerable cable / rapid edge.
    for v,profile,lead in product((40.,101.,177.),('long','loss'),leads):
        yield lead,4.,profile,v,.1,0.,.005
    selected=next(t for t in leads if t['candidate']=='candidate')
    for v,profile,rise,display in product((14.,16.),PROFILES,(.1,20.,200.,500.,1000.,2000.),(0.,.75,.90)):
        yield selected,4.,profile,v,rise,display,.025 if rise<50. else .125 if rise<=500. else .25


def run(dest,scratch):
    leads=[r for r in get('tvslead',dest,'watch-')if r['width']=='0.8']
    require(len(leads)==2,'D105 geometry reference')
    output=[]
    for i,args in enumerate(cases(leads)):
        r=run_case(scratch/str(i),*args)
        output.append(r)
        print(i,r['route'],r['profile'],r['source'],r['VDS_V'],r['I_D105'],r['F101_800mA'],flush=True)
    write(dest/'watch-protected-HOLD.csv',output)


if __name__=='__main__':run(Path(sys.argv[1]),Path(sys.argv[2]))
