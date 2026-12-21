"""Necessary tests for additional raw input impedance. All substitutions are off-board pilots."""
from itertools import product
from pathlib import Path
import sys
import numpy as np
import input_protected as protected
from inlet import require,write
from input_check import get

# Proposal at Q101.D, after D105 and before the switch. Finite resistance in
# every case. Optimistic ideal active branch has no delay or power budget.
CHANGES={
    'bare':(0.,0.,0.,0.),
    'Rm':(.56,0.,0.,0.),
    'R':(1.2,0.,0.,0.),
    'Rh':(2.2,0.,0.,0.),
    'L22':(.08,22.,0.,0.),
    'L100':(.16,100.,0.,0.),
    'L1000':(.56,1000.,0.,0.),
    'L4700':(.56,4700.,0.,0.),
    'ideal':(.08,0.,.7,0.),
    'cap':(.08,0.,.7,200.),
    'guard':(.08,0.,.61,200.),
}

def solver(inject,name,tail):
    R,L,I,C=CHANGES[name]
    def solve(*args,adjust,observe,**kwargs):
        def source(s):
            s=adjust(s)
            def sub(key,value):
                nonlocal s
                require(s.count(key)==1,'mitigation fixture')
                s=s.replace(key,value)
            if tail:
                line,=[x for x in s.splitlines()if x.startswith('.tran ')]
                op,step,t0,a,b=line.split()
                sub(line,f'{op} {step} {float(t0[:-1])+tail:.12g}u {a} {b}')
            if not R:
                return s.replace('v(vcap) i(vsnub)','v(REV_BLOCKED_12V) i(vsnub)')
            if I:
                require(L==0,'pass model')
                arm=f'Bnew REV_BLOCKED_12V qlimit I={{min({I},v(REV_BLOCKED_12V,qlimit)/{R})}}'
                if C:arm+=f'\nCnew REV_BLOCKED_12V qlimit {C}p'
            elif L:
                arm=f'Rnew REV_BLOCKED_12V qnew {R}\nLnew qnew qlimit {L}u'
            else:arm=f'Rnew REV_BLOCKED_12V qlimit {R}'
            sub('VQ101 REV_BLOCKED_12V qdrain 0',arm+'\nVQ101 qlimit qdrain 0')
            sub('v(vcap) i(vsnub)','v(qlimit) i(vsnub)')
            return s
        def read(*a):
            result=observe(*a)
            t,raw,blocked,out,vin,vgs,bias,gate,sense,en,active,seriesA,avalanche,stage,fet,ov,tvs,limited,*_=a
            dv=blocked-limited
            loss=np.maximum(0.,(np.minimum(I,dv/R)*dv if I else R*fet**2))
            result.update(name=name,added_R=R,added_L=L,limiter=I,pass_pF=C,series_abs=max(abs(dv)),
               series_forward=max(dv),reserve_series_60=60.-max(abs(dv)),
               terminal_W=max(loss),terminal_mJ=1.e3*np.trapezoid(loss,t),
               trench_VDS=max(limited-out),Q101_200=200.-max(limited-out),
               addition_peak=max(abs(fet)),min0=vin[0],F1010=seriesA[0],F10=raw[0])
            result.update(tail_us=tail,final_VIN=vin[-1],final_F1=raw[-1],
                 below_10_us=1.e6*np.trapezoid((vin<10.).astype(float),t),
                 ring_rms_V=float(np.std(vin[t>=t[-1]-.25*(t[-1]-t[0])])))
            # The existing protection deck's VC probe now measures the
            # insertion node. Exclude statistics which assumed it was a
            # snubber, or used raw TVS voltage as the Q101 drain.
            return result
        result=inject(*args,adjust=source,observe=read,**kwargs)
        controls='''name added_R added_L limiter pass_pF source profile rise_us display_A step_us
                tail_us source_interval_us lead_nH projection F10 F1010 min0 raw_min raw_max
                VIN5_min peak_U121 below_10_us F101_800mA peak_F101 F1_1800mA peak_F1 F1_RMS
                RMS_600mA F101_RMS F101_A2s D101_drop D101_margin D101_rev slew_up slew_down EN_abs
                off series_abs series_forward reserve_series_60 terminal_W terminal_mJ addition_peak
                trench_VDS Q101_200 final_VIN final_F1 ring_rms_V decision'''.split()
        return {k:result[k]for k in controls}
    return solve

def cases(pilot=False):
    for name in CHANGES:
        if pilot:
            for profile in ('full','loss'):yield name,profile,16.,20.,.90,.025,0.
            continue
        for profile,rise,display in product(('short','full','fast','loss'),(20.,200.,500.,1000.),(.75,.90)):
            yield name,profile,16.,rise,display,.025 if rise==20. else .125 if rise<=500. else .25,0.
        # Challenge the first-order estimate and the return to normal
        # independently with the 20 us edge at five times finer resolution.
        for profile in ('full','loss'):
            yield name,profile,16.,20.,.90,.005,0.
            yield name,profile,14.,20.,.90,.025,0.
            # Require a lower-frequency tail when added inductance can
            # move energy out of the short event window.
            yield name,profile,16.,20.,.90,.1,8000.


def run(dest,scratch,pilot=False):
    lead=next(t for t in get('tvslead',dest,'watch-')if t['candidate']=='candidate')
    old=protected.solve
    out=[]
    try:
        for name,profile,v,rise,display,dt,tail in cases(pilot):
            protected.solve=solver(old,name,tail)
            folder=scratch/name/str(len(out))
            q=protected.run_case(folder,lead,4.,profile,v,rise,display,dt)
            print(name,profile,rise,*[round(q[k],4)for k in ('raw_min','raw_max','peak_F101','F101_RMS',
                    'VIN5_min','slew_up','F1010','series_abs')],flush=True)
            out.append(q)
    finally:protected.solve=old
    write((scratch if pilot else dest)/'watch-guard-HOLD.csv',out)

if __name__=='__main__':run(Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3:]==['pilot'])
