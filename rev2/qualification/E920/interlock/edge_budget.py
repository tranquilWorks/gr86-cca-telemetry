"""Independent card-edge, phase, high/low window and supply cross-check."""
import csv
from functools import lru_cache
from itertools import product
from check import BASE,require
from limits_io import charge_ns


def service():
    with (BASE.parent/"auxiliary/terminals-HOLD.csv").open() as f:
        data=[r for r in csv.DictReader(f) if r["overload"]=="False" and r["phase"].startswith("traffic")]
    key=lambda r:tuple(r[k] for k in ("phase","style","hot_factor","return_to"))
    logic={key(r):float(r["terminal_V"]) for r in data if r["load"]=="U201.2"}
    cards={key(r):3.+.001*float(r["J801_spare_mV"]) for r in data if r["load"]=="U801.1"}
    return [(logic[k],logic[k]-cards[k]) for k in cards]


@lru_cache(None)
def excitation(v,drop,c,clamp,ron):
    ratio=(v-drop)/v
    values=[]
    for line,is_clk in (("clk",True),("out",False),("in",False)):
        # The receiver sees 1/4 and 5/8 of its *own* rail at the card,
        # 1/4 and 3/4 at the MCU. The directions have different drivers.
        vmax=v-drop if line=="in" else v
        lo=.25/ratio if line=="in" else .25*ratio
        hi=.75/ratio if line=="in" else .625*ratio
        for edge,f0,f1 in (("up",lo,hi),("down",1.-hi,1.-lo)):
            earliest=1.e4
            latest=slow=0.
            for corner,cap,driver in product((-1,1),(16.,c),(10.,50.)):
                series=47*(1.+corner*.033) if is_clk else 0.
                sw=(ron if is_clk else 4.5) if corner>0 else 0.
                resistance=driver+series+sw
                adj=.55*corner
                win=vmax-.001*adj*resistance
                def point(frac):
                    return charge_ns(win,frac*vmax/win,cap,resistance,
                                    (clamp if corner>0 else 25.)-adj)
                a,b=point(f0),point(f1)
                earliest=min(earliest,a)
                latest=max(latest,b)
                slow=max(slow,b-a)
            values.append((line,edge,earliest,latest,slow))
    return values


def extremes(points,load,clamp,ron):
    traces=[x for v,drop in points for x in excitation(v,drop,load,clamp,ron)]
    def group(name):
        return [(early,late,ramp) for k,_,early,late,ramp in traces if k==name]
    def low(name):return min(x[0] for x in group(name))
    def high(name):return max(x[1] for x in group(name))
    return low("clk"),high("clk"),low("out"),high("out"),high("in"),max(x[2] for x in group("clk"))


def verify(emit):
    physical=service()
    require(len(physical)>0 and min(v for v,drop in physical)>=3.11605
            and max(abs(d) for v,d in physical)<.05,"coupled terminal range")
    conditions={
        "steady":(physical,20.,16.),
        "independent":(list(product((3.11605,3.46),(0.,.05))),20.,16.),
        "loss":(list(product((3.,3.11605,3.46),(-.05,0.,.30))),20.,16.),
        "weak":(list(product((3.11605,3.46),(0.,.05))),15.,25.)}
    rows=[]
    for (name,(vc,drive,ron)),load in product(conditions.items(),(38.,40.)):
        ce,cl,de,dl,rd,ramp=extremes(vc,load,drive,ron)
        for (khz,h,dout),sign,ppm,duty,skew in product(((320,10,90),(10000,16,90),
                    (10000,16,180),(20000,8,180),(20000,8,90)),
                    (-1,1),(-5000.,5000.),(.4,.45,.5,.55,.6),(2.,5.)):
            period=1e6/(khz*(1.+ppm*1e-6))
            host=1e6*h/(160000*(1.+ppm*1e-6))
            # If a half-cycle edge denotes the falling reference rather
            # than an independent quadrature tap it follows actual duty.
            # Oppose both, and both signs of a quarter-cycle delay.
            sample=duty*host if dout==180 else host*.25
            hold_ref=sample if sign>0 else host-sample
            ideal=host*(dout/360. if sign>0 else 1.-dout/360.)
            early=min(ideal,hold_ref)
            late=max(ideal,hold_ref)
            setup=period-late+ce-dl-5.-skew
            hold=early+de-cl-5.-skew
            high=period*duty+ce-cl-10.-skew
            low=period*(1.-duty)+ce-cl-10.-skew
            gap=period-cl-rd-skew-(14 if khz>400 else 50)
            target=name in ("steady","independent") and skew==2. and .45<=duty<=.55 and (
                (dout==180 and h==8) or (dout==90 and h!=8))
            rows.append(dict(profile=name,loaded_tracking_cases=len(vc),maximum_delta_V=max(v[1] for v in vc),
                minimum_host_V=min(v[0] for v in vc),request_kHz=khz,host_divider=h,
                DOUT=dout,edge_sign=sign,ppm=ppm,duty=duty,skew_ns=skew,peak_cap_pF=load,
                low_drive_mA=drive,Ron_high_ohm=ron,launch_min_ns=early,launch_max_ns=late,
                fitted=target,setup_spare_ns=setup,hold_spare_ns=hold,
                pulse_high_spare_ns=high,pulse_low_spare_ns=low,CLK_slew_spare_ns=10.-ramp,
                full_return_available_ns=gap,half_return_available_ns=gap-period*.5,
                negative_phase_spare_deg=hold*360/host,positive_phase_spare_deg=setup*360/host))
    emit("clock-balance",rows)
    keys=("setup_spare_ns","hold_spare_ns","pulse_high_spare_ns","pulse_low_spare_ns",
          "CLK_slew_spare_ns","full_return_available_ns")
    chosen=[r for r in rows if r["fitted"]]
    require(all(min(r[k] for k in keys)>0 for r in chosen) and
            any(r["hold_spare_ns"]<0 for r in rows if r["host_divider"]==8 and r["DOUT"]==90)
            and any(r["half_return_available_ns"]<0 for r in chosen),"clock polarity and pulse")
    print("Duty balance fitted",len(chosen),*(min(r[k] for r in chosen) for k in keys))
