"""Oil sensor and reference network alternatives against issue 256.

A/B is the input divider. C/D sets the non-inverting feedback gain.
Ohms, kelvin, volts and dimensionless ratios unless a field says otherwise.
"""
import csv
import math
from itertools import product
from pathlib import Path

from oil_decay import OILS
import oil_ratio as o

P = Path(__file__).resolve().parent
E = P.parent
with (E / 'checks/oil-span-HOLD.csv').open() as fin:
    S = next(csv.DictReader(fin))
assert int(S['cells']) == 8717
loom = max(float(q['loom_only_ratio']) for q in o.records('oil-wiring.csv.gz')
           if int(q['delta_K']) == 60 and float(q['oil_A']) == .010 and float(q['area_mm2']) == .518)
LOW = o.slopes(o.ACTIVE)[0]
assert abs(LOW-float(S['minimum_gain'])) < 1e-9
width = (float(S['spare_uV'])*1e-6+.000251+.100002)/LOW
ratio_head = .00570 - loom - .000380*10/4.9
TINY = (2,2,2,2)
base, rejected, other, high = o.RANGES
trial = (50000.,1000.,10000.,250.)
series = (20000.,499.,15990.,499.)
split = (14990.,499.*2000./2499.,14990.,499.)
short = (20000.,499.,10000.,1./(1./499.+1./1000.+1./4990.))
choice = (20000.,499.,20000.,625.)
options = [
    (base,(5,2,2,2)), (rejected,(5,2,2,2)), (other,(5,2,5,2)), (other,(5,2,2,2)),
    (other,(2,2,5,2)), (other,TINY), (high,(5,2,5,2)),
    ((15000.,499.,24000.,1000.),(2,2,5,2)),
    ((15000.,499.,12000.,499.),(2,2,5,2)), ((20000.,499.,16000.,499.),TINY),
    ((50000.,1000.,20000.,499.),TINY), (trial,TINY),
    (series,TINY), (split,TINY), (short,TINY), (choice,TINY)]


def cap(x, b=.05, ip=0., v=5.30):
    a,r = x[0]*.99, x[1]*1.01
    return (v*r+b*a+ip*a*r)/(a+r)


def settle(x, c=1.56, speed=.5):
    a,b,f,d = x
    t1 = 1e-6*c*a*b/(a+b)*1.002
    t2 = (1.+f/d)/(2.*math.pi*350000.*speed)
    t3 = 100.*4.7e-9*1.05*1.033
    t = (t1+t2+t3)*math.log(3.*5.1/.00025)+5.1/(.16e6*speed)
    fraction = math.prod(1/math.hypot(1,2*math.pi*200*k) for k in (t1,t2,t3))
    return t*1e3, fraction


def test(x):
    a,b,c,d = x
    l,h,z = o.slopes(x)
    meter = 1000*(max(abs((v*m+s*(z+.000125))/o.BASEGAIN-v)
                      for v,m,s in product((4.9,5.1),(l,h),o.DIR))+.0006)
    span = (l*width-.000251-.100002)*1e6
    transit,amp = settle(x)
    t0 = settle(x,0)[0]
    capmax = 1.56*(20.-t0)/(transit-t0)
    return dict(gain=o.gain(x),ng=1+c/d,series_uA=5.10e6/(a*.998)+1.,
                steady_uA=5.10e6/((a+b)*.998)+1.,off_uV=1.e6*(.30-cap(x)),
                off_uV_1uA=1.e6*(.30-cap(x,ip=1.e-6)),
                off_uV_5V55=1.e6*(.30-cap(x,ip=1.e-6,v=5.55)),
                inverse_4V4_mV=1e3*(.3-cap(x[2:],ip=1.e-6,v=4.4)),
                load_opa=(c+d)*.998,meter_mV=meter,span_uV=span,droop_uV=span-l*1.e3,
                settle_ms=transit,min200Hz=amp,Cmax_uF=capmax)


def fid(x,g):
    return dict(zip('ABCD',x)) | dict(TCR=''.join(map(str,g)))


