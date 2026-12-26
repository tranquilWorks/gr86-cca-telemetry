"""OIL_5V, X and U502 terminal timing with the oil excitation supply disconnected.

Compute voltage excess before the input clamp can conduct. A positive
unclamped crossing is an obligation to measure the real pin and current.
Keep the terminal short, clamped-current and backfed-source tests separate.
"""
from itertools import product
from math import exp,log,sqrt
from report import require

# Only the 20k/16k pair has 499 ohm lower arms. No availability,
# temperature, analog noise or calibration credit follows from these trials.
PAIRS=((12700.,10000.),(18000.,14300.),(22600.,18000.),(24900.,20000.),(20000.,16000.))
RX=1./(1./(10000.+2490.+15.8)+1./(4990.+1000.))
CXS=(13.2+128.+28.+6.65+2.135,66.+200.+44.+20.+6.1,
     102.96+288.+68.64+31.2+9.516)
OILS=(64.+18.71*.2,100.+18.71,144.+18.71*1.1*1.15*1.02,144.+18.71*1.1*1.15*1.02+100.)


def lower(top):
    return 499. if top==20000. else 1000.


def taps(top,local,shift):
    rt=top*.99
    rb=1.01*lower(top)
    ratio=rb/(rt+rb)
    # R1218 and the voltage divider, allowing 5% on R1218. No current
    # through the optional external harness or the ethanol pull-up.
    pull=1./(1./(rt+rb)+1./105000.)
    return ratio,pull,rt*rb/(rt+rb)*local*.001,(1.-ratio)*shift


def paired(top,cap,ioil,cx,current,release,tail,local=1.56,shift=0.,start=5.1):
    # ms, V, ohm, mA and microfarad throughout. At X=4.125 V remove
    # upstream support, leave a constant draw to the release point,
    # then make that load proportional to voltage. A fixed extra sink
    # down to zero volts is not required for a possible crossing.
    k,r,base,off=taps(top,local,shift)
    # Solve both oil-storage states with the filter charge included
    # explicitly. The divider resistor carries (Vo-Vf)/Rt, including
    # charge that flows back from the input capacitor on the descent.
    gt=1./(top*.99)
    rb=lower(top)*1.01
    gb=1./rb
    gl=1./105000.
    tr=1000.*((gt+gl)/cap+(gt+gb)/local)
    det=1.e6*(gt*gb+gt*gl+gb*gl)/(cap*local)
    fast=.5*(tr+sqrt(tr*tr-4.*det))
    to,tf=fast/det,1./fast
    ie=r*(ioil*.001-shift/(top*.99+rb))
    tx=RX*cx*.001
    tp=tx*log((4.125+RX*current*.001)/(release+RX*current*.001))
    rt=1./(1./RX+tail*.001/release)
    ta=rt*cx*.001
    require(release>1. and to>tf and 0.<k<.1,"withdrawal parameters")

    # Stop the constant load as soon as OIL reaches 3 V. For large
    # loads the input filter can retain more than 300 mV at that
    # instant. Bound its release below before assuming any decay.
    def rail(t):
        return (start+ie)*((to-base)*exp(-t/to)+(base-tf)*exp(-t/tf))/(to-tf)-ie
    left,right=0.,to*log((start+ie)/(3.+ie))
    for _ in range(34):
        t=.5*(left+right)
        if rail(t)>3.:left=t
        else:right=t
    end=right
    def sample(t):
        z=exp(-t/to)
        f=exp(-t/tf)
        a=release*exp((tp-t)/ta) if t>=tp else (
              (4.125+RX*current*.001)*exp(-t/tx)-RX*current*.001)
        o=rail(t)
        v=k*((start+ie)*(to*z-tf*f)/(to-tf)-ie)+off
        return v-a,t,a,o,v
    first=sample(min(tp,end))
    last=sample(end)
    require(abs(last[3]-3.)<1e-6,"finite exposure endpoint")
    # After 3 V allow no further OIL discharge. The passive filter
    # still settles to at most 3*k+off with time constant base.
    if last[4]>=.30:
        deadline=end+base*log((last[4]-3.*k-off)/(.299-3.*k-off))
        require(last[4]-sample(deadline)[2]<.30,"late filter charge")
    # The pin falls monotonically. Before release, the available X
    # voltage is already above its maximum. For ta>=to a sufficient
    # global upper bound follows directly from Vx>=release*exp(-t/to).
    # Otherwise the ratio |dVf/dt|/|dVx/dt| grows monotonically, since
    # ta<to and tf<to. Bracket the only stationary point analytically.
    peak=max(first,last)
    if tp<end and ta<to:
        left,right=tp,end
        for _ in range(50):
            t=.5*(left+right)
            vf=k*(start+ie)*(exp(-t/to)-exp(-t/tf))/(to-tf)
            vx=release*exp((tp-t)/ta)/ta
            if vf<vx:left=t
            else:right=t
        peak=max(peak,sample(.5*(left+right)))
    else:
        require(k*(start+ie)*to/(to-tf)-k*ie+off<release,
                "slow X comparison")
        # For t<=end, ie*(1-z)>=0. Use the filter's largest lag
        # plus k*start*z, allowing the slope through the whole interval.
        upper=off+k*(start+ie)*tf/(to-tf)
        require(upper<.30 and k*start<release,"slow X derivative bound")
    return dict(top_ohm=top,oil_uF=cap,oil_mA=ioil,X_uF=cx,active_mA=current,
          release_V=release,tail_mA_at_release=tail,tail_total_ohm=rt,local_uF=local,
          GND_V=shift,start_OIL_V=start,release_ms=tp,oil_to3V_ms=end,
          ta_ms=ta,to_ms=to,screened_delta_V=peak[0],time_ms=peak[1],
          analog_V=peak[2],oil_V=peak[3],pin_V=peak[4],
          landing_slope_V_ms=peak[2]/ta if peak[1]>=tp else "",
          margin_mV=(.30-peak[0])*1000.,
          crossing_before_3V=peak[0]>.30,flow_at_X50mV_mA=50./rt)


