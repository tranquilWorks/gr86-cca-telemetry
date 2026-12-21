"""Explicit T-X and X-Y networks with a separately checked current budget.

Power model 0 retains the earlier forced-current loads. 1 is a constant
upper bound from the guarded input voltages. 2 uses measured voltage with
a 25 us filter as a cross-check, never as a replacement for the bound.
"""
import csv
from itertools import product
from pathlib import Path
import sys

from inlet import HERE,require,write
import recorder


def network(*,rtx=.041,rxy=.206,xu=16.44,yu=376.,yy=8.127,xe=.010,ye=.040,
            pe=.005,by=.003,xv=4.84,yv=4.67,eff=.80,currentError=.010,
            cap175=7.7,nH175=8.,ohm175=.040,sensorFactor=1.,logicExtra=.003,
            backupExtra=.000004,powerModel=1,gpsC=0.,anaC=0.,gpsR=.010,anaR=1.):
    # Field order matches the optional terminal block in switched.cpp.
    return dict(rtx=rtx,rxy=rxy,xu=xu,yu=yu,yy=yy,xe=xe,ye=ye,pe=pe,by=by,
                xv=xv,yv=yv,eff=eff,currentError=currentError,cap175=cap175,nH175=nH175,
                ohm175=ohm175,sensorFactor=sensorFactor,logicExtra=logicExtra,
                backupExtra=backupExtra,powerModel=powerModel,
                gpsC=gpsC,anaC=anaC,gpsR=gpsR,anaR=anaR)


def case(group,source='hot16',attempts=3,mode='X',P=28.,era=.065,ns=100,
         pwm=460,phase=.5,duty=.55,opts=None,**net):
    changes=dict(forced_P_uF=P,Rpoly_plus_link_ohm=era,maxstep_us=ns/1000,
                  digital_duty=duty,pwm_kHz=pwm,phase_cycles=phase)
    job=recorder.case(source,attempts,mode,**dict(changes,**(opts or {})))
    job['network']=network(**net)
    job['group']=group
    return job


def decision(r):
    measures=['raw128_A','inclusive128_A','cycle128_A','sd128_A','write128_A',
              'core128_A','peak151_A','peak175_A','demand_minX','demand_minY']
    if not all(0<=float(r[k])<100 for k in measures):
        return False
    if not recorder.good(r):
        return False
    if int(r['powerModel'])==6 and not (
            float(r['regulated_X'])>=4.87 and float(r['GPS_min'])>=4.83 and
            float(r['U1401_min'])>=4.68 and float(r['startup_Y'])>=4.58 and
            float(r['KCL_nA'])<10 and float(r['analog_min'])>=4.65):
        return False
    return (float(r['demand_minX'])>=4.84+.03 and float(r['demand_minY'])>=4.67+.03
            and .042*float(r['raw128_A'])**2<=.1625
            and .159*float(r['peak151_A'])**2<=.1625
            and .035*float(r['peak175_A'])**2<=.1625)


def solve(folder,jobs):
    rows=recorder.solve(folder,recorder.compile_sim(folder),jobs)
    data=[]
    for case,r in zip(jobs,rows,strict=True):
        q=case['changes']
        data.append(dict(group=case['group'],**case['network'],
                P_uF=q['forced_P_uF'],rail_options=' '.join(str(k)+'='+str(v) for k,v in q.items()
                         if k not in ('forced_P_uF','Rpoly_plus_link_ohm','maxstep_us',
                                      'digital_duty','pwm_kHz','phase_cycles')),
                shunt_spare_mA=930-1000*float(r['inclusive128_A']),
                winding_spare_mA=1250-1000*float(r['IL_high_A']),
                X_spare_mV=1000*(float(r['demand_minX'])-4.84)-30,
                Y_spare_mV=1000*(float(r['demand_minY'])-4.67)-30,
                R128_bound_mW=42*float(r['raw128_A'])**2,
                R151_bound_mW=159*float(r['peak151_A'])**2,
                R176_bound_mW=35*float(r['peak175_A'])**2,
                R128_125C_spare_mW=112.5-42*float(r['raw128_A'])**2,
                R151_125C_spare_mW=112.5-159*float(r['peak151_A'])**2,
                R176_125C_spare_mW=141.17647-35*float(r['peak175_A'])**2,
                conditional_screen=decision(dict(r,**case['network'])),**r))
    return data


def regression():
    # Reapply the independent stimulus. E919 uses the historical winding,
    # charge and Y network and no new 3 mA logic allocation. Preserve the
    # proposed damping on the same winding and a true E920 row separately.
    for l,x,p,ns in ((.025,6.65,28,5),(.025,16.44,28,5),(.022,16.44,28,10),
                     (.022,16.44,28,5),(.022,16.44,35,5)):
        yield case('historical',P=p,ns=ns,pwm=360,rtx=l,rxy=.259,xu=x,
                cap175=0,logicExtra=0,backupExtra=0,
                opts=dict(L_uH=11.52,cap3_uF=161.957,wait=90,Cff_pF=64.6))
    for p in (28,35):
        for ns in (10,5):
            for f in (360,460,580,700):
                yield case('independent',P=p,ns=ns,pwm=f)
    for attempt in (1,2,3):
        for f in (460,580,700):
            yield case('seated',attempts=attempt,ns=25,pwm=f)
    for l,y,z,ex in product((.03666,.04534),(.141,.23),(6.65,31.2),(.001,.010)):
        for yy,cap in ((8.127,7.7),(36.2232,34.32)):
            yield case('damping',attempts=1,ns=25,pwm=460,rtx=l,rxy=y,xu=z,xe=ex,yy=yy,cap175=cap)
    for cap,n,r,f in product((7.7,34.32),(2.,8.,16.),(.003,.035,.065),(460,580,700)):
        yield case('undamped' if r==.003 else 'remote',attempts=1,
                   ns=25,pwm=f,rtx=.03666,rxy=.141,xu=6.65,xe=.001,
                   cap175=cap,nH175=n,ohm175=r,era=.098,opts=dict(cap3_uF=173.206))
        if r!=.003:
            yield case('integrated',attempts=1,ns=25,pwm=f,rtx=.03666,rxy=.141,
                       xu=6.65,xe=.001,cap175=cap,nH175=n,ohm175=r,era=.098,
                       gpsC=3.5,anaC=2.135,gpsR=.1055,anaR=1.1,powerModel=6,xv=4.65,opts=dict(cap3_uF=173.206))


def run(dest,folder):
    write(dest/'physical-HOLD.csv',solve(folder,list(regression())))


if __name__=='__main__':
    run(Path(sys.argv[1]),Path(sys.argv[2]))
