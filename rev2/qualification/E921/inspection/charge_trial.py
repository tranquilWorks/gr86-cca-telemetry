"""Read-only A03 comparisons against explicit interval pairs, using SI units."""
from collections import Counter
from decimal import Decimal as D
from itertools import product
from pathlib import Path
from random import Random
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'operator'))
from rails import fall_window,receiver,window


def accepted(fn,*args):
    try:
        fn(*args)
        return True
    except ValueError:
        return False


def c407():
    random=Random(9747722)
    stats=Counter()
    for k in range(4500):
        t=D(".025")
        error=D(random.randrange(1,680))/1000000
        allowance=2*error+D(".000164")
        v=D("3.45")
        trace=[]
        charge=[D(0)]
        case=k%4
        for j in range(random.randrange(3,31)):
            span=D(random.randrange(1,51))/50
            draw=D(random.randrange(1,46))/1000000
            slope=D(random.randrange(-1 if case==3 else 0,1300 if case==1 else 302))/1000000
            noise=D(random.randrange(0,28))/1000000
            lo=v-span*slope-noise
            hi=v+noise
            if case==2 and j>2:
                lo=v-noise
            trace.append((t,t+span,lo,hi,draw))
            charge.append(charge[-1]+draw*span)
            v=lo+noise
            t+=span
        state={}
        reason=None
        for j,(a,b,lo,hi,draw) in enumerate(trace):
            bad=set()
            for i in range(j+1):
                change=trace[i][3]-lo
                if (change-allowance)*D(".2961")>(b-trace[i][0])*D(".000205"):
                    bad.add("C407 excess decay")
                if (change+allowance)*D(".7943")<charge[j+1]-charge[i]:
                    bad.add("C407 missing discharge")
            try:
                window(state,a,b,lo,hi,error,draw)
            except ValueError as exc:
                reason=str(exc)
                assert reason in bad,(k,j,reason,bad)
                break
            assert not bad,(k,j,state,bad)
        stats[reason]+=1
    assert stats=={None:3980,"C407 excess decay":458,"C407 missing discharge":62}
    print("PASS 4500 C407 windows using every interval pair to the first discrepancy")


def current():
    count=0
    for c,low,u,err,slew,step in product((156,180,240),(D("319.11"),D(325),D(330)),
            (D(".1"),D(1)),(D(".1"),D(".5")),(D(0),D(8),D(25)),(-1,0,1)):
        voltage=low*(D(".000045")-D(c)*slew*D(".000000001"))
        maximum=voltage*1000-err+D(step)/1000000
        assert accepted(receiver,maximum,maximum,err,low+u,u,c,slew)==(step<=0)
        count+=1
    assert count==324
    print("PASS 324 C406 current boundaries and adjacent steps")


def slew():
    rng=Random(6285)
    results=Counter()
    for case in range(2500):
        t=D(0)
        v=D("3.35")
        trace=[]
        state={}
        budget=[D(0)]
        passed=True
        for j in range(rng.randrange(4,26)):
            duration=D(rng.randrange(1,101))/100
            noise=D(rng.randrange(1,120))/100000
            rate=D(rng.randrange(0,2500))/1000000
            fall=D(rng.randrange(-300,1500))/1000000*duration
            if case%5==1:
                fall=-abs(fall)
            lo,hi=sorted((v,v-fall))
            budget.append(budget[-1]+duration*rate)
            bad=False
            for i,(p,q,e) in enumerate(trace):
                # A previous high may have happened as early as the
                # start of that bin. Its low still bounds the last sample.
                for earliest,value in ((i,q),(i+1,p)):
                    if (value-hi>e+noise+budget[j]-budget[earliest] or
                            value-lo>e+noise+budget[j+1]-budget[earliest]):
                        bad=True
            passed=accepted(fall_window,state,t,t+duration,lo,hi,noise,rate)
            assert passed== (not bad),(case,j,bad,passed)
            if not passed:
                break
            trace.append((lo,hi,noise))
            t+=duration
            v-=fall
        results[passed]+=1
    assert min(results[False],results[True])>100
    print("PASS 2500 C406 fall traces against exhaustive endpoint pairs")
    def held(limit):
        state={}
        a,b=D(0),D('1800.025')
        initial=D('3.3735869199')
        value=initial
        for i in range(200):
            next_v=initial-D('1.2235869199')*(i+1)/200
            if not accepted(fall_window,state,b*i/200,b*(i+1)/200,
                            next_v,value,D('.01'),limit(i)):
                return False
            value=next_v
        return True
    assert held(lambda i:D('.000668650114'))
    assert not held(lambda i:D('.000668650113'))
    assert not held(lambda i:D(0))
    assert not held(lambda i:D('.00005') if 98<=i<104 else D('.01'))
    # Positive tolerance at the measured endpoints spends exactly 20 mV.
    for step in (-1,0,1):
        state={}
        fall_window(state,D(0),D(1),D(3),D(3),D('.01'),D(0))
        pin=D('2.979')+D(step)*D('.000000001')
        assert accepted(fall_window,state,D(1),D(2),pin,D(3),D('.01'),D('.001'))==(step>=0)
    print("PASS retained zero and local under-reporting refused, guarded falling limit checked on both sides")


if __name__=="__main__":
    if not __debug__:
        raise SystemExit("Assertions required")
    c407()
    current()
    slew()
