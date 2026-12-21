"""Eaton two-cell pack and TPS70936 supply. No credit for internal charging."""
from itertools import product
from math import exp, log, sqrt
import os
import re
import subprocess
import tempfile
from pathlib import Path
from report import materialize, require

HIGH = .47*1.3*1.3
LOW = .47*.9*.7
PIN_R = 340.89
RTC = 45e-6
T0 = 2.
T_OFF = 1800.


def integration(name, deck, names, run, write):
    materialize(name+".cir", deck, write)
    if not run:
        return
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp)/"work.cir"
        path.write_text(deck)
        x = subprocess.run([os.getenv("NGSPICE","ngspice"),"-n","-b",str(path)],cwd=tmp,
                           capture_output=True,text=True,timeout=80,check=True)
        values = dict(re.findall(r"^([a-z0-9_]+)\s*=\s*([0-9eE.+-]+)",x.stdout,re.M))
        require(set(names)<=set(values),x.stdout[-800:])
        return {key:float(values[key]) for key in names}


def lower(v, r, c, esr, leakage, parasitic=10., seconds=298., t_off=T_OFF, rtc=RTC, pin_r=PIN_R):
    # Sink the full drain through the cell ESR also during charging,
    # intentionally pessimistic for external sinks. No cold-start credit.
    total = (leakage+parasitic)*1e-6+rtc
    vfinal = v-total*(r+esr)
    tau = c*(r+esr)
    fraction = 1-exp(-seconds/tau)
    charged = vfinal*fraction
    probe = charged-total*(t_off/c+esr)-rtc*pin_r
    vmax = 2.05+total*(t_off/c+esr)+rtc*pin_r
    available = (v*fraction-2.05-rtc*pin_r)/(fraction*(r+esr)+t_off/c+esr)
    minimum = -tau*log(1-vmax/vfinal) if vfinal>vmax else None
    pickup = -tau*log(1-(2.05+rtc*pin_r+total*esr)/vfinal)
    return dict(C_F=c,feed_V=v,charge_ohm=r,ESR_ohm=esr,leak_uA=leakage,parasitic_uA=parasitic,
                receiver_uA=rtc*1e6,powered_s=seconds+T0,off_s=t_off,charged_V=charged,
                earliest_valid_allocation_s=T0+pickup,minimum_enabled_s=minimum or "unreachable",
                pin_ohm=pin_r,pin_after_V=probe,reserve_mV=(probe-2.05)*1e3,additional_leak_uA=(available-total)*1e6,
                isolated_budget_ok=probe>=2.05)


def deck(samples):
    lines=["E918 C407 independent transmission test. 300/1800 s, plus negative controls.",
           "Vs in 0 3.42", "Ve en 0 PWL(0 0 1.999 0 2 1 300 1 300.001 0 2100 0)"]
    for i,(c,leak) in enumerate(samples):
        # Separate explicit cell, board and receiver drains. Sustained
        # current at very low voltage is a lower-envelope assumption.
        lines.extend([f"B{i} 0 n{i} I=v(en)*(v(in)-v(n{i}))/189",
                      f"R{i} n{i} core{i} .6",
                      f"C{i} core{i} 0 {c:.15g} IC=0",
                      f"Icap{i} core{i} 0 PWL(0 0 1.999 0 2 {leak}u)",
                      f"Ipcb{i} n{i} 0 PWL(0 0 1.999 0 2 10u)",
                      f"R412x{i} n{i} pin{i} {PIN_R}",
                      f"C406x{i} pin{i} 0 100n IC=0",
                      f"Irtc{i} pin{i} 0 PWL(0 0 1.999 0 2 45u)",
                      f".meas tran v{i} FIND v(pin{i}) AT=2100",
                      f".meas tran a{i} FIND v(core{i}) AT=300"])
    return "\n".join(lines+[".options method=gear reltol=1e-8 abstol=1e-12",
                             ".tran .2 2100 0 .2 uic",".end",""])


