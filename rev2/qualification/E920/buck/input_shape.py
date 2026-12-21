"""Nonuniform socket ramps with independent maximum slew and total charge.

TPS22917 SLVSDW8B p.7 defines SRON as the fastest rate in turn-on.
Preserve every prior fast-front case. Add equal-dose ramps whose fastest
tenth occurs at the front, center or end. The 1 A/1 uF normalization is
explicit in mV per us and pF. These are hypotheses for a future scope.
"""
from itertools import product
from pathlib import Path
import sys
import input_tps as tps
from input_watch import alarm,LEGS
from input_coupled import kernel,read_stats
from input_network import ports
from inlet import require,write
import input_samples,physical,recorder

CAP=34.632
CT=8836.


def profiles():
    for upper,pulse,slot,frequency,clock in product((3800.,4600.),(2.,3.),(0.,.45,.9),
                                       (570.,1090.),(.44,.56)):
        yield upper,pulse,slot,frequency,clock
    # Reproduce and refine the earlier proxy violation region including
    # the sharpest witness. Keep the same total dose and both placements.
    for upper,slot in product((7000.,8300.,9300.,13840.),(0.,.45,.90)):
        yield upper,3.,slot,570.,.44


def moments(peak,slot):
    slow=(1.-.10*peak)/.90
    t1=slot*slow
    t2=t1+.1*peak
    def crossing(q):
        if q<t1:return q/slow
        if q<t2:return slot+(q-t1)/peak
        return slot+.1+(q-t2)/slow
    return tuple(map(crossing,(.1,.5/3.46,.9)))


def instrument(p,base):
    program=tps.instrument(p,base)
    def edit(a,b):
        nonlocal program
        require(program.count(a)==1,'socket instrument '+a)
        program=program.replace(a,b)
    edit('static double latency,front,','static double slot,latency,front,')
    edit('profile>>latency>>front>>firstRequest>>oilDelay','profile>>latency>>front>>firstRequest>>oilDelay>>slot')
    edit('return x<.10?x*front:.10*front+(x-.10)*(1.-.1*front)/.90;',
         '''const double span=clamp(x-slot,0.,.1);
            return span*front+(x-span)*(1.-.1*front)/.90;''')
    return program


def solve(dest,root,label,pilot=False):
    p=ports(dest,label)
    jobs=[];meta=[]
    with alarm(LEGS):
        kernel.cache_clear()
        for i,(sr,peak,slot,frequency,fs) in enumerate(profiles()):
            if pilot and i not in (0,3,27,45,48,57,58,59):continue
            d=root/str(len(jobs))
            test=('1V8',True,.5,16.,frequency,'resonant',3.,25.,'none')
            q,r=tps.build(p,d,test,'hot',207.682,0,fs)
            rise=3.46*1000.*CT*peak/sr
            t10,half,t90=moments(peak,slot)
            delay=r['delay_us']
            r.update(front=peak,slot=slot,SRON_bound=sr,factor='',full_us=rise,
                t10_ms=(delay+t10*rise)*.001,t90_ms=(delay+t90*rise)*.001,
                t10_90_ms=(t90-t10)*rise*.001,host_ms=(1.-half)*rise*.001,
                stable_ms=(delay+rise)*.001,dwell_ms=110.-(delay+rise)*.001,
                expected_rush_mA=CAP*sr/CT,
                scope='1900 x2' if sr==3800 else '2300 x2'if sr==4600 else 'unbounded')
            q['edge']=rise/CT
            path=d/'charge'
            terms=path.read_text().split()
            require(len(terms)==4 and float(terms[0])==delay,'pulse origin')
            terms[1]=str(peak)
            path.write_text(' '.join(terms+[str(slot)]))
            jobs.append(q)
            meta.append(dict(ordinal=i,**r))
        kernel.cache_clear()
    base=recorder.harness
    try:
        recorder.harness=lambda:instrument(p,base)
        records=physical.solve(root,jobs)
    finally:
        recorder.harness=base
    for i,(r,row)in enumerate(zip(meta,records,strict=True)):
        d=root/str(i)
        r.update(input_samples.measurements(d,row))
        r.update(read_stats(d))
        r.update(row)
        require(abs(float(r['rush_mA'])-r['expected_rush_mA'])<1.e-4,'current envelope')
        require(abs(float(r['dose_uC'])-CAP*3.46)<1.e-5,'charge integral')
    return meta


def run(dest,scratch,pilot):
    data=[]
    for label in ('hot','cold'):
        data+=solve(dest,scratch/label,label,pilot)
    write(dest/'pwm-shape-HOLD.csv',data)
    for label in ('1900 x2','2300 x2','unbounded'):
        rows=[r for r in data if r['scope']==label]
        print(label,len(rows),sum(not r['conditional_screen'] for r in rows),
              min(float(r['shunt_spare_mA'])for r in rows),min(float(r['minimum_guard_mV'])for r in rows))


if __name__=='__main__':run(Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3:]==['pilot'])
