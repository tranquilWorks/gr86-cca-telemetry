"""Rigorous RC charge bound conditional on measured branch values and states.

Use microseconds, microfarads, volts, amperes, microcoulombs and ohms.
Represent the isolated Y node as a star with ESR in each capacitor leg.
Resolve the GPS input between R415 and C408's ESR. Do not credit C151.
"""
from itertools import product
from math import sqrt,exp,log
from report import require


def circuit(c,r,z):
    # v' = -diag(1/(Ri Ci)) (I-1 wT) v - a Ibus - b Igps
    # Y = wT v - Req (Ibus + z Igps), z = C408_ESR / Rbranch.
    # One mode is constant. Nonzero roots from trace and minors.
    den=sum(1./x for x in r)
    w=[1./(x*den) for x in r]
    rate=[1./(a*b) for a,b in zip(c,r,strict=True)]
    s=sum(a*(1.-x) for a,x in zip(rate,w,strict=True))
    p=sum(rate[i]*rate[j]*(1.-w[i]-w[j]) for i in range(len(c)) for j in range(i))
    high=.5*(s+sqrt(max(0.,s*s-4.*p)))
    low=p/high if len(c)==3 else 0.
    def reduce_vector(b):
        total=sum(a*x for a,x in zip(c,b,strict=True))/sum(c)
        zero=sum(a*x for a,x in zip(w,b,strict=True))
        deriv=sum(q*y*(zero-x) for x,q,y in zip(b,rate,w,strict=True))
        first=(deriv+high*(zero-total))/(high-low)
        second=zero-total-first
        require(abs(first*low+second*high+deriv)<1.e-10,"retained modes")
        if not low:
            require(abs(first)<1.e-10,"extra mode")
            first=0.
        return total,first,second
    def upper(start,stop,modes):
        dc,slow,fast=modes
        def y(t):
            return dc+slow*exp(-low*t)+fast*exp(-high*t)
        cap=max(y(start),y(stop))
        if low>0 and slow*fast<0:
            t=log(-high*fast/(low*slow))/(high-low)
            if start<t<stop:cap=max(cap,y(t))
        return cap
    a=[x/y for x,y in zip(w,c,strict=True)]
    b=[x*z for x in a]
    b[1]+=(1.-z)/c[1]
    u=reduce_vector(a)
    v=reduce_vector(b)
    require(abs(u[0]-1./sum(c))<1.e-12 and abs(u[0]-v[0])<1.e-12,"charge conservation")
    def excess(coefs):
        # I(t) is nonnegative. Its steady-mode contribution uses its
        # full charge allowance. Bound each positive exponential by
        # admitting the peak current at all earlier times.
        return (max(0.,coefs[1])/low if low else 0.)+max(0.,coefs[2])/high
    # The initial RCB surge can leave a residual after 80 us. At that
    # point its latest 17.273 us sample is at least 62.727 us old.
    late=(max(0.,u[1])/low*exp(-62.72*low) if low else 0.)+max(0.,u[2])/high*exp(-62.72*high)
    return (reduce_vector,upper,1./den+excess(u),z/den+excess(v),late)