def paired_table(emit):
    # Realizable loss of input. No continued +5.3 V source, no
    # amplifier input driving the capacitor and no discharge pulse.
    trials=[]
    for oil,load,cx,tail in product(OILS,(0.,.3,1.,7.5,75.),CXS,
                       (0.,.25,.5,1.,2.,3.,5.,7.5,10.,20.,50.)):
        trials.append(paired(12700.,oil,load,cx,55.,1.8,tail))
    emit("oil-paired",trials)
    # Hold loading, stored charge and return variation at their simultaneous
    # adverse endpoints. Add 1 uA pin current and 100 mV reversal afterwards.
    present=[]
    for oil,load,cx,tail,shift in product(OILS,(0.,.3,1.,7.5,75.),CXS,
                       (0.,.25,.5,1.,2.,3.,5.,7.5,10.,20.,50.),(0.,.05)):
        point=paired(20000.,oil,load,cx,55.,1.8,tail,shift=shift,start=5.30)
        # A constant 1 uA can lift the input by no more than Rb times
        # the current even with the upper branch open.
        point["guard_mV"]=point["margin_mV"]-100.-.50399
        present.append(point)
    emit("oil-256-paired",present)
    require(min(r["guard_mV"] for r in present)>0. and len(present)==1320,
            "passive input under joint charge and return reversal")
    cutoffs=[]
    for c,load,cx,active,release in product(OILS,(0.,.3,1.,7.5,75.),CXS,
                       (10.,55.),(1.8,2.7)):
        def exposure(t):
            return paired(12700.,c,load,cx,active,release,t)
        lo,hi=0.,active
        if exposure(hi)["crossing_before_3V"]:
            for _ in range(32):
                t=.5*(lo+hi)
                if exposure(t)["crossing_before_3V"]:hi=t
                else:lo=t
            cutoff=hi
        else:cutoff=""
        r=exposure(hi)
        cutoffs.append(dict(oil_uF=c,oil_mA=load,X_uF=cx,active_mA=active,
                  release_V=release,crosses_by_active_mA=cutoff!="",
                  extra_mA_at_release=cutoff,at_50mV_uA=50e3/r["tail_total_ohm"] if cutoff!="" else "",
                  required_R_ohm=r["tail_total_ohm"] if cutoff!="" else "",
                  at_X_V=r["analog_V"],at_oil_V=r["oil_V"],at_ms=r["time_ms"]))
    emit("oil-threshold",cutoffs)
    native=[r for r in trials if r["oil_uF"]<=OILS[2]]
    bare=[r for r in native if r["tail_mA_at_release"]==0.]
    require(all(not r["crossing_before_3V"] for r in bare),"passive bleed case")
    require(any(r["crossing_before_3V"] and r["tail_mA_at_release"]==7.5
          and r["oil_mA"]==0. for r in native) and
            all(not r["crossing_before_3V"] for r in native if r["oil_mA"]>=7.5),
            "live oil discharge cases")
    print("255 U502 finite source crossings, no harness storage / 7.5mA or higher",
        sum(r["crossing_before_3V"] for r in native),
        sum(r["crossing_before_3V"] for r in native if r["oil_mA"]>=7.5))


