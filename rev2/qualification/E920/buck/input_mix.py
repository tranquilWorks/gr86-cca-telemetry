"""Mixed operating corners using fitted terminal matrices and full 3.46 V charge."""
from itertools import product,combinations
from pathlib import Path
import sys

from inlet import write,require
from input_tps import build,instrument
from input_watch import alarm,LEGS
from input_network import ports
from input_coupled import kernel,read_stats
import input_samples
import physical
import recorder


# Each named binary factor has a distinct nonzero column in a 64-run
# two-level orthogonal array. Every pair is observed 16 times in each
# direction. This does not exhaust all possible simultaneous extremes.
CHOICES={
    'topology':('hot','cold'),'divider_extreme':(-1,1),'reference_V':(.987,1.017),
    'fs_MHz':(.44,.56),'L_uH':(14.08,26.4),'SS_us':(9000.,13444.),'loop_factor':(.8,1.2),
    'TDK_uF':(13.2,102.96),'poly_uF':(128.,288.),'Cff_pF':(36.66,41.34),
    'Rpoly_plus_link_ohm':(.04418,.098),'forced_P_uF':(28.,68.64),'xu':(6.65,31.2),
    'yu':(376.,564.),'yy':(7.777,34.6632),'cap175':(7.7,34.32),'gpsC':(3.5,15.6),
    'anaC':(2.135,9.516),'ye':(.001,.080),'by':(.001,.010),'pe':(.001,.010),
    'digital_duty':(.55,.85),'sensorFactor':(0.,1.),'eff':(.80,.90),
    'branch':(False,True),'early':('1V8','slow'),'volts':(8.,16.),
    'switch':(570.,1090.),'loadC':(197.992,233.392),'filter':('short','resonant'),
    'phase':(0.,.5),'style':('hot','cold'),'late':(0,1)}
NETWORK='xu yu yy cap175 gpsC anaC ye by pe sensorFactor eff'.split()
PRIMARY='divider_extreme reference_V L_uH SS_us loop_factor TDK_uF poly_uF Cff_pF Rpoly_plus_link_ohm forced_P_uF digital_duty'.split()


def trials():
    # Direction and mask order are reproducible and avoid tying the
    # first two supply factors to each other.
    for index in range(64):
        spec={k:q[(index&(i+1)).bit_count()%2]for i,(k,q)in enumerate(CHOICES.items())}
        yield spec,index%3+1,'XHDN'[(index//3)%4],'pairwise'
    # Explicit 16.44 uF / 28 uF / 15.713 V case is exercised in addition
    # to both endpoint geometries. Use fitted damping and new PWM bounds.
    for label,line,f,p,n in product(('hot','cold'),(15.713,16.),(570.,1090.),(0.,.5),(1,2,3)):
        spec={k:q[0]for k,q in CHOICES.items()}
        spec.update(topology=label,volts=line,branch=True,switch=f,phase=p,xu=16.44,
                    sensorFactor=1.,filter='resonant',Rpoly_plus_link_ohm=.098)
        yield spec,n,'X','directed'


def run(dest,scratch,pilot):
    allcases=list(trials())
    for a,b in combinations(CHOICES,2):
        require({(x[a],x[b])for x,*_ in allcases[:64]}==set(product(CHOICES[a],CHOICES[b])),
                'factor coverage '+a+'/'+b)
    totals=[]
    for label in ('hot','cold'):
        p=ports(dest,label)
        base=recorder.harness
        jobs=[];data=[]
        with alarm(LEGS):
            kernel.cache_clear()
            for i,(spec,n,mode,tag)in enumerate(allcases):
                if spec['topology']!=label or (pilot and i not in (0,1,5,8,13,30,48,61,65,67,90)):continue
                case=(spec['early'],spec['branch'],spec['phase'],spec['volts'],spec['switch'],
                      spec['filter'],3.,25.,'none')
                d=scratch/label/str(len(jobs))
                q,r=build(p,d,case,spec['style'],spec['loadC'],spec['late'],spec['fs_MHz'])
                q['changes'].update((k,spec[k])for k in PRIMARY)
                q['network'].update((k,spec[k])for k in NETWORK)
                q.update(attempts=n,mode=mode)
                jobs.append(q)
                data.append(dict(index=i,target=tag,**{'set_'+k:v for k,v in spec.items()},**r))
            kernel.cache_clear()
        try:
            recorder.harness=lambda:instrument(p,base)
            records=physical.solve(scratch/label,jobs)
        finally:recorder.harness=base
        for i,(r,q)in enumerate(zip(data,records,strict=True)):
            d=scratch/label/str(i)
            r.update(input_samples.measurements(d,q))
            r.update(q)
            r.update(read_stats(d))
            totals.append(r)
    write(dest/'pwm-mix-HOLD.csv',totals)
    print('mixed',len(totals),sum(not r['conditional_screen']for r in totals),
          min(float(r['shunt_spare_mA'])for r in totals),
          min(float(r['minimum_guard_mV'])for r in totals))


if __name__=='__main__':run(Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3:]==['pilot'])
