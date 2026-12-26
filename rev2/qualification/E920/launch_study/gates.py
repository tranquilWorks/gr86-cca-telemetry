"""Replay the fitted handoff endpoints before any physical gate change."""
import csv
import numpy as np
from itertools import product
from plant import BASE
import input_shunt as handoff


def endpoints():
    # Keep initial timing, transfer, source, leakage and logic extremes from
    # the independent early matrix. Add the full base starts to each extreme.
    with (BASE/'buck'/'watch-shunt-HOLD.csv').open() as fp:
        raw=list(csv.reader(fp))
    points={tuple(map(float,r[16:]))for r in raw[1:]if r[7]=='True'}
    return sorted(points)


def gate_points():
    pts=endpoints()
    for r,cap in ((47.,1500.),(39.,1800.),(33.,1800.),(33.,2200.),(30.,2200.),(27.,2200.),(24.,2700.),(20.,2700.),(21.,2700.),(22.,2700.),(22.,3300.),(20.,3300.)):
        d=.005
        q=handoff.solve(pts,12.,1.,cap,33.,r,d,buf=1)
        def val(name):
            return min(q[name])-2*d
        for rs in (0.,3.2,4.1,4.3):
            # Slowest discharge with all R1408/current errors opposing.
            # At steady gate X the source rises to the resistor fraction.
            # A 30mV source/ground debit is assessed separately.
            source=5.10*rs/18.4
            lim=2.50+source+.030
            capmax=cap*1.06+650.+6.
            g=r*1.035
            tau=g*capmax*.001
            for leak in (10.,20.,40.):
                top=4.65-g*leak*.001
                charge=-tau*np.log1p(-lim/top)if top>lim else -1.
                yield dict(R1408_k=r,C1411_pF=cap,Cp_rows=len(pts),turn_us=val('turn'),release_us=val('separation'),
                      dump_R=rs,source_V=source,gate_limit_V=lim,gate_leak_uA=leak,max_leak_uA=(4.65-lim)*1e3/g,
                      gate_top_V=top,strong_us=charge,stable=charge>0. and charge<=300. and min(val('turn'),val('separation'))>0.)
if __name__=='__main__':
    for r in gate_points():
        if r['gate_leak_uA']==40 and r['dump_R']==4.3:
            print(*[r[k]for k in ('R1408_k','C1411_pF','turn_us','release_us','max_leak_uA','strong_us')],flush=True)


def matrix(pull=21.):
    critical=[]
    for tag,rows,_,buf,step,enabled in handoff.trial():
        if not enabled:continue
        out,w=handoff.summarize(tag,rows,(12.,1.,2700.,33.,pull),buf,step,True)
        critical.extend(w)
        yield from out
    refine=[]
    for step in (.002,.001):
        out,_=handoff.summarize(f'refine-{step:g}',list(dict.fromkeys(critical)),(12.,1.,2700.,33.,pull),1,step,True)
        yield from out
        refine.append(out)
    for a,b in zip(*refine,strict=True):
        assert abs(a['worst']-b['worst'])<.015, (a,b)


def threshold(source_max=4.30):
    # R1409 >=14.77 ohm, no help from RDS(on), terminals/copper.
    # Source lead, return rise and wave uncertainty are separate debits.
    return 2.50+5.10*source_max/(14.77+source_max)+.030


def falling(wave,R,C,leak,hold,gate0):
    """Exact affine source between observations. Track the high-water mark."""
    tau=R*C*.001
    gate=gate0
    peak=gate0
    t_peak=0.
    for (t0,x0),(t1,x1) in zip(wave,wave[1:]):
        if hold>=t1:continue
        slope=(x1-x0)/(t1-t0)
        a=max(t0,hold)
        start=x0+slope*(a-t0)-R*leak*.001
        def at(u):
            return start+slope*(u-tau)+(gate-start+slope*tau)*np.exp(-u/tau)
        if slope:
            ratio=(gate-start+slope*tau)/(slope*tau)
            if 1.<ratio<np.exp((t1-a)/tau):
                stationary=tau*np.log(ratio)
                y=at(stationary)
                if y>peak:peak=y;t_peak=a+stationary
        gate=at(t1-a)
        if gate>peak:peak=gate;t_peak=t1
    return peak,t_peak,gate


