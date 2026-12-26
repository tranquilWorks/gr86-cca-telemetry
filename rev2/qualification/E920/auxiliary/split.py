"""Independent C408 and C411 impedance under arbitrary bounded charge histories."""
from itertools import product
from math import copysign,exp,hypot,sqrt
from report import require


def diagonal(m):
    # The matrix is symmetric after the C**.5 change of coordinates.
    # Maximum-pivot Jacobi is adequate here for three/four states. Check
    # each eigenpair directly, without inferring rank from a determinant.
    n=len(m)
    a=[row[:] for row in m]
    vec=[[float(i==j) for j in range(n)] for i in range(n)]
    pairs=list((i,j) for i in range(n) for j in range(i))
    for _ in range(160):
        i,j=max(pairs,key=lambda y:abs(a[y[0]][y[1]]))
        if abs(a[i][j])<2.e-14:break
        b=(a[j][j]-a[i][i])/(2.*a[i][j])
        t=copysign(1./(abs(b)+hypot(1.,b)),b)
        c=1./hypot(1.,t)
        s=t*c
        for v in (a,vec):
            for k in range(n):
                x,y=v[i][k],v[j][k]
                v[i][k]=c*x-s*y
                v[j][k]=s*x+c*y
        for k in range(n):
            x,y=a[k][i],a[k][j]
            a[k][i]=c*x-s*y
            a[k][j]=s*x+c*y
    points=sorted((a[i][i],vec[i]) for i in range(n))
    require(abs(points[0][0])<1.e-11 and points[1][0]>1.e-5 and
            max(abs(dot(row,u)-f*x) for f,u in points for row,x in zip(m,u,strict=True))<1.e-10,
            "independent RC matrix eigensystem")
    return points


def dot(a,b):
    return sum(x*y for x,y in zip(a,b,strict=True))


def network(cc,rr,lead):
    # States 0=C162, 1=C408, 2=C411, optional 3=C175.
    # Algebraic terminals are Y and GPS_VIN. First invert the
    # two by two conductor matrix containing branch conductances
    # and R415. Signed capacitor currents sum to both sinks.
    g=[1./r for r in rr]
    j=1./lead
    h=sum(g[1:3])+j
    k=(g[0]+sum(g[3:]))+j
    det=k*h-j*j
    z=((h/det,j/det),(j/det,k/det))
    ix=[0,1,1,0][:len(cc)]
    inv=[1./sqrt(c) for c in cc]
    w=[[z[u][i]*p*q for i,p,q in zip(ix,g,inv,strict=True)] for u in (0,1)]
    matrix=[[a*b*((p if i==k else 0.)-p*q*z[u][v])
        for k,(b,q,v) in enumerate(zip(inv,g,ix,strict=True))]
        for i,(a,p,u) in enumerate(zip(inv,g,ix,strict=True))]
    return diagonal(matrix),w,z


def start(a,b,x,y,r,source=4.55,background=.024106,limit=.525,charge=27.72):
    # Begin with an energized Y. Compare upward losses at each capacitor
    # relative to a constant lower terminal voltage source. Total deflection
    # remains between zero and limit*r. For d=va-vb,
    #   d' + d/tau = (y*b-x*a) I_caps / ((a+b)*tau)
    # and |I_caps| <= limit. This bounds the weighted-mean error caused
    # by different ESR time constants, including during recharge.
    total=a+b
    delta=limit*abs(y*b-x*a)/total
    rb=r+x*y/(x+y)
    mismatch=delta*abs(y*b-x*a)/(total*(x+y))
    # If Q(t) <= min(limit*t, background*t+charge) for every preceding
    # interval, the heaviest exponential kernel puts that extra charge
    # at the very end. One microvolt covers the initial tail after 140 ms.
    e=limit-background
    peak=rb*(background+e*(1.-exp(-charge/(e*total*rb))))
    deflect=min(limit*r,peak+mismatch+max(a,b)*delta/total+.000001)
    return source-deflect,delta,mismatch


def envelope(cc,rr,lead,state,samples):
    roots,w,z=network(cc,rr,lead)
    total=sum(cc)
    initial=[sqrt(c)*d for c,d in zip(cc,state,strict=True)]
    require(abs(dot(w[0],roots[0][1])**2-1./total)<1.e-10,"steady component")
    modes=[]
    for decay,v in roots[1:]:
        a,b=(dot(u,v) for u in w)
        modes.append((decay,a*dot(initial,v),a*a/decay,max(0.,a*b)/decay))
    cost_y=z[0][0]+sum(q[2] for q in modes)
    cost_gps=z[0][1]+sum(q[3] for q in modes)
    tail=sum(q[2]*exp(-62.72*q[0]) for q in modes)
    # Free response lower envelope on the whole interval. Positive
    # transients decay downward. Negative terms are worst at entry.
    initial_mean=dot(cc,state)/total
    points=[]
    for q in samples:
        a,b=q["left_us"],q["right_us"]
        y=initial_mean+sum(k*exp(-d*(b if k>0. else a)) for d,k,_,_ in modes)
        loss=cost_y*(.942+(.1 if a<80. else .0))+cost_gps*.525+(.1*tail if a>=80. else .0)
        lower=y-loss-q["q_uC"]/total
        gate_gain=1./(1.+4420.*1.0125*q["shunt_G_uS"]*1.e-6)
        points.append((a,b,lower,q["required_V"],gate_gain))
    return points,cost_y,cost_gps