def choices(emit):
    out=[]
    for (top,feedback),external,shift in product(PAIRS,(5.10,5.15,5.30,5.55,9.,16.),
                                                           (0.,.015,.050)):
        lo=lower(top)
        gain=(feedback+lo)/(top+lo)
        k,leak,tau,off=taps(top,1.56,shift)
        # Nominal first trim is checked against the logger's pre-existing
        # constant and against both signs of independent initial error.
        def nominal(sign):
            leg=top*(1.-sign*.0001)
            g=feedback*(1.+sign*.0001)
            bottom=lo*(1.+sign*.0001)
            return bottom/(leg+bottom)*(1.+g/(lo*(1.-sign*.0001)))
        low,high=nominal(-1.),nominal(1.)
        maximum=max(abs(v/.8047847652-1.) for v in (low,high))*5100.
        out.append(dict(input_top=top,feedback=feedback,external_V=external,
            GND_V=shift,gain=gain,gain_100ppm_low=low,gain_100ppm_high=high,
            trim_at_5V1_worst_mV=maximum,trim_spare_before_other_errors_mV=40.-maximum,
            unloaded_high_V=external*k+off,unloaded_300mV_spare_mV=(.30-external*k-off)*1000.,
            abs_zero_sink_bound_uA=(external/(top*.99)+shift/(lo*.99))*1e6,
            pin_lag_ms=tau,noise_gain=1.+feedback/lo,
            oil_decay_R=leak))
    emit("oil-alternatives",out)
    by=lambda top:min(q["unloaded_300mV_spare_mV"] for q in out if
                      q["input_top"]==top and q["external_V"]<=5.30)
    require(by(12700.)<0 and by(18000.)<0 and by(22600.)>20.,
              "analog headroom versus return error")
    print("U502 margin incl 50mV return lift at 5.3V",*(by(r) for r,_ in PAIRS))


def assess(emit):
    paired_table(emit)
    choices(emit)


def candidates():
    # Resolve R906, R128, C168 and the individual input branches to
    # assess the common/fast-node approximation. Use the four observed
    # oil output groups and a calibrated screen just above the threshold.
    for top,oil,curr,x,drop in product((12700.,22600.,24900.,20000.),OILS[1:3],
         (0.,.30),(0.,7.5,20.),(None,.2,.3,.4)):
        row=paired(top,oil,curr,CXS[0],55.,1.8,x)
        dr=.0 if drop is None else drop
        tic=4.125*1000./5990.
        final=row['oil_to3V_ms']
        rb=1.01*lower(top)
        begin=5.10*rb/(top*.99+rb)
        ctrl='0' if drop is None else f'max(0,V(pin)-V(a)-{drop})'
        net=f"""Oil finite charge after X isolation
.options method=gear reltol=.00001 abstol=1e-11 vntol=1e-8
C127 c 0 13.2u ic=4.125
R127 c p .014
C131 b 0 128u ic=4.125
R131 b p .049
C140 s 0 28u ic=4.125
R140 s p .010
Rfb p 0 12505.8
R128 p x .04534
C1402 o 0 6.65u ic=4.125
R1402 o x .11
R162 x e 4990
R163 e 0 1000
C168 e 0 2.2u ic={tic:.12g}
R906 x a .95
Ca a 0 2.135u ic=4.125
Vrelease mode 0 pwl(0 0 {row['release_ms']:.12g}m 0 {row['release_ms']+.001:.12g}m 1)
Bx x 0 i=.055*(1-v(mode))+v(mode)*max(0,V(x))*{x}m/1.8
Co oil 0 {oil:.12g}u ic=5.10
R1218 oil 0 105000
R521 oil pin {top*.99:.12g}
R522 pin 0 {rb:.12g}
C521 pin 0 1.56u ic={begin:.12g}
Io oil 0 {curr}m
Bclamp pin sense i={ctrl}
Vprobe sense a 0
Bcheck excess 0 v=V(pin)-V(a)
.tran 25u {final:.12g}m 0 25u uic
.meas tran release WHEN V(x)=1.80 fall=1
.meas tran peak MAX V(excess)
.meas tran source MAX i(Vprobe)
.meas tran oilfinal FIND V(oil) AT={final*.9999:.12g}m
.end
"""
        yield row,drop,net