def challenge(emit,samples,earlier):
    results=[]
    for cs,esr,lead,cg,e,c3,r3,entry in product((210.56,376.),(.08,.12),
                  (2.97,3.30,3.70),(7.70,8.5,11.20,12.,15.40,22.,34.32,49.92,68.64),(.0,.080,.12),
                  (0.,7.70,22.,34.32),(.03,.065,.15),("loaded","2.7","empty")):
        if not c3 and r3!=.03:continue
        if entry!="loaded" and (esr!=.12 or cs!=210.56 or lead!=3.70 or e!=.12):continue
        c=[cs,cg]+([c3] if c3 else [])
        r=[esr,lead+e]+([r3] if c3 else [])
        # Bound C408 at the instant of interruption. Give U405 a
        # sustained 24.106mA, plus 27.72uC at 0.5A at the end. For
        # every preceding interval t require Q <= min(.5t, .024106t+27.72).
        # RC memory is exponential and greatest for newest charge.
        # The uncharged startup and partial histories are controls.
        h=.024106
        deficit=lead*(h+(.5-h)*(1.-exp(-27.72/((.5-h)*(lead+e)*cg))))
        v2={"loaded":4.55-deficit-.000001,"2.7":2.7,"empty":0.}[entry]
        mode,free,za,zb,late=circuit(c,r,e/(lead+e))
        start=4.25-.125-.100
        structure=mode([.0,start-v2]+([0.] if c3 else []))
        for extra in (0.,.0015,.010):
            bottom=10.
            arm=10.
            clear=10.
            early=10.
            old=10.
            for q,baseline in zip(samples,earlier,strict=True):
                x,y=q["left_us"],q["right_us"]
                # A includes the full 930 mA budget PLUS another
                # 12 mA for retained direct loads. Treat independent
                # RCB current as ending by 17.273us in the charge
                # balance, but keep its ESR drop through 80us. The
                # transient kernel tail is charged below until 80us.
                amps=.930+.012+(.10 if x<80 else .0)
                floor=(start-free(x,y,structure)-(q["q_uC"]+extra*y)/sum(c)
                     -za*amps-zb*.502-(.1*late if x>=80. else .0))
                gap=floor-q["required_V"]
                old=min(old,(floor-baseline["required_V"])/(1.+4420.*1.0125*baseline["shunt_G_uS"]*1.e-6))
                bottom=min(bottom,floor)
                arm=min(arm,gap)
                clear=min(clear,gap/(1.+4420.*1.0125*q["shunt_G_uS"]*1.e-6))
                if x<150.:early=min(early,floor)
            results.append(dict(entry=entry,polymer_uF=cs,ESR_ohm=esr,
                R415_ohm=lead,C408_uF=cg,GPS_ESR_ohm=e,C175_uF=c3,C175_R_ohm=r3,
                V408_start_V=v2,added_mA=extra*1.e3,Y_penalty_ohm=za,
                GPS_penalty_ohm=zb,RCB_tail_ohm=late,early_low_V=early,min_Y_V=bottom,
                spare_2738_mV=1000*(bottom-2.738),gate_bias_spare_mV=1000.*arm,
                Q152_spare_mV=1000.*clear,Q152_prior238_mV=1000.*old))
    emit("R415-support",results)
    for third in (False,True):
        for extra in (0.,1.5,10.):
            p=[row for row in results if bool(row["C175_uF"])==third and
                row["entry"]=="loaded" and row["added_mA"]==extra]
            print("C175, extra mA",third,extra,len(p),min(row["early_low_V"] for row in p),
                 min(row["min_Y_V"] for row in p),min(row["Q152_spare_mV"] for row in p))

    base=[q for q in results if q["entry"]=="loaded"]
    select=[q for q in base if q["added_mA"]==0.]
    plus=[q for q in base if q["added_mA"]<=1.5 and q["C175_uF"]]
    require(min(r["early_low_V"] for r in select+plus)>3.3 and
           min(r["spare_2738_mV"] for r in select+plus)>0. and
           min(r["Q152_spare_mV"] for r in select+plus)>0. and
           min(r["Q152_prior238_mV"] for r in base if not r["C175_uF"] and r["added_mA"]==1.5)<0. and
           min(r["Q152_spare_mV"] for r in base if not r["C175_uF"] and r["added_mA"]==1.5)>0. and
           min(r["spare_2738_mV"] for r in base if not r["C175_uF"] and r["added_mA"]==1.5)<0. and
           min(r["Q152_spare_mV"] for r in base if r["C175_uF"] and r["added_mA"]==10.)<0. and
           min(r["Q152_spare_mV"] for r in results if r["entry"]=="empty" and not r["added_mA"])<0.,
           "C408/C175 support and prior adversarial envelopes")