def test(emit,samples):
    data=[]
    for ca,cb,ra,rb,r,carbon,control in product((7.7,22.,34.32),(7.7,22.,34.32),
            (.002,.06,.12),(.002,.06,.18),(2.9,2.97,3.30,3.70,3.90),
            ((0.,0.),(7.70,.03),(7.70,.065),(7.70,.15),(34.32,.065),(34.32,.15)),
            (False,True)):
        if control and (ca!=cb or r!=3.7 or ra!=.12 or rb!=.18):continue
        cc=[210.56,ca,cb]
        rr=[.12,ra,rb]
        loaded,skew,offset=start(ca,cb,ra,rb,r)
        c3,r3=carbon
        start_v=.0 if control else loaded
        state=[4.025,start_v,start_v]
        if c3:
            cc.append(c3)
            rr.append(r3)
            state.append(4.025)
        points,cost_y,cost_gps=envelope(cc,rr,r,state,samples)
        for ext in (0.,.0015):
            y0=min(y-b*ext/sum(cc) for a,b,y,q,k in points if a<150.)
            whole=min(y-b*ext/sum(cc) for a,b,y,q,k in points)
            spare=min((y-b*ext/sum(cc)-q)*k for a,b,y,q,k in points)
            data.append(dict(empty_control=control,R415_ohm=r,C408_uF=ca,C411_uF=cb,
                  C408_ohm=ra,C411_ohm=rb,C175_uF=c3,C175_ohm=r3,V408_start=start_v,
                  separation_mV=skew*1000,mean_error_mV=offset*1000,
                  effective_Y_mOhm=1000*cost_y,effective_GPS_mOhm=1000*cost_gps,
                  extra_mA=ext*1.e3,Y150_V=y0,Y4200_V=whole,Q152_guard_mV=spare*1000))
    emit("R415-split",data)
    stressed=[item for item in data if item["R415_ohm"] in (2.9,3.90) and
               not item["empty_control"] and item["C175_uF"]>0.]
    require(len(stressed)==1620 and min(item["Y150_V"] for item in stressed)>3.3 and
           min(item["Y4200_V"] for item in stressed)>2.738 and
           min(item["Q152_guard_mV"] for item in stressed)>0.,"R415 endurance extension")
    data=[d for d in data if 2.97<=d["R415_ohm"]<=3.70]
    for cap,extra in product((False,True),(0.,1.5)):
        rows=[d for d in data if not d["empty_control"] and bool(d["C175_uF"])==cap and d["extra_mA"]==extra]
        if cap:
            require(len(rows)==1215 and min(d["Y150_V"] for d in rows)>3.30 and
                min(d["Y4200_V"] for d in rows)>2.738 and min(d["Q152_guard_mV"] for d in rows)>0.,
                "split retention")
        if not cap and extra>0.:
            require(min(d["Y4200_V"] for d in rows)<2.738,"zero C175 control")
        print("Split C175, extra mA",cap,extra,len(rows),
               *(min(d[k] for d in rows) for k in ("Y150_V","Y4200_V","Q152_guard_mV")))


def feed(ca,cb,ra,rb,r,ceiling=.525,detail=False):
    # Both ceramic reservoirs carry separate ESR. With Y clamped, the
    # 2x2 symmetric system has strictly positive eigenvalues. The impedance
    # residues at the driving port are the squares of projected gains.
    g,h=1./ra,1./rb
    z=1./(1./r+g+h)
    a,b=g*(1.-g*z)/ca,h*(1.-h*z)/cb
    m=-g*h*z/sqrt(ca*cb)
    f=.5*(a+b+hypot(a-b,2.*m))
    l=(a*b-m*m)/f
    def residue(k):
        v=(k-b,m)
        return (z*dot(v,(g/sqrt(ca),h/sqrt(cb))))**2/dot(v,v)/k
    eps=1.e-8
    u,v=residue(l),residue(f)
    require(l>0. and abs(z+u+v-r)<eps,"split ESR DC response")
    high=.024106
    step=ceiling-high
    length=27.72/step
    x=u*(1.-exp(-l*length))
    y=v*(1.-exp(-f*length))
    loaded=4.70-r*high
    floor=loaded-step*(z+x+y)
    # The recovery time follows the sum of decaying terminal modes.
    lo,hi=.0,5000.
    for _ in range(60):
        t=.5*(lo+hi)
        if loaded-step*(x*exp(-l*t)+y*exp(-f*t))<4.60:
            lo=t
        else:
            hi=t
    if detail:
        def voltage(t):
            if t<0.:return loaded
            if t<=length:
                return loaded-step*(z+u*(1.-exp(-l*t))+v*(1.-exp(-f*t)))
            return loaded-step*(x*exp(-l*(t-length))+y*exp(-f*(t-length)))
        require(abs(voltage(length)-floor)<1.e-11 and
                abs(voltage(length+hi)-4.60)<1.e-10,"delayed GPS pulse interpolation")
        return length,hi,voltage
    return floor,(4.70-floor)/r,length,hi


