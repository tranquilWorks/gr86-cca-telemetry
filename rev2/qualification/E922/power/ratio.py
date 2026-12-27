"""Two loaded, independently calibrated dividers. Units V, ohm and A."""
import csv,gzip,math
from pathlib import Path
from itertools import product
base=Path(__file__).resolve().parent
q=base.parents[1]
with gzip.open(q/'E912/checks/sensors/oil-wiring.csv.gz','rt') as f:
    wire=[{k:float(r[k]) for k in ('plus_V','ground_V','leg_ohm','loom_only_ratio')}
          for r in csv.DictReader(f) if int(r['delta_K'])==60 and
          float(r['area_mm2'])==.518 and float(r['oil_A'])==.010]
assert len(wire)==144
both=(-1,1)
def g(a,b,leak,l,h):
    return (1/a+l/leak)/(1/a+l/leak+1/b+h/leak)
def ratio(t,age=0,ins=40e6,limit=.94,ppm=10,aa=6800.,bb=10000.,dv=.00016):
    # ADC span is measured through reference/4. Use 600 uV meter error
    # per endpoint, two opposed monitor errors and terminal series resistance.
    span=.190-.0012
    rel=[];fr=[];end=[];res=[]
    for i,j in product(both,repeat=2):
        a,b=aa*(1+i*.001),bb*(1+j*.001)
        pre=[g(a,b,ins,l,h) for l,h in product((0,1),repeat=2)]
        post=[]
        for k,m in product(both,repeat=2):
            a1,b1=a*(1+k*(ppm*t*1.e-6+age)),b*(1+m*(ppm*t*1.e-6+age))
            res.append(a1+b1)
            post.extend(g(a1,b1,ins,l,h) for l,h in product((0,1),repeat=2))
        fr.extend(pre);end.extend(post)
        rel.extend(y/x for x,y in product(pre,post))
    z=max(res)*aa*bb/(aa+bb)**2*1.003
    # Distinct metrology/calibration bounds and post-calibration change.
    # 90 dB loaded AOL and 101 dB full-range CMR. Include 0.125 mV per ADC
    # monitor endpoint plus a separate monitor term and 1 mV excitation skew.
    lo=min(fr)*(1-.0005)/(1+.0015)/(1+1/31622)
    hi=max(fr)*(1+.0005)/(1-.0015)
    ofs=(60e-6+.8e-9*z+4*150e-6+.00025+.00025)
    meter=max(abs(round((u*e+f*ofs)*4000)/4000/(bb/(aa+bb))-u) for
              u,e,f in product((4.9,5.1),(lo,hi),both))+.0006
    width=span*lo-.000251-2*ofs
    gain=max(rel)/min(rel)
    vcm=5.1*max(end)
    fnoise=3*math.hypot(53.e-9,math.sqrt(4*1.380649e-23*358*z))*math.sqrt(1000)
    off=(max(t*1e-6,dv)+10.8e-9*z+2*vcm/31622.+.25/112201+vcm/112201+1.e-6+fnoise)
    raw=(off+.00025+.6e-6*t+.000125+.00001)/min(end)
    # Additional non-common error between fit and use. Bound both
    # intercepts together by 100 mV and internal-reference gain change by
    # 0.21%. 100 uV positive pickup, 1 mV time skew and 1.1x mesh return.
    terms=1.10*ret+.0001*limit+.001*limit+.100*.0021
    drift=(.00130+limit*(gain-1)+limit*2e-6*t+(1+limit*gain)*raw/(4.9-raw)+terms/4.89)
    # Signal load allowance is checked both at the inherited 380 uA and
    # by explicit DC at the actual input, with 10 ohm source plus lead.
    steady=5.1/min(res)+1.e-6
    legacy=max(x['loom_only_ratio'] for x in wire)+.000380*10/4.9
    actual=0.
    for r in wire:
        rs=10+1.1*r['leg_ohm']
        for v,k,sign in product((4.90,5.10),(.06,limit),both):
            src=k*(v-r['plus_V']-r['ground_V'])+r['ground_V']
            y=(src-sign*1.e-6*rs)/(1+rs/min(res))
            actual=max(actual,abs(y/v-k))
    return tuple(round(x,8) for x in (meter,width,vcm,steady,off,drift,gain,drift+legacy,drift+actual))
def transfer(path):
    # Voltages at R512.2, R522.2, J701.2, U905.5 wrt U905.8, mOhm.
    with path.open() as f:
        z={i[0]:tuple(map(float,i[1:])) for i in list(csv.reader(f))[1:]}
    z['U905.8']=(0.,)*4
    # Independent ranges from zero to the given current. Account for
    # conversion return currents and also exercise both F1 exits separately.
    loads=[('U201.41','U151.4',.4),('J801.6','U151.4',.34),
           ('U1102.5','U151.4',.06),('U804.4','U151.4',.24),
           ('U151.4','U121.9',.69),('U403.7','U121.9',.065),
           ('J701.2','U121.9',.010),('R1401.2','U121.9',.042),
           ('U502.4','U121.9',.003),('U905.5','U121.9',.002),
           ('R522.2','U121.9',.00031),('R512.2','U121.9',.00031)]
    worst=0.
    for f,aux,k,d,e in product(['F1.1','F1.2'],['J702.2','J703.2','J704.2'],
                              (.06,.94),(.593,.597),(.593,.597)):
        sources=loads+[(aux,'U121.9',.065),('J705.2',f,.9),('U121.9',f,.8)]
        def pair(sink,src,amps):
            b,c,g,a=[(x-y)*amps*1.e-3 for x,y in zip(z[sink],z[src])]
            return (1-d)*b/d-a/d+(1-k)*g-k*(1-e)*c/e
        # Common movement cancels only within one simultaneous sample.
        # Sum independent current changes, both signs, between fit and use.
        worst=max(worst,sum(abs(pair(*p))for p in sources))
    return worst

grids=[transfer(base/f'ground-{step}.csv')for step in (100,125)]
ret=max(grids)
if __name__=='__main__':
    print('harness n / peak drop V / ground offsets V',len(wire),max(r['plus_V']+r['ground_V'] for r in wire),grids)
    print('meter V, span V, Vcm V, load A, drift offset V, ratio board, gain factor, ratio 380 uA, explicit ratio')
    for t in (0,35,60,85):
        print(t,ratio(t))
    # Below 0.25 V use full-range offset instead of the in-window figure.
    print('low',ratio(60,limit=.090,dv=.00055))
    print('old-divider',ratio(60,aa=16000.,bb=22000.))
    print('aging',ratio(60,.0005))
    print('wet',ratio(60,ins=10.e6))