def swing(x,rel):
    # For a fixed signed change the new-to-old gain ratio separates
    # into monotone functions of A/B and C/D. A larger ratio increases
    # the size of both excursions. Test opposite effective signs at the
    # same initial corner. Named candidates also run the 16 x 16 check.
    a,b,c,d = (p*(1+t*s) for p,t,s in zip(x,o.TOL,(1,-1,1,-1)))
    def relative(side):
        return o.gain(tuple(p*(1+side*t*s) for p,t,s in
                            zip((a,b,c,d),rel,(-1,1,1,-1))))
    return relative(1)/relative(-1)


def result(x,g,k,aging=0.,fnoise=0.,extra=0.,quick=False,terms=(0.,0.,0.,0.)):
    """Additional per-channel AIN-domain error in V and age stress fraction."""
    rel = [t*k*1e-6+aging*(.0005+.01/r)+extra+e for t,r,e in zip(g,x,terms,strict=True)]
    ee = tuple((1.+.0001)*(1.+d)-1 for d in rel)
    L,N,Z = o.finite(x,ee,40.e6)
    factor = swing(x,rel)*L**2
    cm = 5.10*x[1]*(1+ee[1])/(x[0]*(1-ee[0])+x[1]*(1+ee[1]))
    bias = 0.6e-9*Z+0.5e-9*x[1]*(1+ee[1])
    v = N*(k*.05e-6+5.e-6*.25+bias+2*cm/o.AL+1.e-6)
    low = tuple(p*(1+t*s) for p,t,s in zip(x,ee,(1,-1,-1,1)))
    denom = min(.800,o.gain(low)/L)
    equiv = (v+2*.000125+.6e-6*k+.000125+.00001+fnoise)/denom
    debit = .00130+.94*(factor-1)+.94*2e-6*k+.94*.001/(4.9-.001)
    loss = debit+(1.+.94*factor)*equiv/(4.9-equiv)
    if not quick and aging in (0.,1.) and not fnoise and not extra:
        assert abs(loss-o.drift(x,k,aging,g)[0]) < 1.e-12
    maxeq = (ratio_head-debit)*4.9/(1.+.94*factor+ratio_head-debit)
    xtra = (maxeq-equiv)*denom
    return dict(delta_K=k,electron=loss,full=loss+.00038*10./4.9+loom,spare_ppm=(ratio_head-loss)*1.e6,
                Vcm5V1_mV=cm*1.e3,noisegain=N,sourceZ_ohm=Z,bias_nV=bias*1e9,
                bias_out_uV=N*bias*1e6,opa_change_uV=v*1e6,
                extra_per_channel_uV=xtra*1.e6,extra_input_uV=xtra*1.e6/N,
                extra_ground_uV=xtra*1.e6/(N-1.),driver_max_ohm=(.00570-loom-loss)*4.90/.00038)



def bisect(fn,a,b):
    for _ in range(38):
        m=(a+b)*.5
        if fn(m)>0: a=m
        else:b=m
    return a


def drift(x,g):
    return dict(K_max=bisect(lambda k:result(x,g,k)['spare_ppm'],0.,125.),
            residual_ppm_per_resistor=1e6*bisect(lambda f:result(x,g,60,extra=f)['spare_ppm'],0.,.001),
            spare_60_ppm=result(x,g,60)['spare_ppm'],spare_60_age_ppm=result(x,g,60,1.)['spare_ppm'],
            spare_65_ppm=result(x,g,65)['spare_ppm'],spare_85_ppm=result(x,g,85)['spare_ppm'],spare_125_ppm=result(x,g,125)['spare_ppm'])


def shutdown(x):
    a,b,c,d=x
    V,I,G=5.30,1.e-6,.05
    A=a*.99;B=b*1.01
    p=cap(x,ip=I)
    K=G/(b*.99)+V/A+I
    inverse=cap(x[2:],ip=I,v=5.55)
    Rmax=1./(1./105000+1./((a+b)*1.01+.025))
    cap_oil=OILS[2]
    tau=Rmax*cap_oil*1e-6
    v0=5.1*(1.+1.56/cap_oil)
    return dict(dead_max_mV=p*1000,margin_mV=(.3-p)*1000,
            dead_mV_cap_return_step=(p+.100)*1000,dead_cap_ground_extra_mV=(.3-p-.1)*1e3,
            dead_minus_mV=(-.05-I*1.01*a*b/(a+b))*1000-100.,source_max_V=.30+(.30-G)*A/B-A*I,
            source_max_cap_return_V=.20+(.20-G)*A/B-A*I,source_12_margin_mV=1000*(.30-cap(x,b=.05,ip=I,v=12.)),
            FB_max_at_5V55_mV=inverse*1000,DC_pin_at_zero_uA=K*1.e6,
            displacement_at_30_mA=1.56*.30,pin_at_30_mA=1.e3*K+1.56*.30,allow_V_ms=(1.-1.e3*K)/1.56,
            pin_at_5860_mA=1.e3*K+1.56*5.86,Cpin_max_nC=1.56*p*1000.,tau_oil_s=tau,oil_140ms_V=v0*math.exp(-.14/tau),
            oil_3s_V=v0*math.exp(-3./tau),to_4V845_ms=1.e3*tau*math.log(v0/4.845),to_300_ms=1e3*tau*math.log(v0/.30))


