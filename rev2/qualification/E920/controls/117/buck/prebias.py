"""Cross firmware startup and crank return under two comparator hypotheses."""
from itertools import product
from pathlib import Path
import sys
from comparison import table
from inlet import require,write
from physical import case,network,solve
import recorder


def scenarios(old):
    # Keep the E9.20 pre-correction late-recovery condition and the wider
    # bank, low-line, fast, slow, warm and cold challenges. 47 nF was also
    # explored. Its 2 kOhm discharge path is scaled with the capacitor.
    for tag,cs in (('control',22),('fitted',22),('alternate',47)):
        for esr,ss,x,coil,pf,line in product((.04418,.098),
                (9000.,11000.,12500.,13000.,13444.) if cs==22 else (19227.,20720.,23500.,26900.,28723.),
                (6.65,31.2),(14.08,26.4),(.001,.010),(8.,10.,16.)):
            if (tag=='fitted')==old:
                continue
            q=case(tag,'returnSlow',attempts=1,era=esr,P=68.64,ns=100,pwm=700,phase=.8,duty=.7,
                opts=dict(L_uH=coil,local_V=line,SS_us=ss,route_scale=1.,cap3_uF=173.206,poly_uF=288))
            q['card']=34.632
            q['network']=network(powerModel=6,xv=4.65,rtx=.03666,rxy=.141,xu=x,xe=.010,
                     pe=pf,gpsC=15.6,anaC=9.516,gpsR=.010,anaR=.96,
                     nH175=2,ohm175=.035,yu=564.,yy=36.2232,cap175=34.32)
            yield q


def run(dest,folder):
    original=recorder.harness
    rows=[]
    for old in (False,True):
        jobs=list(scenarios(old))
        def harness():
            s=original()
            assert s.count('const bool precharged=il<=0 && fb>=target;')==1
            assert s.count('ss*=exp(-T/44.);')==1
            if old:
                s=s.replace('const bool precharged=il<=0 && fb>=target;',
                            'const bool precharged=fb>=target;')
                s=s.replace('ss*=exp(-T/44.);','ss*=exp(-T/(c.tr>19000.?94.:44.));')
            return s
        try:
            recorder.harness=harness
            p=folder/('old' if old else 'current')
            data=solve(p,jobs)
        finally:
            recorder.harness=original
        for i,r in enumerate(data):
            q=table('runs',p/str(i))[0]
            rows.append(dict(study=r['group'],legacy_skip=old,local_V=q['VIN'],
                        L_uH=q['L_uH'],X_uF=r['xu'],ESR=r['ESR'],P_ESR=r['pe'],
                        SS_ms=q['ss_ms'],HS_off_floor=q['HS_off_floor'],
                        first_floor_CORE=q['first_floor_CORE'],first_floor_S=q['first_floor_S'],
                        first_floor_us=q['first_floor_us'],min_off_ns=q['min_off_ns'],
                        off_spare_ns=q['minimum_effective_off_spare_ns'],avg25_fall_mV=q['avg25_fall_mV'],
                        winding_A=q['peak_A'],shunt_A=q['all128_A'],PAST_spare_mV=r['minimum_guard_mV'],
                        return_valid_us=q['return_valid_us'],return_after_ms=q['traffic_after_return_ms'],
                        within=r['conditional_screen']))
    write(dest/'prebias-HOLD.csv',rows)


if __name__=='__main__':
    run(Path(sys.argv[1]),Path(sys.argv[2]))
