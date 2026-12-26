"""Directed switched EN→U405 input recovery under early and late startup."""
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory
import csv
import sys

from inlet import HERE,require
from run_filter import consume
from gps_clock import Q,BASE


FIELDS=('en1500','en2000','after1500','after2000','point1500','point2000')


def adapt(source):
    import input_resistance
    source=input_resistance.adapt(source)
    def patch(old,new):
        nonlocal source
        require(source.count(old)==1,'late timing hook '+old)
        source=source.replace(old,new)
    patch('static double leadDuration,', 'static double tailV[6],leadDuration,')
    patch('w.r408=r415;', 'for(auto &q:tailV) {q=1.e3;} w.r408=r415;')
    patch('double through=abs(w.actual415);',r'''
                    if(begin409>=0.){
                        // In each interval w.pin408 refers to its end.
                        const double dt=t+subtime+h-begin409;
                        const double t0=dt+lat409;
                        const double ts=dt-span409;
                        for(int j=0;j<=1;++j) {
                            const double b=j?2000.:1500.;
                            if(t0>=b){
                                tailV[j]=min(tailV[j],w.pin408);
                                if(tailV[4+j]>100.)tailV[4+j]=w.pin408;
                            }
                            if(ts>=b)tailV[2+j]=min(tailV[2+j],w.pin408);
                        }
                    }
                    double through=abs(w.actual415);''')
    patch('<<launched-forcedSensor<<"\\n";', '''<<launched-forcedSensor;
            for(auto value:tailV)out<<","<<value;
            out<<"\\n";''')
    return source


def config(index,period):
    # Leave input_resistance.py's overlap, raw-lead and pressure
    # cases intact. Assume full 0→3.78 V refill at both wake events.
    for stage in (1,2):
        for lag in (0.,425.,500.,650.,1400.,1500.):
            for r,c,e,d,l in ((3.,7.70,.002,.002,.002),
                              (3.70,34.32,.120,.180,.016),
                              (3.90,34.32,.120,.180,.016)):
                for peak in (.500,.525):
                    amp=peak-BASE
                    yield dict(stage=stage,gap_us=0. if stage==1 else 1.e4,lag_us=lag,
                       span_us=Q/amp,extra_A=amp,R415=r,C408=c,ESR408=e,gate=2,
                       tail_us=2150.,initial_A=amp,initial_us=0.,C411=c,ESR411=d,
                       L411_uH=l,socket_tail_us=25.,raw_lead_us=25. if stage==1 else 0.)


def reports(i,folder,period):
    with (folder/'409-trace').open()as stream:
        for index,(line,case)in enumerate(zip(csv.reader(stream),config(i,period),strict=True)):
            k,beg,shunt,load,when,il,x,y,g,err,dose,start,pin,tail,amps,loss,cpu,*samples=map(float,line)
            lag=case['lag_us']
            lead=cpu-beg+lag if case['stage']==1 else beg-lag-case['gap_us']
            require(k==index and err<1.e-8 and abs(dose-Q)<1.e-5 and
                    abs(lead-case['raw_lead_us'])<=period+1.e-5,'activation and charge')
            pressure=case['R415']>3.7 or lag+case['span_us']>500. or case['extra_A']>.476
            hard=min(samples)>4.60
            # The separate transient guard is left intact on the original
            # switched study. Record both absolute and guarded margins here.
            yield dict(trial=i,index=index,**case,relative_us=lead,start_V=start,
                pin_min_V=pin,post_onset2000_V=tail,**dict(zip(FIELDS,samples,strict=True)),
                inclusive128_A=shunt,load_A=load,current_spare_mA=(.930-max(shunt,load))*1.e3,
                inductor_A=il,X_V=x,Y_V=y,source_mV=g*1.e3,R415_peak=amps,energy_uJ=loss,
                residual_nA=err*1.e9,charge_uC=dose,pressure=pressure,
                recovery_mV=1.e3*(min(samples)-4.60),above460=hard,
                within=(max(shunt,load)<=.930 and il<=1.25 and
                        min(x-4.87,y-4.70,g,pin-2.72,min(samples)-4.62)>0.))