def backup(emit, spice, write):
    # Independent temperature/life envelope. Includes the cold, hot and
    # aged parameter extremes without pretending a temperature law exists.
    caps = (LOW,.423,.47,.611,HIGH)
    sweeps = [lower(*x,rtc=rtc) for x in product(
        (3.42,3.78),(171.,189.),caps,(0.,.30,.60,.80),(0.,13.,57.,123.,150.),(0.,10.))
        for rtc in (18e-6,45e-6)]
    require(len(sweeps)==1600 and all(d["isolated_budget_ok"] for d in sweeps),"GNSS sweep")
    reproduce = lower(3.42,189.,LOW,.60,150.,pin_r=103.3)
    require(abs(reproduce["reserve_mV"]-63.419)<.002 and 10<reproduce["additional_leak_uA"]<10.2,
            "E916 independent check")
    worst = min(sweeps,key=lambda r:r["reserve_mV"])
    minimum = max(sweeps,key=lambda r:r["minimum_enabled_s"])
    samples=[(LOW,150),(.47,150),(HIGH,150),(.25,150),(LOW,180)]
    data = [lower(3.42,189.,c,.60,i) for c,i in samples]
    require([r["isolated_budget_ok"] for r in data]==[True]*3+[False]*2,"backup dangers")
    data.extend([reproduce,worst,minimum,lower(3.42,189.,LOW,.8,150.,30.),lower(3.42,189.,HIGH,.8,150.,seconds=180),
                 lower(3.42,189.,LOW,.8,150.,rtc=75e-6),lower(3.42,189.,LOW,.8,150.,t_off=2400)])
    require(not any(r["isolated_budget_ok"] for r in data[-4:]),"GNSS adverse controls")
    require(52<worst["reserve_mV"]<53 and 8<worst["additional_leak_uA"]<8.5,"new R412")
    emit("backup", data)
    fault=[]
    for rpin,rf,vc,cap in product((96.7,319.11,340.89),(171.,189.),(3.78,3.83),(LOW,HIGH)):
        # The PA1616D VBACKUP pin is shorted with power either
        # interrupted or applied. Treat the higher stored voltage and
        # lower of the resistor bounds simultaneously. Derating and
        # PCB film temperature require supplier and bench confirmation.
        peak=vc**2/rpin
        steady=3.78/(rpin+rf)
        fall=cap*rpin*.5*log(peak/.100) if peak>.100 else 0.
        eq=steady*rpin
        dcfall=cap*rpin*rf/(rpin+rf)*log((vc-eq)/(sqrt(.100*rpin)-eq)) if peak>.1 else 0.
        fault.append(dict(R412_ohm=rpin,R413_ohm=rf,C407_V=vc,C_F=cap,
              stored_J=.5*cap*vc**2,start_mA=vc*1000/rpin,pin_peak_mW=peak*1000,
              off_above100_s=fall,on_above100_s=dcfall,powered_mA=steady*1e3,
              powered_R412_mW=steady**2*rpin*1e3,powered_R413_mW=steady**2*rf*1e3,
              C407_short_R413_mW=3.78**2*1000/rf,standard_at70=peak<=.10))
    require(all(r["standard_at70"]==(r["R412_ohm"]>100.) for r in fault),"backup short control")
    emit("fault",fault)
    # Repeated 300/10 and 300/1800 starts. Repeat the 2 s unpowered
    # allocation at every restart. Reject any rest without valid coverage.
    cycles=[]
    for c,leak,rest,r,voltage in product(caps,(13.,150.,180.),(10.,1800.),(171.,189.),(3.42,3.78)):
        drain=(leak+55.)*1e-6
        tau=c*(r+.8)
        a=exp(-298./tau)
        vc=0.
        results=[]
        for _ in range(100):
            before=max(vc-2*drain/c,0.)
            after=(voltage-(r+.8)*drain)*(1-a)+a*before
            vc=max(after-rest*drain/c,0.)
            results.append(vc-drain*.8-RTC*PIN_R)
        # Upper bound R413 power and RMS when Vin is restored every time
        # to a fully discharged cell. Relative to lower-bound accounting,
        # ignore ESR and include the full drain continuously.
        d0=voltage/r-drain
        t=r*c
        avg_i2=(298*drain**2+2*drain*d0*t*(1-exp(-298/t))
                +d0*d0*t*.5*(1-exp(-596/t)))/(300+rest)
        row=dict(C_F=c,rest_s=rest,leak_uA=leak,R413_ohm=r,U405_V=voltage,
                 initial_mA=1000*voltage/r,peak_mW=1000*voltage**2/r,
                 cycle_RMS_mA=1000*sqrt(avg_i2),mean_mW=1000*avg_i2*r,
                 first_V=results[0],last_V=results[-1],minimum_V=min(results),
                 lost=sum(p<2.05 for p in results))
        cycles.append(row)
    require(max(r["lost"] for r in cycles if r["leak_uA"]<=150)==0
            and max(r["lost"] for r in cycles)>0,"recurring backup")
    # Keep every capacitance endpoint at the weak source and the highest power row.
    emit("cycle",[r for r in cycles if r["U405_V"]==3.42 and r["R413_ohm"]==189]
         + [max(cycles,key=lambda r:r["mean_mW"])])
    i = 3.78/171
    require(3.78+.05<4.3 and 3.78*i<.25 and 839.142+i*1e3+.5<930,"DC/charge")
    cond = []
    for load,overlap,time_us in product((330.,839.142,930.),(False,True),(100.,500.,1500.)):
        # Model the C409 start slope separately from the continuous path.
        # 1.56 is the same high ceramic stress as local telemetry rails.
        edge = 4.7*1.56*3.78*1e3/time_us if overlap else 0.
        condition = dict(rest_of_board_incl_error_mA=load,C409_start=overlap,ramp_us=time_us,
                         C409_mA=edge,C407_mA=i*1000,U405_ground_mA=.5,
                         reserve_mA=930.-load-i*1e3-.5-edge)
        cond.append(condition)
    require(min(r["reserve_mA"] for r in cond)<0,"impossible overlap")
    emit("concurrent",cond)
    nums = integration("backup",deck(samples),[x+str(i) for x in "va" for i in range(5)],spice,write)
    if nums:
        errors = []
        for i,r in enumerate(data[:5]):
            # The internal cell leakage never crosses ESR during rest,
            # and the external drains bypass it during charge.
            delta_v = 55e-6*.6*(1-exp(-298/(r["C_F"]*189.6)))
            cell = nums["a"+str(i)]-r["charged_V"]
            pin = nums["v"+str(i)]-r["pin_after_V"]
            require(min(cell,pin)>0,"SPICE below sizing envelope")
            errors.extend([pin-delta_v-r["leak_uA"]*.6e-6,cell-delta_v])
            require((nums["v"+str(i)]>=2.05)==r["isolated_budget_ok"],"SPICE storage")
        require(max(map(abs,errors))<5e-6,"storage cross-check")
        print("NGspice storage signed deviation uV",min(errors)*1e6,max(errors)*1e6)
    print("Backup",len(sweeps),"corners, worst %.3f mV. Extra leakage %.3f uA. Need %.3f s enabled."
          % (worst["reserve_mV"],worst["additional_leak_uA"],minimum["minimum_enabled_s"]))
    print(len(cycles),"100-rest conditions incl misses. Max charge %.3f mA, resistor %.3f mW"
          % (max(r["initial_mA"] for r in cycles),max(r["peak_mW"] for r in cycles)))