def lin(x,g,k):
    vv=tuple((1.+t)*(1.+p*1e-6*k)-1. for t,p in zip(o.TOL,g))
    mi=min(o.corners(x,vv),key=o.gain);ma=max(o.corners(x,vv),key=o.gain)
    L,N,Z=o.finite(x,vv,40.e6)
    lo,hi=o.gain(mi)/L,o.gain(ma)
    bias=1.05e-9*Z+.5e-9*1010
    floor=.06*4.75*mi[1]/sum(mi[:2]);roof=(5.25+.001)*ma[1]/sum(ma[:2])
    # Keep inherited ±0.4 V common-mode stress even though VCM is lower.
    off=N*(10.e-6+k*.05e-6+bias+5.e-6*.50+.4/o.AL)+103.3*100.e-9
    es=[]
    for v,ratio in product((4.75,4.9,5.1,5.25),(.06,.94)):
        rl=(v-.001)*lo-off;rh=(v+.001)*hi+off
        sl=ratio*v*lo-off;sh=ratio*v*hi+off
        es.append((min(sl,rl)-.1,4.55-.1-max(sh,rh),min(rl-.75,4.55-rh),min(sl+.1,4.65-sh),rl-sh))
    return dict(k=k,common_low_mV=floor*1e3,common_high_mV=roof*1e3,amplified_bias_uV=N*bias*1e6,
        opa_error_uV=off*1.e6,opa_load=sum(x[2:])*.998,
        AINFULL_hi_mV=(hi*5.251+off)*1000,AIN_low_mV=(.06*4.75*lo-off)*1000,
        peak_ref_current_uA=(hi*5.251+off)/(.998*sum(x[2:]))*1.e6+.1,
        **{n:min(u[i] for u in es)*1000 for i,n in enumerate(('swing_low_mV','swing_high_mV','REF_mV','AIN_mV','FS_mV'))})


def noise(x,g,band):
    """White noise diagnostic only, not a bound. No assurance from -3 dB or normal mode."""
    resist=1/(1/x[0]+1/x[1])+1/(1/x[2]+1/x[3])
    n=(1+x[2]/x[3])
    e=math.sqrt((55e-9)**2+4*1.380649e-23*398.15*resist+(100e-15*resist)**2)
    fa=350000/n
    fo=1/(2*math.pi*100.*4.7e-9)
    effective=math.pi/2*fa*fo/(fa+fo) if band==0 else band
    sigma=e*n*math.sqrt(effective)
    spare=result(x,g,60)['extra_per_channel_uV']
    return dict(bandwidth_Hz=effective,amp_one_pole_Hz=fa,white_nV_sqrtHz=e*1e9,white_output_RMS_uV=sigma*1e6,
            output_quasiDC_typ_pp_uV=1.1*n,guard_over_rms=spare/(sigma*1e6),
            max_bw_quarter_mV_3sigma=(.00025/(3*e*n))**2,max_bw_thermal_6sigma=(max(0.,spare)/(6e6*e*n))**2,
            spare_3sigma_ppm=result(x,g,60,fnoise=3*sigma)['spare_ppm'],spare_6sigma_ppm=result(x,g,60,fnoise=6*sigma)['spare_ppm'])


