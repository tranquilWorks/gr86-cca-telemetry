"""Installed C170 lead and capacitance placement. Explicit alternate and loss controls."""
from itertools import product
from concurrent.futures import ProcessPoolExecutor
from math import log10
from pathlib import Path
from tempfile import TemporaryDirectory
import os
from crossed import batches
from experiment import trial
from frequency import linearize
from limits import LINK_MIN,LINK_MAX,FMIN,FSW_KHZ,FMAX,PROTECTION_A
from report import require
from witness import simulator,solve,loop_ok


def inventory(emit):
    records=[]
    # The 10 uF KEMET sheet states 3% per decade-hour. Treat 1 hour
    # as a sensitivity origin, never as a production measurement time.
    # The 22 uF, small ceramics and potential C409 duplicate are independent.
    for years,reference,age22,k22,k801,small in product(
            (.5,1.,5.,10.),(1.,100.),(.70,.85,.90,1.),(.75,.90,.95,1.),
            (.4,.8,1.),(.60,.95)):
        age801=1.-.03*log10(years*365.25*24/reference)
        one=22.*.90*.85*age22*k22
        bypass=.8*.85*age22*small
        local=3*one+.1*bypass
        remote=2*one+6.4*bypass
        at801=10.*.95*.85*age801*k801
        records.append(dict(years=years,reference_h=reference,age_factor_C801=age801,
                age_factor_others=age22,bias22=k22,bias801=k801,bias_small=small,
                local_uF=local,C801_uF=at801,remote_uF=remote+at801,
                substituted_1p5u_uF=remote+1.5,SD_board_uF=one+.1*bypass,
                local_margin_uF=local-40.,remote_margin_uF=remote+at801-38.,
                SD_board_margin_uF=one+.1*bypass-12.,
                min_bias22_local=(40.-.1*bypass)/(66.*.90*.85*age22),
                min_bias22_remote=(38.-6.4*bypass-at801)/(44.*.90*.85*age22)))
    emit("bank-life",records)
    require(any(d["local_margin_uF"]<0 and d["remote_margin_uF"]<0 for d in records) and
            any(d["local_margin_uF"]>0 and d["remote_margin_uF"]>0 and
                d["years"]==10 for d in records),"bias/aging controls")


def choices():
    # Capture actual divider pole variation. Keep the original 1000 ppm
    # additional drift in every candidate case. A 1.5 uF alternative near
    # C801 needs weight 2.3 to retain the tested lower voltage point.
    for name,remote,weight,clocks in [
        ("fitted",38.,10.,(FMIN,FSW_KHZ,FMAX)),
        ("less-at-C801",38.,6.3,(FMIN,FSW_KHZ,FMAX)),
        ("single-shunt-C801-4u7",35.,4.7,(450.,FMIN)),
        ("C801-4u7",35.,4.7,(FMIN,500.,525.,750.)),
        ("C801-4u7-depleted",34.,2.3,(FMIN,500.,525.,750.)),
        ("fitted-less-bias-retention",35.,10.,(FMIN,500.,525.))]:
        for f in clocks:
            yield name,remote,weight,f


def samples():
    for name,remote,weight,f in choices():
        # Very fast edge at low L. Force the previous cold miss, the
        # opposite reference and the most sensitive switching phases.
        for sign,phase,bank,esr in product((-1,1),(.0,.05,.1,.25,.4,.5,.55,.75,.95),
                                          (8.,12.),(.001,.010)):
            yield dict(mode=name,temperature=-40,level=sign,vin=5.10,freq=f,L=4.352,
                  esr=esr,esl=.00025,card=bank,link=.092 if name.startswith("single-shunt-") else LINK_MIN,cff=323.4,shaped=True,
                  cs=40.,cb=remote,c801=weight,phase=phase)


def compute(job):
    exe,chunk=job
    inputs=[]
    for i,p in chunk:
        kw=p
        inputs.append(trial("S%05d"%i,kind="simultaneous",fitted=True,pulses=1,
                            hold=1000.,dt=.005,**kw))
    return solve(exe,inputs)


def check(emit):
    results=[]
    with TemporaryDirectory() as temp:
        exe=simulator(Path(temp))
        with ProcessPoolExecutor(min(5,max(1,int(os.getenv("AUX_JOBS","4"))))) as pool:
            all_cases=[case for rows in pool.map(compute,((exe,grp) for grp in
                         batches(enumerate(samples()),24))) for case in rows]
    for name,remote,weight,f in choices():
        cases=[x for x in all_cases if x["mode"]==name and x["f_kHz"]==f]
        loop=[]
        for t,sign,L,bank,r in product((-40,125),(-1,1),(4.352,5.44,8.16),
                                    (0.,12.,34.476),(.001,.010)):
            cfg,_=trial("loop",mode=name,temperature=t,level=sign,vin=4.55,
                freq=f,L=L,esr=r,esl=.00025,card=bank,cff=336.6,link=.108 if name.startswith("single-shunt-") else LINK_MAX,
                cs=40.,cb=remote,c801=weight,fitted=True,shaped=True)
            row,_=linearize(cfg,(.6586 if bank else .475)+PROTECTION_A)
            loop.append(row)
        lo=min(cases,key=lambda d:d["lower_guard_mV"])
        hi=min(cases,key=lambda d:d["upper_guard_mV"])
        results.append(dict(branch=name,mandatory=name in ("fitted","less-at-C801"),
            local_uF=40.,remote_uF=remote,C801_nominal_weight=weight,
            effective_C801_uF=lo["C801_effective_uF"],clock_kHz=f,
            steps=len(cases),step_failures=sum(not x["admitted"] for x in cases),
            low_mV=lo["lower_guard_mV"],low_phase=lo["phase_fraction"],
            high_mV=hi["upper_guard_mV"],high_phase=hi["phase_fraction"],
            loops=len(loop),loop_failures=sum(not loop_ok(r) for r in loop),
            phase_deg=min(x["phase_margin_deg"] for x in loop),
            gain_dB=min(x["gain_margin_dB"] for x in loop)))
    emit("shaping",results)
    required=[d for d in results if d["mandatory"]]
    print("Installed divider and distribution sensitivities",sum(x["steps"] for x in required),
           sum(x["loops"] for x in required),min(x["low_mV"] for x in required),
           min(x["high_mV"] for x in required))
    require(all(x["steps"]==72 and x["loops"]==72 and x["loop_failures"]==0
                and x["step_failures"]==0 for x in required)
            and any(x["step_failures"] for x in results if "4u7" in x["branch"]),
            "C801 allocation and lead sensitivity")
