"""Independent source-storage and possible high-side reverse exposure screens."""
from itertools import groupby,product
import csv,lzma
from math import log
from simulate_reverse import HERE,read,write,require
from reduce import ARCHIVE

def capture(trans,marker):
    tail=[r for r in trans if float(r['us'])>=float(marker)-1.e-4 and int(r['state'])==0]
    def at(name):return next(r for r in tail if r['event']==name)
    values={}
    for label,event in [('stop','PWM_ENABLE'),('withdraw','RUN')]:
        row=at(event)
        for key in ('VIN','X','P','IL'):values[label+'_'+key]=row[key]
    return values

def check(out,raw,plan):
    # Keep the 12 fitted direct profiles separate from the imposed source.
    onset=read(HERE/'../../buck/watch-ingress-HOLD.csv')
    identity={(r['group'],r['row'])for r in onset}
    low=min(float(r['VIN5_V']) for r in onset)
    require(len(identity)==12 and 5.74<low<5.75,'cutoff observation')
    observations=[]
    for name,r in groupby(onset,lambda r:(r['group'],r['row'])):
        a=list(r);last=a[-1]
        observations.append(dict(group=name[0],row=name[1],samples=len(a),last_us=last['time_after_source_edge_us'],
             last_F1_V=last['F1_V'],min_local_V=min(float(x['VIN5_V'])for x in a),
             last_local_V=last['VIN5_V'],last_EN_V=last['EN_V'],last_enable=last['enabled']))
    write(out/'upstream-HOLD.csv',observations)
    storage=[]
    path=out/ARCHIVE if(out/ARCHIVE).is_file()else HERE/ARCHIVE
    with lzma.open(path,'rt')as f:
        records=[list(items)for _,items in groupby(csv.DictReader(f),lambda r:r['index'])]
    require(len(records)==len(raw),'source trajectories')
    for trial,row,points in zip(plan,raw,records,strict=True):
        initial=float(row['stop_VIN']); dip=.1 if trial['late'] else 5.
        start=float(row['run_us'])-float(row['pwm_us'])
        local=lambda us:max(dip,initial-us*(16.-dip)/1000.)
        close=float(row['withdraw_VIN'])
        require(abs(close-local(start))<.0001,'forced source interpolation')
        # Determine the draw that would first erase the local difference.
        # One profile simply fixes P at its positive guarded upper endpoint,
        # the other uses X+100 mV only at the recorded sample times.
        for profile in ('5V10','Xplus100'):
            mark=[(start+float(z['us']),5.10 if profile=='5V10'else float(z['X'])+.10)for z in points]
            for clamp in (.0,.45,.90):
                limit,age=min(((low+clamp-p)/t,t)for t,p in mark)
                forced=max(p-local(t)-clamp for t,p in mark)
                for c_uF in (4.46,7.805,8.575,22.30):
                    storage.append(dict(index=trial['index'],ref=trial['ref'],label=trial['name'],
                        plateau_V=dip,VIN_at_PWM_V=initial,P_at_RUN_V=row['withdraw_P'],VIN_at_RUN_V=close,
                        actual_order_model_V=float(row['withdraw_P'])-close,starting_V=low,
                        capacitance_uF=c_uF,loss_limit_uC=c_uF*max(0.,low-5.10),
                        diode_V=clamp,test=profile,forced_excess_V=forced,
                        latest_constant_mA=1000.*limit*c_uF,critical_us=age))
    require(len(storage)==len(raw)*24,'storage scope')
    write(out/'upstream-limit-HOLD.csv',storage)
    # Pure fixed-port RL thought experiment. A positive value is a
    # charge sent to the input. No assertion of an actual MOSFET curve.
    pressure=[]
    for p,vin,l,r,vf in product((3.1,3.8,4.5),(0.1,3.57,5.),(14.08,22.,26.4),(.025,.100,.25),(.35,.7,1.)):
        eps=p-vin-vf
        def age(i):return -l/r*log(1.-i*r/eps) if eps>i*r else ''
        pressure.append(dict(fixed_P_V=p,fixed_VIN_V=vin,L_uH=l,path_ohm=r,diode_V=vf,
           excess_V=eps,initial_A_us=max(eps/l,0.),to_100mA_us=age(.1),to_930mA_us=age(.930),to_1250mA_us=age(1.25)))
    write(out/'upstream-RL-HOLD.csv',pressure)
    return storage
