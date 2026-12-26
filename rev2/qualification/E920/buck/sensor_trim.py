"""Hold route, aging and bank C fixed while challenging the lower trim."""
from itertools import product
from pathlib import Path
import sys
import csv
from inlet import HERE,require
from run_filter import consume


def rows(tag):
    with (HERE/(tag+'-HOLD.csv')).open()as stream:
        return list(csv.DictReader(stream))


TRIM=((5,13.3),(5,13.5),(5,13.6),(5,13.7),(5,14.3),(2,13.3),(2,13.9),(2,14.),(2,14.1),(2,14.3))
TRIM=tuple((top,r,25,.001) for top,r in TRIM)+(
          (2,14.2,25,.001),(2,14.3,10,.001),(2,14.3,10,.0005))
DRIFTS=(1,2,3,6)


def run(ctl):
    from port_path import read
    raw=read('foil',HERE)
    paths={label:{q['pin']:float(q['transfer_mOhm'])*.001
                  for q in raw if q['case']==label and q['pin']==q['other']}
           for label in ('nominal','thin','fine')}
    copper=ctl.terminals(paths)
    for (top,trim,ppm,initial),n in product(TRIM,DRIFTS):
        cohort=[r for r in ctl.controls(copper,[(trim,n,.05,.05,top,ppm,initial)])if r['nominal_bank_uF']==100.]
        require(len(cohort)==96,'unbalanced controls')
        worst_lo=min(cohort,key=lambda r:r['low_V'])
        worst_hi=max(cohort,key=lambda r:r['high_V'])
        yield dict(R1404=trim,rt_ppm=ppm,initial=initial,top_ppm=top,drifts=n,add_ohm=.05,copper_ohm=.05,tested=len(cohort),
             min_V=worst_lo['min_V'],max_V=worst_hi['max_V'],low_V=worst_lo['low_V'],
             high_V=worst_hi['high_V'],low_mV=(worst_lo['low_V']-4.905)*1.e3,
             high_mV=(5.095-worst_hi['high_V'])*1.e3,
             misses=sum(not r['with_5mV_reserve']for r in cohort),
             local_input_peak_A=max(r['peak_drive_A']for r in cohort),
             local_input_min_A=min(r['min_drive_A']for r in cohort),
             low_index=cohort.index(worst_lo),high_index=cohort.index(worst_hi))


def inspect(test,base):
    require(len(base)==1248 and len(test)==len(TRIM)*len(DRIFTS),'trim coverage')
    for ((top,trim,ppm,initial),n),z in zip(product(TRIM,DRIFTS),test,strict=True):
        f=lambda k:float(z[k])
        low=(f('low_V')-4.905)*1.e3
        high=(5.095-f('high_V'))*1.e3
        require(f('top_ppm')==top and f('rt_ppm')==ppm and f('initial')==initial and (f('R1404'),f('drifts'),f('tested'),f('add_ohm'),f('copper_ohm'))==
                (trim,n,96.,.05,.05) and abs(f('low_mV')-low)<1.e-4 and
                abs(f('high_mV')-high)<1.e-4 and (f('misses')==0)==(min(low,high)>=-1.e-6),
                'resistor and guard')
        if trim==13.3 and top==5 and n==2:
            require(.423<high<.425 and 3.27<low<3.29,'prior endpoints')
        if top==2 and (trim==14. or initial==.0005):
            pick=[r for r in base if float(r['R1404'])==trim and float(r['drifts'])==n
                  and float(r['initial'])==initial and float(r['rt_ppm'])==ppm
                  and float(r['nominal_bank_uF'])==100.]
            require(len(pick)==96 and all(int(r['top_ppm'])==top for r in pick)
                    and min(float(q['low_V'])for q in pick)==f('low_V')
                    and max(float(q['high_V'])for q in pick)==f('high_V')
                    and sum(q['with_5mV_reserve']=='False' for q in pick)==f('misses')
                    and (n>2 or f('misses')==0),'installed endpoint replay')
        if top==5 and trim==14.3 and n>=2:
            require(min(low,high)<0. and f('misses')>0,'old trim adverse disappeared')
    witness=[r for r in base if float(r['R1404'])==14.3 and r['top_ppm']=='5']
    require(len(witness)==96 and all(float(r['additional_abs'])==0. and
            float(r['external_trace'])==0. for r in witness) and
            .019<min(float(r['raw_guard_mV'])-5. for r in witness)<.021,
            'zero copper witness')


def check():
    t=rows('sensor-trim')
    base=rows('watch-oil-compare')
    inspect(t,base)
    for idx,key,value in ((0,'low_V','4.902'),(-1,'misses','0'),(0,'drifts','2')):
        obj=t[idx]
        prior=obj[key]
        obj[key]=value
        try:inspect(t,base)
        except ValueError:pass
        else:require(False,'missed trim '+key)
        finally:obj[key]=prior


if __name__=='__main__':
    import input_tps
    import input_sensorac
    require(sys.argv[1:]in([],['--write']),'trim options')
    output=[]
    for item in run(input_sensorac):
        print(item['R1404'],item['drifts'],item['misses'],item['low_mV'],item['high_mV'],flush=True)
        output.append(item)
    consume('trim',output,sys.argv[1:]==['--write'])
    check()
