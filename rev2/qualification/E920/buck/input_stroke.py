"""Feed the unequal Vout/Vff residual into the primary switched current probe."""
from math import floor
from itertools import product
from pathlib import Path
import sys
import input_tps as t
import input_oil as oil
import input_socket as slot
import input_launch
import input_ft
from inlet import write,require

SIZE=12000


def instrument(p,base):
    s=t.instrument(p,base)
    def edit(a,b):
        nonlocal s
        require(s.count(a)==1,a)
        s=s.replace(a,b)
    edit("static double oilPower=.48000;","static double pilotOil[12001];")
    edit('    Files logs(argv[2]);','''    ifstream tx(string(argv[2])+"/waveoil");
    for(double &q:pilotOil) if(!(tx>>q))throw runtime_error("warm profile");
    Files logs(argv[2]);''')
    edit('double oil=oilPower*min(norm(oilAge/400.),norm((2300-oilAge)/400.));',
         '''double oil=0.;
        if(excite && oilAge<=12000.){
            int j=max(0,int(floor(oilAge-T+1.e-7)));
            for(;j<=int(floor(oilAge));++j)oil=max(oil,pilotOil[j]);
        }''')
    edit('oilAge>1900.?norm((oilAge-1900.)/400.)','oilAge>12000.?1.')
    edit('oilGate<oilDelay+3000.','oilGate<oilDelay+12500.')
    return s


def profile(c,ff,ref,rd,span,level,trip,pre=0.):
    record,pulse=oil.output(c,ff,ref,span=span,r=rd,drift=.0025,level=level,trip=trip)
    def amp(t):
        base,v,feedback,slope=pulse(t)
        add=v*(.085 if v>=trip else pre)/(4.65*.70)
        return base+add
    values=[amp(i)for i in range(SIZE+2)]
    samples=[max(a,b)for a,b in zip(values,values[1:])]
    # Inject the analytical peak into the nearest bin as well as both
    # endpoints. Before and after the UV threshold are independent.
    samples[0]+=record['initial_peak_A']
    k=max(range(len(samples)),key=samples.__getitem__)
    # No credit for phase. Assign the entire independent pre-UVLO
    # increment at the instantaneous port threshold to the largest bin.
    bump=pre*trip/(4.65*.70)
    samples[k]=max(record['switched_max_A']+bump,samples[k])
    record.update(earliest_oil_V=trip,pre_A=pre,pre_guard_A=bump,peak_bin_us=k,actual_bound_A=max(samples),end_A=samples[-1],
          design=bool(ref>=400. and span>=11000. and ff in (.2068,.2332)))
    return record,samples


def build(p,d,case,*args):
    params=map(float,case[0].split('/'))
    record,samples=profile(*params)
    q,r=t.build(p,d,('ft1V8',*case[1:]),*args)
    r.update(record)
    (d/'waveoil').write_text(' '.join(map(str,samples)))
    return q,r


def cases(label):
    for phase in (0.,.5):
        tests=[]
        for c,ff,t in product((49.528,172.224,172.802),(.2068,.2332),(400.,850.,1600.)):
            tests.append((c,ff,t,22.5,11000.,1.))
        for ff,t in product((.2068,.2332),(25.,50.,100.,400.)):
            tests.append((172.224,ff,t,22.5,11000.,0.))
        for ff,t,level in product((.20,1.56),(400.,),(.9,1.)):
            tests.append((172.224,ff,t,1.e9,0.,level))
        tests=[(*row,4.292) for row in tests]+[
                (*row,4.10) for row in tests if row[0]==172.802]
        # At the earliest possible sensor start also check the full
        # pre-UVLO local demand. Include high-side overdraw and direct
        # 235 uF + 1.3 mA logic pressure in the same trajectories.
        tests+=[(*row[:6],3.90,.00207) for row in tests
                 if row[0]==172.802 and row[6]==4.292]
        for params in tests:
            tag='/'.join(map(str,params))
            case=tag,True,phase,16.,570.,'resonant',3.,25.,'none'
            extra=len(params)==8
            yield case,'hot',235. if extra else 208.618,0,.44 if phase else .56,376.,.08,.0013 if extra else 0.


def run(where,scratch):
    old=input_launch.PROFILES,slot.build,slot.instrument
    try:
        slot.build=build
        slot.instrument=instrument
        input_launch.PROFILES=dict(input_launch.PROFILES,**input_ft.TESTS)
        rows=slot.solve(where,scratch,'hot',cases,False)
    finally:
        input_launch.PROFILES,slot.build,slot.instrument=old
    write(where/'pwm-stroke-HOLD.csv',rows)
    for flag in (True,False):
        q=[r for r in rows if r['design']==flag]
        print(flag,len(q),sum(not r['conditional_screen']for r in q),
              min(float(r['shunt_spare_mA'])for r in q),
              max(float(r['actual_bound_A'])for r in q))


if __name__=='__main__':run(Path(sys.argv[1]),Path(sys.argv[2]))