def collapse(pull=21.,cap=2700.):
    from collections import defaultdict
    import math
    root=BASE/'buck'
    with (root/'watch-shelf-HOLD.csv').open()as fp:
        kind={r['case']:r['kind']for r in csv.DictReader(fp)}
    samples=defaultdict(list)
    with (root/'watch-shelf-wave-HOLD.csv').open()as fp:
        for r in csv.DictReader(fp):
            samples[r['case']].append((float(r['t_us']),float(r['supply_V'])))
    assert len(samples)==len(kind)==124
    for R,C,leak in ((pull*.965,cap*.94+130+2,-10.),(pull*1.035,cap*1.06+650+6,40.)):
        for i,wave in samples.items():
            for hold in (0.,50.):
                peak,t,end=falling(wave,R,C,leak,hold,0.)
                yield dict(case=i,kind=kind[i],R_k=R,C_pF=C,gate_uA=leak,blocked_us=hold,
                      strongest_V=peak,t_peak_us=t,end_V=end,end_us=wave[-1][0],
                      exceeds_2V50=peak>=2.5,full_drive_headroom_V=peak-threshold())


def recovery():
    # X is already >=4.65V at t=0 on the reference rows. Simultaneous
    # qualification of U1402 can be late by one expiry of its delay;
    # the EARLIEST 12 ms, with X late relative to MR, is limiting here.
    import math
    for rs,cap,rpull,leak,x,block in product((4.30,4.6),(2700.,3300.),
             (20.,21.,22.,47.),(10.,40.,50.),(4.125,4.65,5.10),(0.,250.,500.,750.,1000.,2000.)):
        g=rpull*1.035
        target=threshold(rs)
        top=x-g*leak*.001
        # Start with the entire I*R depression, no lower-clamp credit.
        tau=g*(cap*1.06+650.+6.)*.001
        if top<=target:elapsed=-1.
        else:elapsed=tau*math.log(x/(top-target))
        valid=elapsed>=0.
        dwell=(12000.-block-elapsed-4.1) if valid else 0.
        yield dict(Rs_ohm=rs,C_pF=cap,R_k=rpull,leak_uA=leak,X_V=x,
                   late_X_us=block,gate_asymptote=top,target=target,tau_us=tau,
                   crossing_us=elapsed,qualifies_750us=valid and elapsed<=750.,
                   before_earliest_EN_us=dwell,spare_us=dwell-11000.,
                   required=rs==4.3 and cap==2700. and rpull==21. and
                      leak<=40 and x>=4.65 and block<=500.)


def rebound(limit=.10,pull=21.):
    """Require 75 or 100 mV absolute instead of 150 mV until U1401 is enabled.

    The original model posits 50 mA limiting sink and 650 pF incremental
    Q1402. Subtract 50 or 75 mV for a below-ground source when G falls.
    The legacy workbook is read into an isolated namespace and unchanged.
    """
    import inspect
    from types import FunctionType
    source=inspect.getsource(handoff.solve)
    old="('Q',h<=.15)"
    if source.count(old)!=1 or limit not in (.10,.075):
        raise ValueError('gate trajectory source mismatch')
    ctx=vars(handoff).copy()
    exec(compile(source.replace(old,f"('Q',h<={limit})"),'<100mV-discharge>','exec'),ctx)
    summary=FunctionType(handoff.summarize.__code__,ctx)
    critical=[]
    for tag,rows,_,buf,step,enabled in handoff.trial():
        if not enabled:continue
        out,w=summary(tag,rows,(12.,1.,2700.,33.,pull),buf,step,True)
        critical.extend(w)
        for a in out:
            if a['location']=='late_gate_V':
                a['bound']=limit;a['margin']=limit-a['worst'];a['within']=a['margin']>0.
            yield a
    for step in (.002,.001):
        out,_=summary(f'refine-{step:g}',list(dict.fromkeys(critical)),(12.,1.,2700.,33.,pull),1,step,True)
        for a in out:
            if a['location']=='late_gate_V':
                a['bound']=limit;a['margin']=limit-a['worst'];a['within']=a['margin']>0.
            yield a


