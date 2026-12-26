"""Four-site U502 terminal envelopes with independent local returns.

Absolute voltage and current are separate gates. Positive current can
come from either the charged filter or an external sensor. No clamp
knee, impedance or unpowered source/sink ability is guaranteed.
"""
from itertools import product
from math import expm1
from oil_ratio import ACTIVE
from report import require


def verify(emit):
    # For C511 or C521 let z=v_pin−gcap. With no clamp,
    # tau*z' + z = Veq−gcap. Every response starting in the closed
    # input interval stays there even for changing positive tau.
    # Both equilibrium V and gcap are bounded independently. A reversal
    # of gcap can therefore add its entire 100 mV range to the pin.
    # No capacitance credit applies to an unbounded initial z.
    rows=[]
    for side,(top,low) in zip(("input","feedback"),(ACTIVE[:2],ACTIVE[2:])):
        for T,drift,u,g,ip in product((0.,.05,.10,.20),(.002,.01),
                     (-.050,0.,4.75,5.10,5.30,5.55,9.,12.,16.),(-.05,.05),(-1.,1.)):
            corners=[]
            for x,y in product((-1.,1.),repeat=2):
                A=top*(1.+drift*x)
                B=low*(1.+drift*y)
                value=(u*B+g*A+ip*1.e-6*A*B)/(A+B)
                corners.append(value)
            lo=min(corners)-T
            hi=max(corners)+T
            duty=(u<=(5.30 if side=="input" else 5.55)
                  and T<=(.10 if side=="input" else 0.))
            rows.append(dict(node=side,total_jump_mV=T*1000.,opposition=drift,
                         driver_V=u,return_V=g,injection_uA=ip,pin_low_V=lo,pin_high_V=hi,
                         lower_spare_mV=(lo+.30)*1000.,upper_spare_mV=(.30-hi)*1000.,
                         spare_mV=min(lo+.30,.30-hi)*1000.,plate=duty))
    emit('oil-256-terminal-V',rows)
    bounds={k:min(r['spare_mV'] for r in rows if r['plate'] and r['node']==k)
            for k in ('input','feedback')}
    require(len(rows)==576 and 19.<bounds['input']<20. and
          79.<bounds['feedback']<80. and
          min(r["spare_mV"] for r in rows if r["node"]=="feedback"
              and r["total_jump_mV"]==100 and r["driver_V"]==5.55)<0.,
            ("terminal range and pressure",bounds))
    # A sensor output reversal or local return can force extra pin
    # displacement. Debit the absolute relative slope between the clamp
    # boundary and filter return, in addition to both resistor currents.
    dynamic=[]
    for side,(a,b),caps,high in (("input",ACTIVE[:2],(.20,.35,1.,1.56),5.30),
                                   ("feedback",ACTIVE[2:],(2.e-6,6.e-6,30.e-6),5.55)):
        for c,rate in product(caps,(.010,.050,.30,.35,.40,.50,1.,5.86,25.,100.,200.,1000.,10000.,100000.)):
            i=high/(a*.99)+.05/(b*.99)+1.e-6
            q=i*1.e3+c*rate
            dynamic.append(dict(node=side,filter_uF=c,relative_slope_V_ms=rate,
                         source_mA=i*1000.,during_clamp_mA=q,spare_uA=(1.-q)*1000.,
                         rate_for_1mA_V_ms=(1.-i*1000.)/c,dual_mA=2.*q))
    emit('oil-256-terminal-I',dynamic)
    head=min(r['spare_uA'] for r in dynamic if r['relative_slope_V_ms']<=.30)
    require(len(dynamic)==98 and head>160. and min(q['spare_uA'] for q in dynamic)<0.,
            ("terminal current",head))
    # The inverting leg has only parasitic charge storage, not C511/521.
    # Linear capacitive feedthrough into D during a positive edge:
    #   Cp*v' + v/Rth = Cm*dV/dt
    # Refer Cp to the total node including the mutual Cm. For fixed Cp,
    # the largest RC constant bounds the lag on a monotone ramp.
    events=[]
    rth=1.01*ACTIVE[2]*ACTIVE[3]/sum(ACTIVE[2:])
    room=bounds["feedback"]
    for total,cf,cd,tr,tg in product((2.,4.,6.,12.,30.),(.01,.03,.10,.25,.50,1.),
                (0.,1.,2.),(0.,.5,2.,10.,100.,1000.),(.1,5.,100.,1000.)):
        if cf+cd>total:continue
        tau_ns=1.e-3*rth*total
        def loss(t):
            return 1. if not t else -expm1(-t/tau_ns)*tau_ns/t
        frac=loss(tr)
        input_mV=.10*1.e3*cd/total*loss(tg)
        other_mV=5.55e3*cf/total*frac
        extra=room-input_mV-other_mV
        events.append(dict(total_pF=total,output_to_minus_pF=cf,differential_pF=cd,
              output_rise_ns=tr,filter_return_ns=tg,tau_ns=tau_ns,return_mV=input_mV,
              output_pickup_mV=other_mV,combined_spare_mV=extra,
              max_cf_pF=(room-input_mV)*total/(5.55e3*frac),
              charge_budget_fC=room*total))
    emit('oil-256-inverse',events)
    require(min(r['combined_spare_mV'] for r in events)<0<
            max(r['combined_spare_mV'] for r in events),"inverting displacement")
    print("256 independent U502 steady plus return limits mV",bounds,
          "terminal slope guard uA",head)