def partial(emit):
    data=[]
    # Include receiver current sensitivity, output tolerance, leakage,
    # C409 bias and partially charged combinations. A low or negative
    # computed V means no admissible retention claim, not a forced bias.
    for t,c,v,extra in product((.1,5.,60.,140.,180.,218.,219.,298.),(LOW,HIGH),
                              (3.42,3.78),(0.,8.,9.,25.)):
        row=lower(v,189.,c,.8,150.,parasitic=10.+extra,seconds=t)
        data.append(dict(enabled_s=t,C_F=c,supply_V=v,extra_reverse_uA=extra,
            core_V=row["charged_V"],last_pin_V=row["pin_after_V"],spare_mV=row["reserve_mV"],
            high_pin_spare_mV=(4.25-v)*1000,initial_short_R413_mW=3.78**2/171.*1e3,
            high_EN_plus_delay_ms=2e3,valid=row["isolated_budget_ok"]))
    require(any(not r["valid"] for r in data if r["extra_reverse_uA"]==9 and r["enabled_s"]==298.)
            and all(r["valid"] for r in data if r["extra_reverse_uA"]<=8 and r["enabled_s"]==298.),
            "off leakage resolution")
    emit("partial",data)
    reverse=[]
    for cell,vin,q,r in product((0.,.30,1.,1.8,2.05,3.42,3.78),(0.,.3,1.8,3.5),(.01,.10,10.,20.),(171.,189.)):
        # No guaranteed low-V limiting. A failed or ineffective isolation
        # circuit is represented by a short to VIN through R413. C409 can
        # transfer its entire charge in addition before this slower path.
        short=max(0.,(cell-vin)/r)
        upper=q*.001 if cell>1.8 else short*1e3
        vfinal=(cell*7.332+vin*210.56)/(7.332+210.56)
        reverse.append(dict(store_V=cell,retained_VIN_V=vin,R413_ohm=r,reverse_uA=q,
               possible_mA=upper,failed_isolation_mA=short*1e3,
               C409_transfer_uC=max(0.,(cell-vin))*7.332,
               worst_C162_share_V=max(vin,vfinal),max_into_C162_4p2_V=4.2*upper/210.56,
               to1800s_loss_V=q*.0018/LOW,proven_reverse_limit=False))
    require(max(r["possible_mA"] for r in reverse if r["store_V"]<=1.8)>10.52,"low bias")
    emit("reverse",reverse)
    capacitance=[]
    for bias,age,temp,tol in product((.2,.40,.50,.65,.80,1.),(.7,.9,1.),(.85,1.15),(.9,1.10)):
        c=4.7*bias*age*temp*tol
        capacitance.append(dict(bias=bias,age=age,temp=temp,tolerance=tol,C409_uF=c,
                                low_uF=c-1.5,high_uF=47.-c,ESR_limit_ohm=.20))
    emit("ldo",capacitance)
    # Thirty additional short cranks following a full 300 s cold charge,
    # solved piecewise without restoring the initial charge at each attempt.
    cycling=[]
    for cap,ton,toff in product((LOW,.47,HIGH),(1.,5.,30.,300.),(1.,10.,60.,1800.)):
        c=0.
        leakage=205e-6
        samples=[]
        for n in range(31):
            charge=298. if n==0 else max(ton-2.,0.)
            if n:
                c=max(c-leakage*min(ton,2.)/cap,0.)
            goal=3.42-leakage*189.8
            c=goal+(c-goal)*exp(-charge/(cap*189.8))
            c=max(c-leakage*toff/cap,0.)
            samples.append(c-RTC*PIN_R-leakage*.8)
        cycling.append(dict(C_F=cap,next_powered_s=ton,off_s=toff,min_pin_V=min(samples),
                   initial_V=samples[0],last_V=samples[-1],lost=sum(v<2.05 for v in samples)))
    require(all(not r["lost"] for r in cycling if r["next_powered_s"]==300)
            and any(r["lost"] for r in cycling),"short recharge")
    emit("restart-backup",cycling)
