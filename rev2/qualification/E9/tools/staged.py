"""Design-space screen, no added parts in the evaluated E9 CAD."""
import math,csv,itertools
from pathlib import Path
out=Path(__file__).resolve().parents[1]/'checks'
def discharge(cap,seconds,volts,drain,esr):
    return max(0,volts-drain*(seconds/cap+esr))
def charge(cap,seconds,volts,current,resistance):
    return (volts-current*resistance)*(-math.expm1(-seconds/(cap*resistance)))
def generate():
    # Independent normally isolated branches with low-loss charge/discharge control.
    for case,vmain,internal,extra,total,esr in [
            ('room',3.3,.30,.04,28e-6,50),('stressed',3.15,.50,.08,75e-6,200)]:
        for mode,fast,slow,interval in itertools.product(['internal','assisted'],[.0008,.001,.0015,.002],
                         [.056,.1,.18,.22,.33],[300,600,900]):
            # Fast stage uses the internal path or an additional charge path. Assume 5 ohm fast ESR,
            # 680 ohm dedicated charge limiter, no reverse transfer to either rail.
            vf=charge(fast,2,vmain-internal,total,475)
            peak=(vmain-internal)/475+(vmain-extra)/(680+esr)
            if mode=='assisted':
                # Lower bound ignoring the internal contribution. Include it for inrush.
                vf=max(vf,charge(fast,2,vmain-extra,total,335))
                peak+=(vmain-extra)/335
            vs=charge(slow,interval,vmain-extra,total,680+esr)
            end1=discharge(fast,10,vf,total,5)
            end2=discharge(slow,1800,vs-extra,total,esr)
            yield [case,mode,fast,slow,interval,total*1e6,end1,end2,
                   1000*peak,
                   end1>=2 and end2>=2]
if __name__=='__main__':
    rows=list(generate())
    with (out/'staged-concept.csv').open('w',newline='') as f:
        w=csv.writer(f)
        w.writerow('assumption mode fast_effective_F slow_effective_F precharge_s total_uA first_crank_V after_30min_V initial_mA meets_both'.split())
        w.writerows(rows)
    for case in ('room','stressed'):
        for mode in ('internal','assisted'):
            print(case,mode,'staged alternatives meeting both',sum(r[-1] for r in rows if r[:2]==[case,mode]),'of 60')