def source_margin(extra=False,local=False):
    """Differential VGS hypotheses, including an offset *before* conduction.

    Estimate displacement while off using a static lower bound. Once Q1402
    conducts, lifted source voltage opposes further turn-on. The opposite
    release retains 75 mV of total negative source allowance.
    """
    import inspect
    from types import FunctionType
    source=inspect.getsource(handoff.solve)
    profiles=(
       (3300.,20.,.050,.020),(3000.,20.,.030,.020),(3000.,21.,.030,.020),
       (2700.,20.,.005,.060),(2700.,21.,.010,.060),(3000.,21.,.030,.060),
       (3000.,20.,.030,.060),(3300.,20.,.030,.040),
    ) if extra else (
       (2700.,20.,.030,.060),(2700.,21.,.030,.060),
       (3300.,20.,.030,.060),(3300.,20.,.030,.020),(3300.,20.,.050,.060))
    if local:
        profiles=((2700.,20.,.001,.060),(2700.,21.,.001,.060),
                  (3300.,20.,.001,.020),(3000.,20.,.001,.020))
    for cap,pull,correction,tolerance in profiles:
        src=source
        for old,new in [("('Q',h<=.15)","('Q',h<=.075)"),
                        ("('Q',h>=.22)",f"('Q',h>={.220-correction})"),
                        ('capdump*(1+cal*.06)',f'capdump*(1+cal*{tolerance})')]:
            if src.count(old)!=1:raise ValueError('differential solver changed')
            src=src.replace(old,new)
        scope=vars(handoff).copy()
        exec(compile(src,'<source-offset>', 'exec'),scope)
        summary=FunctionType(handoff.summarize.__code__,scope)
        critical=[]
        def record(rows):
            for q in rows:
                if q['location']=='late_gate_V':
                    q.update(bound=.075,margin=.075-q['worst'],within=q['worst']<.075)
                # An apparent +1.73e-17 us at two 10 ns bins is zero.
                # Save and reject it, including when the finer solve clears.
                margin=q['margin']
                if abs(margin)<1.e-9:
                    q.update(margin=0.,within=False)
                yield dict(Vsource_min=-correction,C1411_tol=tolerance,raw_margin=margin,**q)
        for key,rows,_,buf,dt,normal in handoff.trial():
            if not normal and not key.startswith('weak-'):continue
            result,w=summary(key,rows,(12.,1.,cap,33.,pull),buf,dt,normal)
            if normal:critical.extend(w)
            yield from record(result)
        for dt in (.002,.001):
            out,_=summary(f'refine-{dt:g}',list(dict.fromkeys(critical)),(12.,1.,cap,33.,pull),1,dt,True)
            yield from record(out)


def charge_budget():
    """Oppose steady source rise and charge loss with the same dump branch.

    A 4.30 ohm equivalent source and a 14.77 ohm drain imply 19.07 ohms
    even at zero MOS resistance. In parallel, retain the earlier control
    using 18.40 ohms regardless of the effective source.
    """
    import math
    for k,c,tol,rd_floor,x,loss,delay,reference in product(
            (20.,21.),(2700.,3000.,3300.),(.02,.04,.06),(14.1,14.77),
            (4.65,5.10),(40.,50.),(0.,500.,1000.),(.03,.05)):
        peak_source=5.10*4.30/(rd_floor+4.30)+reference
        threshold=2.50+peak_source
        top=x-loss*k*1.035*.001
        tau=k*1.035*(c*(1.+tol)+650.+6.)*.001
        # Zero net initial gate and an independently discharged RC.
        strong=-tau*math.log1p(-threshold/top) if top>threshold else -1.
        # Also assume full negative leakage depression just before X rise.
        worst=tau*math.log(x/(top-threshold))if top>threshold else -1.
        rest=12000.-delay-4.1-worst if worst>=0. else 0.
        # At a step after sustained leakage, (X - G) / R starts at
        # X/R + Ileak if the same actual R was present throughout.
        load=1000.*x/(k*.965)+loss
        yield dict(R1408_k=k,C1411_pF=c,C_tol=tol,Rdrain=rd_floor,X=x,loss_uA=loss,
                   delay_us=delay,offset_V=reference,gate_strong_V=threshold,
                   rail_headroom_V=top-threshold,tau_us=tau,from_zero_us=strong,
                   local_300us=strong>=0. and strong<=300.,depressed_us=worst,
                   strong_dwell_us=rest,prior_11ms=rest>=11000.,initial_uA=load,
                   shunt_spare_uA=310.-load)