def integrate(folder):
    import input_tps
    import input_resistance as prior
    a=prior.input_refill.arm
    slot=a.slot
    old=slot.build,slot.instrument,a.input_launch.PROFILES,prior.config
    for name in ('native','terminals','returns'):
        supply=HERE/('pwm80-'+name+'-HOLD.csv')
        (folder/('pwm-'+name+'-HOLD.csv')).write_bytes(supply.read_bytes())
    scratch=folder/'switched'
    scratch.mkdir()
    try:
        slot.build=prior.build
        prior.config=config
        slot.instrument=lambda p,base:adapt(a.instrument(p,base))
        a.input_launch.PROFILES=dict(old[2],**a.input_ft.TESTS)
        data=slot.solve(folder,scratch,'hot',prior.cases,False)
        result=[]
        for i,(r,trial) in enumerate(zip(data,prior.cases('hot'),strict=True)):
            require(abs(float(r['logicExtra'])-.0043)<1.e-9,'overlap guard')
            result.extend(reports(i,scratch/str(i),1./trial[4]))
        return result
    finally:
        slot.build,slot.instrument,a.input_launch.PROFILES,prior.config=old


def inspect(rows):
    require(len(rows)==216,'late switched cases')
    primary=0
    for idx,(q,(i,cfg))in enumerate(zip(rows,product(range(3),config(0,0)),strict=True)):
        f=lambda k:float(q[k])
        require(f('trial')==i and f('index')==idx%72 and
                all(abs(f(k)-v)<1.e-6 for k,v in cfg.items()),'late case identity')
        raw=min(f(k)for k in FIELDS)
        require(f('en1500')<=min(f('point1500'),f('en2000')) and
             f('en2000')<=f('point2000') and f('after1500')<=f('after2000') and
             2.7<raw<5.11 and abs(1000.*(raw-4.60)-f('recovery_mV'))<1.e-4 and
             abs(f('charge_uC')-Q)<1.e-5 and f('residual_nA')<10.,'actual recovery')
        design=f('R415')<=3.7 and f('lag_us')+f('span_us')<=500. and f('extra_A')<=.476
        accept=max(f('inclusive128_A'),f('load_A'))<=.930 and f('inductor_A')<=1.25 and min(
             f('X_V')-4.87,f('Y_V')-4.70,f('source_mV'),f('pin_min_V')-2.72,raw-4.62)>0.
        require(q['pressure']==str(not design) and q['within']==str(accept) and
                q['above460']==str(raw>4.60) and (accept or not design),'signed timing')
        primary+=int(design)
    # A delayed burst can fall between the original two checkpoint samples.
    hidden=[q for q in rows if q['above460']=='False' and
            min(float(q[k])for k in ('point1500','point2000'))>4.60 and
            float(q['extra_A'])<.476 and float(q['R415'])<=3.70]
    require(primary==24 and len(hidden)==12 and all(float(q['lag_us'])==1500.
            for q in hidden) and min(float(q['en1500'])for q in hidden)<3.7,
            'late charge and checkpoint-only controls')


def quick():
    with (HERE/'sensor-gps-late-HOLD.csv').open()as f:rows=list(csv.DictReader(f))
    inspect(rows)
    for k,v in (('pressure','True'),('charge_uC','1'),('point1500','3.9'),('en1500','0.'),
              ('inclusive128_A','.931')):
        try:inspect([{**rows[0],k:v},*rows[1:]])
        except ValueError:pass
        else:require(False,'unrejected rail '+k)
    tested=[q for q in rows if q['pressure']=='False']
    print('Switched EN clock',len(tested),min(float(q['recovery_mV'])for q in tested),
          'mV, pressure misses',sum(r['above460']=='False'for r in rows))


if __name__=='__main__':
    require(sys.argv[1:]in([],['--write']),'unexpected option')
    with TemporaryDirectory()as path:
        consume('gps-late',integrate(Path(path)),sys.argv[1:]==['--write'])
    quick()
