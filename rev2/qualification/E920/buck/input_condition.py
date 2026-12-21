"""Bounded tracking before both capacitor banks and slower common-feed controls.

The split tracking controllers are ideal mathematical fixtures. Both remain
active throughout each rising edge. They do not represent either fitted IC.
Use a long plateau to expose ramps which only pass a short pulse through
charge storage. Keep the raw connector waveform and both branch loads.
"""
from pathlib import Path
from itertools import product
import sys,re
import numpy as np
from inlet import require,write
from input_check import get
import input_display as display
from input_display import protected

# Display insertion after Q1103 before C1102. Added R, A, V/us, mA, nF, pF.
STAGES={'sparse':(.1,.85,.00070,.30,10.,200.),
        'depleted':(.15,.835,.00045,.60,100.,400.),
        'quick':(.10,.88,.001,.30,100.,200.),
        'open':(.10,1.05,.00070,.30,10.,200.),
        'none':(0.,0.,0.,0.,0.,0.)}


def couple(orig,key,plateau):
    R,I,S,Q,C,p=STAGES[key]
    ledger={}
    def swap(*args,adjust,observe,**kwargs):
        def trial(s):
            s=adjust(s)
            def change(a,b):
                nonlocal s
                require(s.count(a)==1,'slew pair '+a)
                s=s.replace(a,b)
            line,=[q for q in s.splitlines()if q.startswith('VBAT BAT breturn PWL(')]
            a=line.split()
            t1=float(a[-6][:-1])
            t3=float(a[-2][:-1])+plateau-20.
            a[-4],a[-2]=f'{t1+plateau:.12g}u',f'{t3:.12g}u'
            change(line,' '.join(a))
            old,=[q for q in s.splitlines()if q.startswith('.tran ')]
            _,step,end,z,h=old.split()
            change(old,f'.tran {step} {float(end[:-1])+plateau-20.:.12g}u {z} {h}')
            if not S:return s
            change('Rdpass drect defuse ','Rdpass drect pre1101 ')
            change('Cd1102 defuse 0',f'''Bset 0 track1101 I={{clip(v(pre1101,track1101),-.05,{.010*S})}}
Cset track1101 0 10n
Rset track1101 0 1G
Bhyp pre1101 node1101 I={{clip(v(track1101,defuse)/{R},0,{I})}}
Vhyp node1101 defuse 0
Chyp pre1101 defuse {p}p
Cnew pre1101 0 {C}n
Bdrain pre1101 0 I={{{Q}m*clip(v(pre1101)/4.,0,1)}}
.nodeset v(track1101)=11.4 v(pre1101)=11.4
Cd1102 defuse 0''')
            pre=float(re.search(r'v\(defuse\)=([0-9.]+)',s).group(1))
            load=float(re.search(r'Bdisplay display_box 0 I=\{([.0-9]+)\*',s).group(1))
            for n in ('track1101','pre1101','defuse','dpost','display_box'):
                off=0. if n in ('track1101','pre1101')else R*load
                s=re.sub(rf'v\({n}\)=([0-9.]+)',lambda m:f'v({n})={(pre if not off else float(m.group(1)))-off:.10g}',s)
            # Reuse unreported diagnostic channels, retaining original
            # scopes for drect, dpost, the load, fuses and the two rails.
            change(' v(fused_12v) v(defuse) ',' v(pre1101) v(defuse) ')
            change(' v(ov_bad) v(clamp105) ',' i(vhyp) v(clamp105) ')
            return s
        def inspect(*a):
            z=observe(*a)
            t=a[0]
            require(t[-1]*1e6>=z['rise_us']*2.+plateau+119.99,'capture plateau')
            if S:
                amps=a[15]
                drop=a[20]-a[21]
                power=np.maximum(amps*drop,0.)
                require(max(amps)<=I+5.e-6 and min(amps)>=-5.e-6,'observed current')
                ledger.update(switch_A=max(amps),peak_drop=max(drop),reverse_V=-min(drop),
                       peak_W=max(power),loss_mJ=np.trapezoid(power,t)*1000.)
            else:ledger.update(switch_A=0.,peak_drop=0.,reverse_V=0.,peak_W=0.,loss_mJ=0.)
            return z
        return orig(*args,adjust=trial,observe=inspect,**kwargs)
    def transform(mode,kind,cap,tail):
        wired=display.fitter(swap,mode,kind,cap,tail,extra_mA=Q)
        def harness(*args,**kwargs):
            r=wired(*args,**kwargs)
            r.update(branch=key,stage_R=R,limit_A=I,slope=S,bias_mA=Q,pre_nF=C,
                     cross_pF=p,plateau_us=plateau,**ledger)
            return r
        return harness
    return transform


def cases(pilot):
    for profile,kind in (('full','hot'),('short','normal'),('fast','delay')):
        for key in STAGES:
            slow=key=='none'
            for rise,amps,cap,flat,dt in ((6000.,.7,120.,2000.,.5)if slow else (20.,.70,120.,20.,.025),
                                        (10000.,.75,120.,2000.,.5)if slow else(20.,.75,120.,20.,.025)):
                yield key,profile,kind,rise,amps,cap,flat,dt
            if pilot:continue
            if slow:
                for rise,amps in product((2000.,4000.,6000.,8000.,10000.,16000.),(.5,.7,.75)):
                    if (rise,amps)not in ((6000.,.7),(10000.,.75)):
                        yield key,profile,kind,rise,amps,120.,2000.,.5
                continue
            for rise in (20.,500.,2000.):
                for amps in (.5,.7,.75):
                    yield key,profile,kind,rise,amps,120.,8000.,.25
            for cap in (470.,1000.):
                yield key,profile,kind,20.,.7,cap,8000.,.25
            yield key,profile,kind,20.,.75,120.,20.,.005


def run(dest,scratch,pilot=False):
    lead=next(q for q in get('tvslead',dest,'watch-')if q['candidate']=='candidate')
    old=protected.solve
    rows=[]
    try:
        for key,profile,kind,rise,amps,cap,flat,dt in cases(pilot):
            select='native'if key=='none'else'main'
            protected.solve=couple(old,key,flat)(select,kind,cap,0.)
            q=protected.run_case(scratch/str(len(rows)),lead,4.,profile,16.,rise,amps,dt)
            print(len(rows),key,profile,rise,amps,cap,flat,*[round(q[k],5)for k in
                  ('raw_min','raw_max','peak_F101','F1101','peak_both','low_box','rms_1101','slew_up','peak_W')],flush=True)
            rows.append(q)
    finally:protected.solve=old
    write((scratch if pilot else dest)/'watch-condition-HOLD.csv',rows)


if __name__=='__main__':run(Path(sys.argv[1]),Path(sys.argv[2]),'pilot'in sys.argv[3:])
