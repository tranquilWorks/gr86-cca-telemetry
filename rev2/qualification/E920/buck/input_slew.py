"""Hypothetical current and positive slew regulation after D103, before C103.

The pilot models a continuously tracking positive ramp, even after startup.
There is no claim that any specific current-limiting switch behaves this way.
The existing C103, R109, R110 and input bank remain on the downstream side.
"""
from itertools import product
from pathlib import Path
import sys
import numpy as np
import input_protected as protected
from inlet import require,write
from input_check import get

# Resistance, static current threshold, continuously enforced ideal
# reference slope (0 bypasses), quiescent current, input and feedthrough.
BUDGET={
    'current':(.15,.61,0.,.3,100.,200.),
    'fast':(.15,.70,0.,.3,100.,200.),
    'track':(.15,.70,.008,.3,100.,200.),
    'slow':(.15,.70,.004,.3,100.,200.),
    'low':(.30,.61,.008,.6,156.,400.),
    'high':(.10,.77,.016,.6,156.,400.),
}
POWER={'lower':.38*5.1/.9,'ramp':1.15,'full':6.02875}


def augment(s,name):
    R,I,S,Q,C,passage=BUDGET[name]
    def sub(key,x):
        nonlocal s
        require(s.count(key)==1,'post-clamp trial')
        s=s.replace(key,x)
    # Model 10 nF against a 1 S saturating drive. It follows a decline
    # with a 10 ns pole until the 50 mA bound, no credit for slowing falls.
    drive='reference' if S else 'PROTECTED_12V'
    command=''if not S else f'''
Bpilot 0 reference I={{clip(v(PROTECTED_12V,reference),-.05,{.010*S})}}
Cpilot reference 0 10n
Rpilot reference 0 1G
.nodeset v(reference)=11.8'''
    deck=f'''Centry PROTECTED_12V 0 {C}n
Bstandby PROTECTED_12V 0 I={{{Q}m*clip(v(PROTECTED_12V)/4.,0,1)}}
Bswitch PROTECTED_12V addpass I={{clip(v({drive},filtered)/{R},0,{I})}}
Cfeed PROTECTED_12V addpass {passage}p
Vseries addpass filtered 0
.nodeset v(filtered)=11.53 v(addpass)=11.53 v(bias)=10.9 v(release)=7.15 v(active)=1
{command}'''
    sub('R109 PROTECTED_12V BUCK_FEED','R109 filtered BUCK_FEED')
    sub('C103 PROTECTED_12V 0',deck+'\nC103 filtered 0')
    return s


def model(transport,name,power,tail):
    def branch(*args,adjust,observe,**kwargs):
        def change(s):
            s=augment(adjust(s),name)
            # Seed only the algebraic search. These nodes remain solved
            # from KCL, with no imposed voltage at the start of the edge.
            rough=POWER[power]/11.6+.012
            source=11.81-.30*rough
            target=source-BUDGET[name][0]*rough
            for node,val in (('PROTECTED_12V',source),('reference',source),
                             ('filtered',target),('addpass',target),('vin5',target-.038*rough)):
                import re
                s=re.sub(rf'v\({node}\)=[0-9.]+',f'v({node})={val:.10g}',s)
            require(s.count('6.02875/max(3.5,v(VIN5))')==1,'power template')
            s=s.replace('6.02875/max(3.5,v(VIN5))',f'{POWER[power]}/max(3.5,v(VIN5))')
            if tail:
                original,=[line for line in s.splitlines()if line.startswith('.tran ')]
                _,step,start,z,maximum=original.split()
                s=s.replace(original,f'.tran {step} {float(start[:-1])+tail:.12g}u {z} {maximum}')
            require(s.count('v(vcap) i(vsnub)')==1,'pin capture')
            return s.replace('v(vcap) i(vsnub)','v(filtered) i(vseries)')
        def capture(*a):
            result=observe(*a)
            t,raw,blocked,out,vin,_,_,_,_,_,_,_,_,_,_,_,_,filtered,current,*_=a
            dv=out-filtered
            heat=np.maximum(0.,dv*current)
            R,I,S,Q,C,passage=BUDGET[name]
            result.update(name=name,stage_R=R,ceiling_A=I,slope=S,quiescent_mA=Q,
               Cin_nF=C,feed_pF=passage,load=power,demand_W=POWER[power],tail_us=tail,
               initial_VIN=vin[0],final_VIN=vin[-1],series_abs=max(abs(dv)),
               gate_peak=max(current),gate_reverse=min(current),
               terminal_W=max(heat),terminal_mJ=1.e3*np.trapezoid(heat,t),pin_max=max(out))
            return result
        r=transport(*args,adjust=change,observe=capture,**kwargs)
        keys='''name stage_R ceiling_A slope quiescent_mA Cin_nF feed_pF load demand_W source
          profile rise_us display_A step_us tail_us lead_nH projection raw_min raw_max
          initial_VIN final_VIN VIN5_min peak_U121 F101_800mA peak_F101 F1_1800mA peak_F1 F1_RMS
          RMS_600mA F101_RMS F101_A2s source_interval_us D101_drop D101_margin D101_rev
          slew_up slew_down EN_abs off series_abs pin_max terminal_W terminal_mJ
          gate_peak gate_reverse decision'''.split()
        return {k:r[k]for k in keys}
    return branch


def challenges(pilot=False):
    for name,profile,power in product(BUDGET,('short','fast','loss','full'),POWER):
        yield name,profile,power,16.,20.,.90,.025,0.
        if pilot:continue
        yield name,profile,power,16.,200.,.75,.125,0.
        yield name,profile,power,16.,500.,.90,.125,0.
        if profile in ('loss','full'):
            yield name,profile,power,14.,20.,.90,.025,0.
            yield name,profile,power,16.,20.,.90,.005,0.
            yield name,profile,power,16.,20.,.90,.1,1500.


def run(dest,scratch,pilot=False):
    lead=next(t for t in get('tvslead',dest,'watch-')if t['candidate']=='candidate')
    old=protected.solve
    out=[]
    try:
        for name,profile,power,v,rise,display,dt,tail in challenges(pilot):
            protected.solve=model(old,name,power,tail)
            q=protected.run_case(scratch/name/str(len(out)),lead,4.,profile,v,rise,display,dt)
            print(name,profile,power,rise,*[round(q[k],5)for k in ('raw_min','raw_max','peak_F101','F101_RMS',
                    'VIN5_min','slew_up','terminal_W')],flush=True)
            out.append(q)
    finally:protected.solve=old
    write((scratch if pilot else dest)/'watch-follow-HOLD.csv',out)

if __name__=='__main__':run(Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3:]==['pilot'])
