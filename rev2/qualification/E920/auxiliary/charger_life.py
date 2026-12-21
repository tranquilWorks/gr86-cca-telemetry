"""Independent three-capacitor interval test including C406 current.

Currents are microamperes. J and Q compare *internal* capacitor voltages.
No sign credit is taken from an unspecified receiver charging the pack.
"""
from argparse import ArgumentParser
from itertools import product
from math import exp
from pathlib import Path
from xml.etree.ElementTree import parse
from report import HERE,table,require
from storage import LOW,HIGH,lower
from turnoff import bound,CHARGE,HOLD

def enclose(delay=.010,radius=9.,c9=7.332,c6=.156,off=4.,floor=2.05,
            residual=.25,receiver=45.,external=0.,e6=.25,bleed=.967):
    # Define U,W,Z at C409/C407/C406, a and b through R413 and R412.
    # j=(U-W)/(R413+e9+e7), q=(W-Z)/(R412+e7+e6). With D through
    # the disabled LDO and bleed, P outside the cell and I at VBACKUP:
    # a-j = (e7*(b+P)-e9*D)/(R413+e9+e7)
    # b-q = (e7*(a-P)+e6*I)/(R412+e7+e6).
    # Their derivatives relax toward Jeq and Qeq below. Each interval
    # encloses the whole step, including arbitrary bounded changes to I,D,P.
    # Iterate down from a large invariant enclosure, then advance to the
    # endpoint using the longest time constant and the equilibrium itself.
    e7,e9=.8,.2
    ra,rb=180.-radius,180.+radius
    sa,sb=300.,360.
    tmax=(rb+e7+e9)*c9*1.e-6
    qmax=(sb+e7+e6)*c6*1.e-6
    f9=c9*1.e-6/LOW
    f6=c6*1.e-6/LOW
    dhi=3.831/bleed+off
    pmax=off+external
    j0,j1=-3.83e6/ra,(3.83-floor)*1.e6/ra
    q0,q1=-3.83e6/sa,3.83e6/sa
    # Oppose both allocations for the proof. Retention charges the four
    # microamperes of external leakage only once within the 10 uA total.
    duration=.025-delay
    require(0.<duration<.026 and f6<1.e-5 and f9<.001,"comparison range")
    rows=[]
    eps=1.e-8
    for step in range(31):
        a0,a1,b0,b1=-50000.,50000.,-30000.,30000.
        for loop in range(14):
            dlo=max(0.,floor+(e7*min(0.,a0-b1-pmax)+rb*min(0.,a0))*1e-6)/1.033-residual
            da0=(e7*min(0.,b0)-e9*dhi)/ra-eps
            da1=(e7*max(0.,b1+pmax)-e9*min(0.,dlo))/ra+eps
            db0=e7*min(0.,a0-pmax)/sa-eps
            db1=(e7*max(0.,a1)+e6*receiver)/sa+eps
            # J'= -(1/C9+1/C7)/(R413+e7+e9)*(J-Jeq)
            # Jeq = -D + C9/(C7+C9)*(b+P+L+D) - (a-J).
            # Qeq = I + C6/(C7+C6)*(a-P-L-I) - (b-Q).
            jlo=-dhi+f9*min(0.,b0+dlo)-da1-eps
            jhi=-dlo+f9*max(0.,b1+pmax+150.+dhi)-da0+eps
            qlo=f6*min(0.,a0-pmax-150.-receiver)-db1-eps
            qhi=receiver+f6*max(0.,a1)-db0+eps
            upp=(min(j0,jlo)+da0-eps,max(j1,jhi)+da1+eps,
                 min(q0,qlo)+db0-eps,max(q1,qhi)+db1+eps)
            require(upp[0]>=a0-1e-7 and upp[1]<=a1+1e-7 and
                    upp[2]>=b0-1e-7 and upp[3]<=b1+1e-7,"invariant current box")
            a0,a1,b0,b1=upp
        rows.append(dict(start_ms=1e3*(delay+step*duration/30),lower_a_uA=a0,upper_a_uA=a1,
              lower_b_uA=b0,upper_b_uA=b1,lower_j_uA=j0,upper_j_uA=j1,
              lower_q_uA=q0,upper_q_uA=q1,D_min_uA=dlo,D_max_uA=dhi,
              tau_a_max_ms=1e3*tmax,tau_b_max_ms=1e3*qmax,
              signed_spare_uA=-a1-1.,reverse_spare_uA=9.+a0))
        if step==30:
            # The same comparison applies indefinitely while W >= floor.
            return rows
        def evolve(lo,hi,vmin,vmax,tau):
            x=exp(-duration/30/tau)
            return vmin+min(0.,lo-vmin)*x-eps,vmax+max(0.,hi-vmax)*x+eps
        j0,j1=evolve(j0,j1,jlo,jhi,tmax)
        q0,q1=evolve(q0,q1,qlo,qhi,qmax)


