"""Forced brownouts, contact retries and independent delayed sensor restart."""
from itertools import product
from pathlib import Path
import sys
import physical
import recorder
from input_pfm import packets,inject,build_case,ports
from input_coupled import read_stats
from inlet import write,require


def profiles():
    # All sensor tests include a full firmware ramp. The scheduled shutdown
    # duration is much longer than the separate comparator aperture study.
    for v,dip,phase,late in product((8.,16.),(.10,5.),(0.,.5),(0,1)):
        yield v,dip,phase,late,0,0,1,243,173.362
    for chatter,glitch,phase in product((0,1),(0,1),(0.,.5)):
        yield 10.,5.,phase,0,chatter,glitch,3,210,173.362
    for p,k in product((194,210,227,243),(0,1)):
        yield 16.,5.,.5 if k else 0.,k,1,1,1,p,173.241


def harness(p,base):
    source=inject(p,base)
    anchor='if(excite&&oilStart<0.)oilStart=t;'
    require(source.count(anchor)==1,'excitation event')
    return source.replace(anchor,anchor+'''
        if(excite&&oilAge<=T)event("OIL",true,v);''')


def run(dest,scratch):
    p=ports(dest,'hot')
    base=recorder.harness
    waveforms=list(packets())
    jobs=[];meta=[]
    for i,(line,dip,phase,late,chatter,glitch,n,k,charge) in enumerate(profiles()):
        info,wave=waveforms[k]
        case=(line,info['start_kHz'],690. if phase else 560.,phase,'series',late,
              11000.,11000.,1,25.,0)
        d=scratch/str(i)
        q,r=build_case(p,d,case)
        (d/'packet').write_text(wave)
        q['changes'].update(dip_V=dip,chatter=chatter,glitch=glitch,cap3_uF=charge)
        q['attempts']=n
        jobs.append(q)
        meta.append(dict(packet=info['packet'],dip=dip,chatter=chatter,glitch=glitch,
                          startup_uF=charge,**r))
    try:
        recorder.harness=lambda:harness(p,base)
        records=physical.solve(scratch,jobs)
    finally:
        recorder.harness=base
    for i,(r,q) in enumerate(zip(meta,records,strict=True)):
        d=scratch/str(i)
        times=recorder.table('transitions',d)
        sense=core=None
        release=[]
        for item in times:
            t=float(item['us'])
            event=item['event'];up=item['state']=='1'
            if event=='CORE':core=t if up else None
            if event=='OIL':
                require(core is not None and float(item['3V3_V'])>=3.11605,'ungated sensor')
                release.append(t-core)
        require(len(release)>=2,'missing recovery timer')
        require(min(release)>=r['U1402_us']-1.e-5 and max(release)<r['U1402_us']+2.274,
                'sensor timer duration')
        raw=recorder.table('runs',d)[0]
        r.update({k:raw[k]for k in ('vclock','idleFloor','oilPeak_A','beforePeak','beforeShunt')})
        r.update(starts=len(release),minimum_us=min(release),maximum_us=max(release),
                 CPU_rises=sum(a['event']=='CPU' and a['state']=='1'for a in times),
                 resets=sum(a['event']=='CORE' and a['state']=='0'for a in times))
        r.update(q)
        r.update(read_stats(d))
    write(dest/'pwm-recovery-HOLD.csv',meta)
    print('Restarts',len(meta),'adverse',sum(not r['conditional_screen']for r in meta))


if __name__=='__main__':run(Path(sys.argv[1]),Path(sys.argv[2]))