def cross(emit,spice,write):
    """Independent KCL test of the three-reservoir model with finite edges."""
    from storage import integration
    from recovery import reserve
    from report import HERE
    from csv import DictReader
    cases=[r for r in DictReader((HERE/"R415-support-HOLD.csv").open())
        if r["entry"]=="loaded" and float(r["polymer_uF"])==210.56 and
           float(r["ESR_ohm"])==.12 and float(r["GPS_ESR_ohm"]) in (.08,.12) and
           float(r["R415_ohm"])==3.70 and float(r["C408_uF"]) in (7.7,11.20,15.40,34.32,49.92,68.64) and
           float(r["C175_uF"]) in (0.,7.7,34.32) and float(r["C175_R_ohm"]) in (.03,.15)
           and float(r["added_mA"]) in (0.,1.5)]
    require(len(cases)==120,"independent Y comparison")
    back=reserve()
    assign=(sum(back.values())-back["U405_max_mA"])*.001
    results=[]
    matrices=[]
    def exact(c,r,z,dis,amps,length):
        modal,e,za,zb,late=circuit(c,r,z)
        den=sum(1./x for x in r)
        w=[1./(x*den) for x in r]
        speed=[1./(q*g) for q,g in zip(c,r,strict=True)]
        s=sum(a*(1.-x) for a,x in zip(speed,w,strict=True))
        p=sum(speed[i]*speed[j]*(1.-w[i]-w[j]) for i in range(len(c)) for j in range(i))
        high=.5*(s+sqrt(max(0.,s*s-4.*p)))
        low=p/high if len(c)==3 else 0.
        first,second=amps
        net=(first+second*z)
        a=[x*net for x in w]
        a[1]+=(1.-z)*second
        k=modal([x/y for x,y in zip(a,c,strict=True)])
        return e(length,length,modal(dis))-net/den-k[0]*length-sum(
              u*(1.-exp(-f*length))/f for u,f in [(k[1],low),(k[2],high)] if f)
    for chunk in range(12):
        lines=["Y retention comparison "+str(chunk),".options method=gear reltol=1e-7 vntol=1e-9"]
        batch=[]
        for i,row in enumerate(cases[chunk*10:chunk*10+10]):
            fast,bulk,r,esr,rc,added,v2=[float(row[k]) for k in
                ("C408_uF","C175_uF","R415_ohm","GPS_ESR_ohm","C175_R_ohm","added_mA","V408_start_V")]
            c=[210.56,fast]+([bulk] if bulk else [])
            resist=[.12,r+esr]+([rc] if bulk else [])
            initial=[4.025,v2]+([4.025] if bulk else [])
            base=.022606+.001*added
            until=3.78*7.332/(.5-base)
            five=exact(c,resist,esr/(r+esr),initial,(1.03+assign,.50),5.)
            lines.extend([
               f"C162x{i} p{i} 0 210.56u IC=4.025",f"Rpoly{i} p{i} y{i} .12",
               f"R415x{i} y{i} g{i} {r}",f"Resr{i} g{i} c{i} {esr}",
               f"C408x{i} c{i} 0 {fast}u IC={v2}",f"Idc{i} y{i} 0 {assign}",
               f"I405x{i} g{i} 0 PWL(0 .5 {until-.001}u .5 {until}u {base})",
               f"Irev{i} y{i} 0 PWL(0 .10 17.270u .10 17.272u 0)",
               f"Ibus{i} y{i} 0 PWL(0 .93 79.999u .93 80u 0)",
               f".meas tran x{i} FIND v(y{i}) AT=5u",
               f".meas tran y{i} MIN v(y{i}) FROM=1n TO=4.2m",
               f".meas tran z{i} MIN v(y{i}) FROM=1n TO=150u"])
            if bulk:
                lines.extend([f"C175x{i} b{i} 0 {bulk}u IC=4.025",f"R176x{i} b{i} y{i} {rc}"])
            batch.append(dict(C408_uF=fast,C175_uF=bulk,series_ohm=r,C408_ESR_ohm=esr,
                  C175_R_ohm=rc,extra_mA=added,analytical_at_5us_V=five,
                  loaded_floor_V=float(row["min_Y_V"]),startup_floor_V=float(row["early_low_V"])))
        lines.extend([".tran .10u 4.2m 0 .10u uic",".end",""])
        values=integration("y-compare-"+str(chunk),"\n".join(lines),
                       [f"{key}{i}" for i in range(10) for key in ("x","y","z")],spice,write)
        if values:
            for i,d in enumerate(batch):
                v=values["x"+str(i)]
                results.append(dict(**d,ngspice_5us_V=v,ngspice_full_V=values["y"+str(i)],
                    ngspice_early_V=values["z"+str(i)],
                    error_uV=1.e6*(v-d["analytical_at_5us_V"]),
                    residual_mV=1.e3*(values["y"+str(i)]-d["loaded_floor_V"]),
                    early_mV=1.e3*(values["z"+str(i)]-d["startup_floor_V"])))
        matrices.extend(batch)
    if results:emit("Y-calibration",results)
    data=list(DictReader((HERE/"Y-calibration-HOLD.csv").open()))
    require(len(data)==len(matrices)==120 and
        all(abs(float(row[k])-met[k])<1.e-7 for row,met in zip(data,matrices,strict=True) for k in met)
        and max(abs(float(row["error_uV"])) for row in data)<100.
        and min(min(float(row[k]) for k in ("residual_mV","early_mV")) for row in data)>0.,
        "retention crossing and signed model error")
    print("KCL check, peak 5us error uV",max(abs(float(row["error_uV"])) for row in data))