def late(emit):
    # Time the first conversion from the EN edge, including a delayed
    # pulse. A high reading immediately *before* a late pulse cannot be
    # used to certify completion. For arbitrary pulse shapes also apply
    # the independent total-charge and end-time tests in buck.
    rows=[]
    for a,b,ra,rb,r,ceiling in product((7.70,34.32),(7.70,34.32),(.002,.12),(.002,.18),
                             (2.97,3.70,3.90),(.500,.525)):
        length,interval,v=feed(a,b,ra,rb,r,ceiling,True)
        for start in (0.,250.,500.-length,500.,540.,550.,650.,1000.,1300.,1500.):
            after=start+length+interval
            rows.append(dict(C408_uF=a,C411_uF=b,C408_ohm=ra,C411_ohm=rb,
                R415_ohm=r,ceiling_mA=1000.*ceiling,EN_to_start_us=start,
                EN_to_end_us=start+length,EN_to_4600_us=after,
                latest_start_for_1500_us=1500.-length-interval,
                latest_end_for_1500_us=1500.-interval,input_low_V=v(length),
                V_1500=v(1500.-start),V_2000=v(2000.-start),
                target_us=1500.-after,limit_us=2000.-after))
    emit('R415-timing',rows)
    near=[r for r in rows if r["R415_ohm"]<=3.7]
    accepted=[q for q in near if q["EN_to_end_us"]<=500.000001]
    require(len(rows)==960 and min(q["target_us"] for q in accepted)>0. and
            min(q["V_1500"] for q in accepted)>4.60 and
            min(q["target_us"] for q in near)<0. and min(q["limit_us"] for q in near)<0. and
            min(q["target_us"] for q in rows if q["EN_to_end_us"]<=500.000001)<0.,
            "charger timing from actual EN")
    print("500 and 525 mA split GPS delay and pulse-end allowances us",
        min(q["latest_start_for_1500_us"] for q in near),min(q["latest_end_for_1500_us"] for q in near),
        "minimum EN+1500 V for pulse ending within 500 us",min(q["V_1500"] for q in accepted))


def transient(cc,rr,r,state,amps,t):
    modes,gains,Z=network(cc,rr,r)
    x=[sqrt(c)*v for c,v in zip(cc,state,strict=True)]
    result=-dot(Z[0],amps)
    for k,u in modes:
        a,b=(dot(w,u) for w in gains)
        impulse=dot((a,b),amps)
        integral=(1.-exp(-k*t))/k if k>1.e-10 else t
        result+=a*(exp(-k*t)*dot(x,u)-impulse*integral)
    return result


