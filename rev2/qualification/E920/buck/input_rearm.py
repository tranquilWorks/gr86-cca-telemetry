"""Exercise independent CORE withdrawal with a charged processor rail."""
from itertools import product
from pathlib import Path
import sys
from inlet import write,require
import input_tps as tps
import input_socket as slot
import input_launch
import input_ft
import recorder


def instrument(p,base):
    s=tps.instrument(p,base)
    def edit(a,b):
        nonlocal s
        require(s.count(a)==1,('shunt harness',a,s.count(a)))
        s=s.replace(a,b)
    edit("static double latency,","static double holdPG,dwellPG,runAt,forcedSensor; static int physicalDip; static double latency,")
    edit('    Files logs(argv[2]);','''
    ifstream tx(string(argv[2])+"/shunt");
    if(!(tx>>holdPG>>dwellPG>>runAt>>oilPolicy>>physicalDip>>oilPower))
        throw runtime_error("PG event");
    forcedSensor=-1.;
    Files logs(argv[2]);''')
    edit('bool nextCore=run && three>=pgFraction*c.rise3 && pg;',
         '''if(lastEnable==0 && t-lastOn>=c.wait && forcedSensor<0.)forcedSensor=t;
        bool tripStage=forcedSensor>=0. && lastEnable<attempts-1;
        bool pull=tripStage && t-forcedSensor<holdPG;
        // Impose a recognized sense event, even if this energy
        // stress holds the bus fully charged. Draw no benefit from
        // under-voltage. Natural brownouts run in input_recovery.
        viaSense=!(physicalDip && pull);
        bool nextCore=run && three>=pgFraction*c.rise3 && pg && !pull;''')
    edit('if(cpu)earliest=age+(attempt==0?180000.:530000.);',
         '''if(cpu)earliest=age+max(holdPG+dwellPG,attempt==0?180000.:530000.);''')
    edit('if(!cpu){worker=-1; lastEnable=-1; earliest=firstRequest;lastOn=-1;}',
         '''if(!cpu){
            worker=-1;
            // Keep the instrumentation count across a real reset.
            // Restore the entire first request delay for a fresh boot.
            if(forcedSensor<0.){lastEnable=-1;lastOn=-1;}
            earliest=firstRequest;
        }''')
    edit('double prior=cpu?.068+c.logicExtra*3.46/(.8*4.55):digitalStart;',
         '''double prior=cpu?.068+c.logicExtra*3.46/(.8*4.55):digitalStart;
            if(cpu && tripStage && runAt>0.)
                prior=(runAt+c.logicExtra)*3.46/(c.eff*4.55);''')
    edit('if(run&&cpu&&!settling&&!traffic)iy+=.023;',
         'if(run&&cpu&&!settling&&!traffic&&(!tripStage||runAt<=.071))iy+=.023;')
    edit('double digitalLoad=iy+dc*(digital+(c.pwm&&dc?c.rpulse(t+subtime,h):0));',
         '''double digitalLoad=iy+dc*(digital+(c.pwm&&dc?c.rpulse(t+subtime,h):0));
                if(tripStage && runAt>0. && cpu && !settling && c.pwm>0.)
                    digitalLoad+=(runAt+c.logicExtra)/(.655+c.logicExtra)*c.rpulse(t+subtime,h);''')
    return s


def build(p,d,case,*args):
    hold,run,policy,trip,power=case[0].split('/')
    q,r=tps.build(p,d,('ftRetry',*case[1:]),*args)
    q['attempts']=2
    q['sensorTrip']=int(policy)==1 and int(trip)==1
    (d/'shunt').write_text(' '.join((hold,'31800',run,policy,trip,power)))
    r.update(holdPG_us=float(hold),fresh_us=31800.,pre_A=float(run),
             policy=['wired','timer','no-MR'][int(policy)],sense=bool(int(trip)),oil_A=float(power))
    return q,r


def cases(label):
    for policy,trip,run in ((0,0,.475),(1,0,.475),(1,1,.475),(2,1,.475),
                            (0,0,.250),(0,0,.400),(1,1,.400),(1,0,.400)):
        desc=f'1000/{run}/{policy}/{trip}/0.42870'
        case=desc,True,.5,16.,570.,'resonant',3.,25.,'none'
        yield case,'hot',208.618,0,.44,376.,.08,0.



    # Rectangular controls separate the earlier empty-cap assumption
    # from the steeper warm-start peak and wider, out-of-bounds cases.
    for peak,phase in product((.4287,.46,.48,.50,.52,.55,.60),(.0,.5)):
        desc=f'1000/.475/1/1/{peak}'
        case=desc,True,phase,16.,570.,'resonant',3.,25.,'none'
        yield case,'hot',233.392,0,.44 if phase else .56,376.,.08,.0013
    # A recognized sub-period glitch is stretched through the next
    # primary update. The separate asynchronous solution retains the
    # continuous-time minimum pulse and ordering requirements.
    for hold,trip,phase in product((.4,25.,150000.),(0,1),(.0,.5)):
        desc=f'{hold}/.475/1/{trip}/.48'
        case=desc,True,phase,16.,1090.,'resonant',3.,25.,'none'
        yield case,'hot',233.392,1 if phase else 0,.44 if phase else .56,376.,.08,.0013


def run(dest,scratch):
    prior=input_launch.PROFILES
    old=slot.build,slot.instrument
    try:
        input_launch.PROFILES=dict(prior,**input_ft.TESTS)
        slot.build=build;slot.instrument=instrument
        data=slot.solve(dest,scratch,'hot',cases,False)
    finally:
        input_launch.PROFILES=prior
        slot.build,slot.instrument=old
    for i,r in enumerate(data):
        tt=recorder.table('transitions',scratch/str(i))
        def times(name,up=True):return [float(a['us'])for a in tt if a['event']==name and a['state']==str(int(up))]
        oil=times('OIL')
        starts=times('CPU')
        sd=times('SD_POWER')
        pg=times('CORE')
        off=times('CORE',False)
        require(len(sd)==2 and len(pg)==2 and len(off)==1,('forcedSensor PG event',i,pg,sd,off))
        expect=1+int(r['sense'])
        commanded=r['policy']=='timer' and r['oil_A']<=.48
        # A timer-only fix would hold the CPU alive across U1402 reset.
        # A legacy drive re-excites even when only PG was withdrawn.
        require(len(starts)==1+int(r['sense']and r['policy']=='timer'),'CPU chronology')
        if commanded:require(len(oil)==expect,'excitation chronology')
        r.update(design=commanded,enables=len(oil),cpu_starts=len(starts),oil2_to_cpu_us=starts[-1]-oil[-1],
                 rearm_us=sd[-1]-pg[-1],core_low_us=pg[-1]-off[0],
                 sensor_to_media_us=sd[-1]-oil[-1])
    write(dest/'pwm-rearm-HOLD.csv',data)
    for r in data:
        print(r['policy'],r['sense'],r['enables'],r['cpu_starts'],r['pre_A'],
              r['conditional_screen'],r['shunt_spare_mA'],r['winding_spare_mA'],r['minimum_guard_mV'])
if __name__=='__main__':run(Path(sys.argv[1]),Path(sys.argv[2]))