def correlate(emit,spice,write):
    import csv,os,re,subprocess
    from report import HERE,materialize
    from hashlib import sha256
    from pathlib import Path
    from tempfile import TemporaryDirectory
    jobs=list(candidates())
    materialize('oil-paired.cir',jobs[4][2],write)
    current=next(net for r,d,net in jobs if r["top_ohm"]==20000. and d is None)
    materialize("oil-256-paired.cir",current,write)
    if spice:
        out=[]
        with TemporaryDirectory() as w:
            for row,drop,net in jobs:
                (Path(w)/"check.cir").write_text(net)
                job=subprocess.run([os.environ.get('NGSPICE','ngspice'),'-n','-b','check.cir'],
                     cwd=w,timeout=60,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
                m={k:float(x) for k,x in re.findall(
                      r"^([a-z]+)\s*=\s*([-+.0-9eE]+)",job.stdout,re.M)}
                require(job.returncode==0 and {'release','peak','source','oilfinal'}<=m.keys(),
                    ('oil step',job.stdout[-360:]))
                out.append(dict(input_ohm=row['top_ohm'],C_oil_uF=row['oil_uF'],
                    I_oil_mA=row['oil_mA'],tail_mA_at_1V8=row['tail_mA_at_release'],
                    knee_V="" if drop is None else drop,
                    release_ms=m['release']*1000.,oil_end_V=m['oilfinal'],
                    injection_uA=m['source']*1.e6,voltage_guard_mV=1000.*(.30-m['peak']),
                    deviation_mV=1000.*(m['peak']-row['screened_delta_V']),
                    deck=sha256(net.encode()).hexdigest()))
        emit("oil-branches",out)
    with (HERE/'oil-branches-HOLD.csv').open() as f:
        rows=list(csv.DictReader(f))
    for (_,drop,net),r in zip(jobs,rows,strict=True):
        require(r['deck']==sha256(net.encode()).hexdigest() and
                (r['knee_V']=='' if drop is None else float(r['knee_V'])==drop),
                'oil branch input')
    def sel(r):
        return float(r['input_ohm'])==12700. and r['knee_V']==''
    unbound=[r for r in rows if sel(r) and float(r['tail_mA_at_1V8'])>0.]
    adverse=[float(r['voltage_guard_mV']) for r in unbound]
    delta=max(abs(float(r['deviation_mV'])) for r in unbound)
    require(len(rows)==192 and min(adverse)<0. and max(adverse)>0. and
        delta<2. and max(float(r['injection_uA']) for r in rows)<1000. and
        min(float(r['voltage_guard_mV']) for r in rows if
            float(r['input_ohm'])>=20000. or float(r['tail_mA_at_1V8'])==0.)>0.,
          'charge transfer or voltage knee controls')
    fitted=[float(r['voltage_guard_mV']) for r in rows if float(r["input_ohm"])==20000.]
    require(len(fitted)==48 and min(fitted)>150.,"passive fitted discharge")
    print("256 U502 passive voltage spare mV",min(fitted))
    print("255 U502 paired X dip adverse, max nonzero-tail deviation mV",
          min(adverse),delta)