def charger_headroom(write):
    """TPS70936 output budget and what the isolated C407 adds to C409."""
    from math import atan,degrees,pi,sqrt
    rows=[]
    for vin,r,extra,drop in product((4.55,4.60,4.70,5.10),(163.8,167.,171.),
                                (0.,.08,.084,.10),(.50,.65,.95,1.4)):
        # At 3.6 V nominal the 1 mA accuracy term is 36 mV. Add 10 mV
        # line plus the entire 50 mV load term, even though the latter
        # has a 5.1 V test condition. The lower-line values are hypotheses.
        low=min(vin-drop,3.60-.036-.010-.050-extra)
        high=3.60+.036+.010+.050+extra
        # Oppose max charging current and max regulator headroom at
        # 5.10 V input. Steady-state resistance, no startup pulse credit.
        peak=3.83/r+4.e-6
        loss=(5.10-3.42)*peak+5.10*.0005
        rows.append(dict(vin_V=vin,R413_min=r,extension_mV=1000.*extra,drop_V=drop,
            lower_V=low,upper_V=high,spare_low_mV=1.e3*(low-3.42),spare_high_mV=1.e3*(3.78-high),
            accuracy_test_spare_mV=1000.*(vin-4.60),load_test_spare_mV=1000.*(vin-5.10),
            current_mA=1.e3*peak,adverse_loss_mW=loss*1.e3,thermal_85C_spare_C=125.-85.-212.1*loss))
    table("U405-line",rows,write)
    trial=[x for x in rows if x["vin_V"]>=4.6 and x["extension_mV"]<=80. and x["drop_V"]<=.65]
    require(min(min(x["spare_low_mV"],x["spare_high_mV"]) for x in trial)>3.99 and
         min(x["thermal_85C_spare_C"] for x in rows)>0 and
         min(x["spare_low_mV"] for x in rows)<0 and
         min(x["spare_high_mV"] for x in rows)<0,"charger headroom sensitivities")
    cases=[]
    # R413 permanently isolates the pack. Its small-signal incremental
    # conductance is nonnegative. A fraction of its susceptance remains
    # at the output. This is a network calculation, not a regulator model.
    for c,r,esr,ceramic,f in product((LOW,HIGH),(163.8,171.,189.,196.7),
                        (0.,.80),(1.5,7.332),(.001,.01,.1,.3,1.,10.,1.e3,1.e5,1.e6)):
        link=r+esr
        delta=(47.-ceramic)*1.e-6
        limit=sqrt(c/delta-1.)/(2.*pi*link*c)
        w=2.*pi*f
        z=1j*w*c/(1.+1j*w*link*c)
        cases.append(dict(C407_F=c,C409_uF=ceramic,R413_ohm=r,pack_ESR_ohm=esr,
            frequency_Hz=f,parallel_mS=z.real*1.e3,equivalent_extra_uF=z.imag/w*1.e6,
            phase_deg=degrees(atan(1./(w*link*c))),combined_uF=ceramic+z.imag/w*1.e6,
            below47_above_Hz=limit))
    table("U405-shunt",cases,write)
    require(all(x["parallel_mS"]>=0. and x["below47_above_Hz"]<.3 for x in cases) and
            all(x["combined_uF"]<47. for x in cases if x["frequency_Hz"]>=.3)
            and any(x["combined_uF"]>47. for x in cases),"isolated charger bank")