def cross(emit,spice,write):
    late(emit)
    from csv import DictReader
    from report import HERE
    from storage import integration
    from recovery import reserve
    data=list(DictReader((HERE/"R415-split-HOLD.csv").open()))
    fit=[q for q in data if q["empty_control"]=="False" and float(q["extra_mA"])==1.5
           and float(q["C175_uF"])==7.70 and float(q["C175_ohm"]) in (.03,.15)
           and float(q["C408_uF"]) in (7.70,34.32) and float(q["C411_uF"]) in (7.70,34.32)
           and float(q["C408_ohm"]) in (.002,.12) and float(q["C411_ohm"]) in (.002,.18)
           and float(q["R415_ohm"]) in (2.97,3.70)]
    require(len(fit)==64,"independent split cases")
    supply=[]
    for ca,cb,ra,rb,r in product((7.70,22.,34.32),(7.70,22.,34.32),
                     (.002,.060,.12),(.002,.060,.18),(2.97,3.30,3.70)):
        floor,amps,span,clear=feed(ca,cb,ra,rb,r)
        supply.append(dict(C408_uF=ca,C411_uF=cb,C408_ohm=ra,C411_ohm=rb,R415_ohm=r,
                   local_floor_V=floor,supply_max_mA=1000.*amps,duration_us=span,
                   target_4V60_after_us=clear,restore_us=span+clear,
                   peak_W=r*amps**2,terminal_spare_W=1.5-r*amps**2))
    emit("R415-impedance",supply)
    require(min(q["local_floor_V"] for q in supply)>2.70 and
            max(q["restore_us"] for q in supply)<1500. and
            min(q["terminal_spare_W"] for q in supply)>0.,"GPS_VIN split input response")
    back=reserve()
    dc=(sum(back.values())-back["U405_max_mA"])*.001
    results=[]
    cases=[]
    for group in range(8):
        lines=[f"Y and GPS_VIN separate energy reservoirs {group}",
               ".options method=gear reltol=1e-7 vntol=1e-9"]
        rows=[]
        for i,row in enumerate(fit[group*8:group*8+8]):
            ca,cb,ra,rb,rs,rc,v=[float(row[k]) for k in (
                  "C408_uF","C411_uF","C408_ohm","C411_ohm","R415_ohm","C175_ohm","V408_start")]
            initial=[4.025,v,v,4.025]
            f=transient([210.56,ca,cb,7.70],[.12,ra,rb,rc],rs,initial,(1.03+dc,.525),5.)
            low,_,t,_=feed(ca,cb,ra,rb,rs)
            lines+=[
               f"C162x{i} p{i} 0 210.56u IC=4.025",f"Rpoly{i} p{i} y{i} .12",
               f"C175x{i} b{i} 0 7.7u IC=4.025",f"R176x{i} b{i} y{i} {rc}",
               f"R415x{i} y{i} g{i} {rs}",f"Idc{i} y{i} 0 {dc}",
               f"I405x{i} g{i} 0 PWL(0 .525 {t-.001}u .525 {t}u .024106)",
               f"Irev{i} y{i} 0 PWL(0 .10 17.270u .10 17.272u 0)",
               f"Ibus{i} y{i} 0 PWL(0 .93 79.999u .93 80u 0)",
               f"Vactive{i} x{i} 0 4.70", f"Ractive{i} x{i} a{i} {rs}",
               f"Iactive{i} a{i} 0 PWL(0 .525 {t-.001}u .525 {t}u .024106)",
               f".meas tran x{i} FIND v(y{i}) AT=5u",
               f".meas tran y{i} MIN v(y{i}) FROM=1n TO=4.2m",
               f".meas tran z{i} MIN v(y{i}) FROM=1n TO=150u",
               f".meas tran a{i} MIN v(a{i}) FROM=1n TO=150u"]
            for sink,ic in (("g",v),("a",4.7-rs*.024106)):
                for key,cap,res in (("408",ca,ra),("411",cb,rb)):
                    wire=f"t{key}{sink}{i}"
                    lines.extend([f"R{wire} {sink}{i} {wire} {res}",
                                  f"C{wire} {wire} 0 {cap}u IC={ic}"])
            rows.append(dict(C408_uF=ca,C411_uF=cb,R408=ra,R411=rb,R415=rs,C175_path=rc,
                     analytical_5us_V=f,analytical_low_V=low,Y_floor_V=float(row["Y4200_V"]),
                     early_floor_V=float(row["Y150_V"])))
        lines.extend([".tran .1u 4.2m 0 .1u uic",".end",""])
        values=integration("split-compare-"+str(group),"\n".join(lines),
                      [f"{key}{i}" for i in range(8) for key in ("x","y","z","a")],spice,write)
        if values:
            for i,q in enumerate(rows):
                v,g=values["x"+str(i)],values["a"+str(i)]
                results.append(dict(**q,spice_5us_V=v,spice_active_V=g,
                    error_uV=1.e6*(v-q["analytical_5us_V"]),
                    active_error_uV=1.e6*(g-q["analytical_low_V"]),
                    residual_mV=1.e3*(values["y"+str(i)]-q["Y_floor_V"]),
                    early_mV=1.e3*(values["z"+str(i)]-q["early_floor_V"])))
        cases.extend(rows)
    if results:emit("R415-KCL",results)
    data=list(DictReader((HERE/"R415-KCL-HOLD.csv").open()))
    require(len(data)==len(cases)==64 and
            all(abs(float(row[k])-met[k])<1.e-7 for row,met in zip(data,cases,strict=True) for k in met)
            and max(abs(float(row["error_uV"])) for row in data)<100.
            and max(abs(float(row["active_error_uV"])) for row in data)<100.
            and min(min(float(row[k]) for k in ("residual_mV","early_mV")) for row in data)>0.,
            "separate-capacitor KCL bound")
    print("R415 split, lowest V, max restore us, peak 5us error uV, pulse error uV",
           min(q["local_floor_V"] for q in supply),max(q["restore_us"] for q in supply),
           max(abs(float(q["error_uV"])) for q in data),max(abs(float(q["active_error_uV"])) for q in data))
