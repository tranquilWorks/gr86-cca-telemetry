"""Paired TPS57112C-Q1 restarts with native conductors and independent sensor delay."""
from itertools import product
from pathlib import Path
import sys
import physical
import recorder
import input_samples
from input_tps import instrument,build
from input_watch import alarm,LEGS
from input_network import ports
from input_coupled import read_stats,kernel
from inlet import write,require


def prior():
    for v,dip,phase,late in product((8.,16.),(.10,5.),(0.,.5),(0,1)):
        yield v,dip,phase,late,0,0,1,'hot',207.682,570. if not phase else 1090.,0.,0
    for chatter,glitch,phase in product((0,1),(0,1),(0.,.5)):
        yield 10.,5.,phase,0,chatter,glitch,3,'hot',207.682,570. if not phase else 1090.,30.,0
    for charge,phase in product((173.362,197.056,207.682,232.456),(0.,.5)):
        yield 16.,5.,phase,int(phase>0),1,1,1,'cold',charge,1090.,30.,0
    for v,dip,phase,late,maxY in product((8.,16.),(.10,5.),(0.,.5),(0,1),(0,1)):
        yield v,dip,phase,late,1,1,1,'flat' if late else 'cold',232.456,570.,30.,maxY


def profiles():
    # Preserve the former 5.15 ohm single shunt and optimistic immediate
    # demagnetisation. The product bound holds the full current up to
    # 30 us beyond RUN and requires 150 + 145 us before dump credit.
    for shunt in (3.41,5.15,2.162):
        for index,case in enumerate(prior()):
            if shunt==2.162 and index not in (0,1,2,3,8,10,16,21,23,24,31,35,40,52,61,63):continue
            hold=case[-2]if shunt==5.15 else 30.
            yield (*case[:-2],hold,case[-1],shunt,150. if shunt==5.15 else 295.)


def harness(p,base):
    s=instrument(p,base)
    def edit(old,new):
        nonlocal s
        require(s.count(old)==1,'recovery timing '+old)
        s=s.replace(old,new)
    edit('    Files logs(argv[2]);','''    ifstream after(string(argv[2])+"/after");
    if(!(after>>holdOff>>dumpPath>>freewheel))throw runtime_error("disable interval");
    Files logs(argv[2]);''')
    edit('static int tracker;', 'static int tracker; static double holdOff,dumpPath,freewheel;')
    # The timer always starts on RUN low. Include a separate period of
    # load behind a slow enable, then retain the full dump-switch delay.
    edit('bool dump=c.discharge && idle3>=150.', 'bool dump=c.discharge && idle3>=freewheel+holdOff')
    edit('idle3>=freewheel+holdOff && w.Y>=2.7', 'idle3>=freewheel+holdOff && w.Y>=(dumpPath==5.15?2.7:2.738)')
    edit('dump?5.15:1000.', 'dump?dumpPath:1000.')
    edit('three*=exp(-T/((dump?', 'if(idle3>holdOff)three*=exp(-T/((dump?')
    edit('        double clk=0.;','''        if(!run && reset && idle3<=holdOff)
            iy+=.6616*3.46/(.8*4.55)*norm(w.Y/3.5);
        double clk=0.;''')
    return s


def run(dest,scratch,pilot=False):
    p=ports(dest,'hot')
    base=recorder.harness
    jobs=[];meta=[]
    with alarm(LEGS):
        kernel.cache_clear()
        for k,(line,dip,phase,late,chatter,glitch,n,style,cap,f,hold,maxY,shunt,demag) in enumerate(profiles()):
            if pilot and k not in (0,5,13,16,22,31,36,41,60,63): continue
            d=scratch/str(len(jobs))
            case=('1V8',True,phase,line,f,'resonant',3.,25.,'none')
            q,r=build(p,d,case,style,cap,late,.56 if phase else .44)
            (d/'after').write_text(f'{hold} {shunt} {demag}')
            q['changes'].update(dip_V=dip,chatter=chatter,glitch=glitch)
            if maxY:q['network'].update(yu=564.,yy=36.2232,cap175=34.32)
            q['attempts']=n
            jobs.append(q)
            meta.append(dict(index=k,dip=dip,chatter=chatter,glitch=glitch,
                             dump_ohm=shunt,freewheel_us=demag,extra_shutdown_us=hold,increased_storage=maxY,**r))
        kernel.cache_clear()
    try:
        recorder.harness=lambda:harness(p,base)
        records=physical.solve(scratch,jobs)
    finally:
        recorder.harness=base
    for i,(r,q) in enumerate(zip(meta,records,strict=True)):
        d=scratch/str(i)
        times=recorder.table('transitions',d)
        sense=core=None
        release=[];delta=[]
        for item in times:
            t=float(item['us'])
            event=item['event'];up=item['state']=='1'
            if event=='CORE':
                core=t if up else None
                if not up:sense=None
            if event=='OIL_ARM':
                require(core is not None and float(item['3V3_V'])>=3.19395124,'timer trigger')
                sense=t
            if event=='OIL':
                require(sense is not None and core is not None and float(item['3V3_V'])>=3.11605,
                        'ungated sensor')
                release.append(t-sense)
                delta.append(t-core)
        require(len(release)>=2,'missing recovery timer')
        require(min(release)>=r['U1402_us']-1.e-5 and max(release)<r['U1402_us']+2.274,
                'sensor timer duration')
        r.update(input_samples.measurements(d,q))
        r.update(starts=len(release),minimum_us=min(release),maximum_us=max(release),
                 after_pg_min_us=min(delta),after_pg_max_us=max(delta),
                 CPU_rises=sum(a['event']=='CPU' and a['state']=='1'for a in times),
                 resets=sum(a['event']=='CORE' and a['state']=='0'for a in times))
        r.update(q)
        r.update(read_stats(d))
    write(dest/'pwm-recovery-HOLD.csv',meta)
    print('Restarts',len(meta),'adverse',sum(not r['conditional_screen']for r in meta),
          min(float(r['shunt_spare_mA'])for r in meta),max(float(r['CPU_off_3V'])for r in meta))


if __name__=='__main__':run(Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3:]==['pilot'])