def challenge(write):
    charger_headroom(write)
    tree=parse(HERE.parent/"checks/native.xml")
    expected={"C406":"GCM188R71H104KA57D","C407":"PHV-5R4V474-R",
              "C409":"CS2012X7R475K250NRE","R413":"RC1206FR-07180RL",
              "R412":"CRCW0603330RFKEA","R414":"TNPW08051M00BEEA"}
    fitted={c.get("ref"):c.findtext("./fields/field[@name='MPN']")
            for c in tree.iter('comp') if c.get('ref') in expected}
    require(fitted==expected,"charger stack")
    cases=[]
    # Initial 1%, temp 100 ppm/K times 125 K. Six individual stresses,
    # then a total 50 mOhm contact and up to another .5 ohm connection.
    trials=(.01,.01,.005,.01,.005,.005)
    life=180*(.01+125.e-4+sum(trials))+.05*(1+len(trials))
    require(abs(life-12.5)<1.e-9,"R413 life")
    for name,rad in (("installed",9.),("six-tests",life),("route",life+.5),
                ("additional",16.2),("excess",18.)):
        for c6,c9,pin,delay,off,residual in product((.156,.25),(7.332,),
                          (340.89,360.),(.010,.011,.012),(4.,5.),(.25,)):
            inside=rad<=life+.5 and delay<=.010 and off<=4.
            rows=enclose(radius=rad,c6=c6,c9=c9,delay=delay,off=off,residual=residual)
            z=rows[-1]
            # At fixed current the retention voltage is concave in 1/C.
            # Minimum across the capacitance interval is at one endpoint.
            worst=min((lower(3.42,180.+rad,cap,.80,150.,10.,CHARGE,HOLD,45e-6,pin)
                        for cap in (LOW,HIGH)),key=lambda r:r["reserve_mV"])
            # A separate worst possible one-time full charge of C406.
            extra_mV=3.83*c6*1.e-3/LOW
            p125=.25*(155-125)/(155-70)
            p0=3.83**2/(180.-rad)
            cases.append(dict(test=name,selected=inside,R413_min=180.-rad,R413_max=180.+rad,
                    R412_max=pin,C406_uF=c6,C409_uF=c9,delay_ms=delay*1e3,off_uA=off,
                    forward_uA=residual,extra_start_mA=3830/(180-rad)-3830/171,
                    max_short_mW=p0*1000,derated125_margin_mW=1000*(p125-p0),
                    hold_spare_mV=worst["reserve_mV"]-extra_mV,extra_C406_mV=extra_mV,**z))
    table("charger-life",cases,write)
    trace=enclose(radius=life+.5,c6=.25)
    table("charger-envelope",trace,write)
    controls=[]
    for label,opt in (("base",{}),("large_ESR",dict(e6=1.)),
                ("drained",dict(floor=.50)),("leak-terminal",dict(external=150.)),
                ("excess-RTC",dict(receiver=150.)),("source",dict(residual=1.))):
        controls.append(dict(test=label,**enclose(radius=life+.5,c6=.25,**opt)[-1]))
    table("charger-controls",controls,write)
    # Yageo RC_L 1206 F tolerance. All eight arithmetic exposures
    # stack the two abnormal tests (overload, bend) on the six already
    # retained. Positive route resistance only increases the series path.
    # Use a symmetric larger radius only for the interval proof.
    all_eight=life+2*(180.*.01+.05)
    require(abs(all_eight-16.2)<1e-9,"overload and bending")
    extended=[]
    for series,charged,rating in product((0.,.5,1.,1.5),(3.78,3.83),(85.,105.,120.,125.)):
        radius=all_eight+series
        ra,rb=180.-all_eight,180.+radius
        case=enclose(radius=radius,c6=.25)[-1]
        worst=min(lower(3.42,rb,cap,.80,150.,10.,CHARGE,HOLD,45e-6,360.)["reserve_mV"]
                   for cap in (LOW,HIGH))-3.83*.25e-3/LOW
        dissipation=charged**2/ra
        rating_W=.25*(155.-rating)/85.
        extended.append(dict(extra_series_ohm=series,R413_min=ra,path_max_ohm=rb,
          max_feed_V=charged,temperature_C=rating,R413_limit_mW=rating_W*1000,
          empty_peak_mW=dissipation*1000,continuous_spare_mW=(rating_W-dissipation)*1000,
          crossover_C=155.-85.*dissipation/.25,additional_mA=1e3*charged*(1./ra-1./171.),
          retention_mV=worst,signed_spare_uA=case["signed_spare_uA"],
          reverse_spare_uA=case["reverse_spare_uA"]))
    table("charger-damage",extended,write)
    eight=[r for r in extended if r["extra_series_ohm"]<=.5]
    require(all(min(r[k] for r in eight)>0 for k in
            ("retention_mV","signed_spare_uA","reverse_spare_uA")) and
            max(r["additional_mA"] for r in eight)<1. and
            min(r["continuous_spare_mW"] for r in eight if r["max_feed_V"]<=3.78)>0 and
            min(r["continuous_spare_mW"] for r in extended)<0 and
            min(r["reverse_spare_uA"] for r in extended)<0,"abnormal exposure controls")
    chosen=[r for r in cases if r["selected"]]
    cols=("signed_spare_uA","reverse_spare_uA","hold_spare_mV","derated125_margin_mW")
    print("Charger expanded",len(chosen),[(k,min(r[k] for r in chosen)) for k in cols])
    require(all(min(r[k] for k in cols)>0 for r in chosen),"R413 or C406 adverse")
    require(any(r["signed_spare_uA"]<0 for r in controls) and
           any(r["reverse_spare_uA"]<0 for r in cases),"charger controls")
    require(min(r["signed_spare_uA"] for r in chosen if r["test"]=="installed")>0 and
           bound()["pass_envelope"],"earlier two-state proof")


if __name__=="__main__":
    p=ArgumentParser(description=__doc__)
    p.add_argument("--write",action="store_true")
    challenge(p.parse_args().write)