def span(x):
    # Recheck actual 256 contact extrema over the continuous branch partition,
    # then the separately retained nominal 170 level table.
    r=test(x)
    nom=[k for k in csv.DictReader((E/'checks/oil-shunt-signs-HOLD.csv').open()) if k['network']=='issued']
    assert len(nom)==170
    l,h,z=o.slopes(x)
    v=max(abs(round(4000*(float(k[f])*rate+j*z))/4000./o.BASEGAIN-float(k[f])-sign*.0006)
            for k in nom for f,rate,j,sign in product(('low_V','high_V'),(l,h),o.DIR,o.DIR))
    y=min((float(k['raw_span_V'])+.000251)*l/LOW-.000251-.100002 for k in nom)
    return dict(visible_mV=v*1e3,visible_spare_uV=y*1e6,adc_offset_mV=z*1e3,
        continuous_mV=r['meter_mV'],continuous_spare_uV=r['span_uV'],droop_spare_uV=r['droop_uV'])


def compare(emit):
    limits = [fid(x,g) | test(x) for x,g in options]
    assert limits[0]['steady_uA'] < 380. < limits[1]['steady_uA']
    assert any(a['A'] == 24900 and a['meter_mV'] > 40 for a in limits)
    assert limits[0]['off_uV'] < 0. < limits[-1]['off_uV_1uA']
    emit('alternatives',limits)
    for name,method in (('poweroff',shutdown),('acquisition',span)):
        emit(name,[fid(x,g) | method(x) for x,g in options])
    thermal=[fid(x,g) | drift(x,g) for x,g in options]
    assert thermal[2]['spare_60_ppm']<0. and all(t['spare_60_ppm']>0. for t in thermal[3:6])
    assert max(t['spare_60_age_ppm'] for t in thermal) < 0.
    emit('thermal', thermal)
    emit('debits',[fid(x,g) | result(x,g,k) for x,g in options for k in (60,65,85,125)])
    emit('linear',[fid(x,g) | lin(x,g,k) for x,g in options for k in (60,65,85,125)])
    emit('noise',[fid(x,g) | noise(x,g,b) for x,g in options for b in (967.6,1000,1500,2000,0)])


def grid():
    from run_quartets import E96
    bottom = [q for q in E96 if q>=348]+[q*10 for q in E96 if q<=121]
    negative = [q for q in E96 if q>=300]+[q*10 for q in E96 if q<=121]
    for a in (q*100 for q in E96 if 127<=q<=383):
        for b in bottom:
            if cap((a,b),ip=1e-6)>.3 or (a+b)*.998 < 5.10e6/379.:
                continue
            for d in negative:
                c0 = (o.BASEGAIN*(1+a/b)-1)*d
                for c in (q*100 for q in E96 if 100<=q<=383):
                    if abs(c-c0)>.0058*c0 or (c+d)*.998<10000:
                        continue
                    if .800<o.gain((a,b,c,d))<.810:
                        yield a,b,c,d


def search(emit):
    grades = (TINY,(5,2,2,2),(2,2,5,2),(5,2,5,2))
    passed = [0]*len(grades)
    best = [None]*len(grades)
    strict = [0]*len(grades)
    best_strict = [None]*len(grades)
    useful = 0
    for count,x in enumerate(grid(),1):
        t = test(x)
        if t['meter_mV']>40 or t['droop_uV']<=0 or t['settle_ms']>=20:
            continue
        useful += 1
        for j,g in enumerate(grades):
            margin = result(x,g,60,quick=True)['spare_ppm']
            passed[j] += int(margin>0)
            # Charge the empty filter, opposed return swing, arbitrary
            # discharge and line loading independently from the DC test.
            if (x[0]*.99*379.e-6 >= 5.30+.15 and
                    t['off_uV_1uA']>100000 and t['load_opa']>=10000 and
                    cap(x[2:],ip=1.e-6,v=5.55)<.3 and
                    (4.55/2.-.1)*.998*(x[2]+x[3])>4.25e4):
                strict[j] += int(margin>0)
                if best_strict[j] is None or margin>best_strict[j]['spare_ppm']:
                    best_strict[j]=fid(x,g)|t|dict(spare_ppm=margin)
            if best[j] is None or margin > best[j]['spare_ppm']:
                best[j] = fid(x,g) | t | dict(spare_ppm=margin)
    assert (count,passed[0],passed[-1]) == (28503,18232,0)
    emit('e96',[dict(combinations=count,acquisition=useful,admitted=p,**b)
                for p,b in zip(passed,best)])
    emit('e96-opposed',[dict(combinations=count,acquisition=useful,admitted=p,**b)
                         for p,b in zip(strict,best_strict)])
