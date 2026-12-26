"""Bound installed U1404 pickup, wrong-way excursions and partial bias."""
import csv
from hashlib import sha256
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory
import os,subprocess,sys
from report import HERE,require,table
from run_cross import E,bind
from run_monitor import TOP,LOW,BIAS,node

# Include the principal load, source and return contacts around U1404.
# Force one ampere from each filter terminal to the receiver ground, then
# read the reciprocal voltage transfer at every listed source/sink pair.
AGND="U1404.2"
INJECT=("C1415.2","R830.2")
SITES=INJECT+tuple(("U154.1 R167.2 Q153.2 Q152.2 C162.2 C408.2 C411.2 U405.2 "
    "U151.3 U151.4 U151.5 U151.17 U1402.2 U1403.3 U202.2 C205.2 C1410.2 C1414.2 "
    "U201.1 U201.40 C201.2 C202.2 C203.2 C204.2 U401.3 U401.8 U401.12 U401.19 "
    "U402.1 U404.4 U406.2 C404.2 D402.2 R408.2 J201.3 J202.2 J203.2 TP213.1 "
    "U801.2 U804.4 U806.5 J801.6 C801.2 C121.2 C122.2 C128.2 C127.2 U121.14 "
    "U1401.1 U1401.4 C155.2 C156.2 U1002.2 U1001.7 U1102.5 F1.1 F1.2 J701.2 "
    "U1201.2 J1201.A1 J1201.A12 C1201.2").split())
PITCH=((.115,0.),(.10,.31))
RAW="RUN-filter-returns"


def execute(write):
    sys.path.insert(0,str(E/'design'))
    from foil import mesh,solve
    from board_readback import native
    geometry=native()
    out=[]
    with TemporaryDirectory() as folder:
        solver=Path(folder)/'foil'
        subprocess.run(['g++','-O3','-std=c++17','-ffp-contract=off',str(E/'design/foil.cpp'),
                        '-o',str(solver)],check=True)
        digest=bind()
        for pitch,phase in PITCH:
            n,edges=mesh(geometry,"GND",AGND,list(SITES),h=pitch,temp=125,corner=True,
                       stack="7628B",offset=phase,track_width=.80)
            z,detail=solve(solver,n,edges,len(SITES),runs=(0,1))
            print("Filter return",pitch,"mm",n,len(edges),z[:,:2],flush=True)
            for i,j in product(range(2),range(len(SITES))):
                out.append(dict(source=AGND,injection=INJECT[i],pickup=SITES[j],pitch_mm=pitch,
                           offset=phase,nodes=n,edges=len(edges),iterations=detail[i,0],
                           transfer_mOhm=z[i,j],digest=digest))
    table(RAW,out,write)


if __name__=="__main__":
    execute("--write" in sys.argv)


def returns(emit):
    """Single-pair transfers inferred by reciprocity in a linear resistive mesh."""
    with (HERE/(RAW+'-HOLD.csv')).open() as f:
        data=list(csv.DictReader(f))
    expected=product(PITCH,INJECT,SITES)
    params=bind()
    lookup={}
    for q,((pitch,phase),a,b) in zip(data,expected,strict=True):
        require(q["source"]==AGND and q["injection"]==a and q["pickup"]==b
                and float(q["pitch_mm"])==pitch and float(q["offset"])==phase
                and q["digest"]==params,"ground transfer record")
        lookup[pitch,a,b]=float(q["transfer_mOhm"])
    summary=[]
    for pitch,_ in PITCH:
        require(abs(lookup[pitch,*INJECT]-lookup[pitch,*reversed(INJECT)])<5e-6,"reciprocity")
        for a in INJECT:
            peak=lookup[pitch,a,a]
            lo,b=min((lookup[pitch,a,x],x) for x in SITES if x not in INJECT)
            hi,c=max((lookup[pitch,a,x],x) for x in SITES if x not in INJECT)
            require(lo>=-5e-6 and 0.<hi<=peak+5e-6,"DC ground solution")
            for total in (.005,.50,.945,1.25,2.5,4.25,6.,12.):
                # Include an endpoint directly at local zero as an upper
                # estimate. The two filter pads are high-impedance. Give
                # a separate 5 mA to a source on one of these pads.
                loss=1.25*(hi*total+peak*.005)
                summary.append(dict(mesh_mm=pitch,measured=a,return_from=AGND,return_to=c,
                    minimum_at=b,minimum_mOhm=lo,maximum_mOhm=hi,self_mOhm=peak,
                    gross_step_A=total,ground_step_mV=loss,all_at_contact_mV=1.25*peak*total))
    emit("RUN-return-motion",summary)
    picks={k:max(q["ground_step_mV"] for q in summary if q["measured"]==k and
              q["gross_step_A"]==4.25) for k in INJECT}
    print("Maximum differential from 4.25 A of DC steps, 125% mesh sensitivity mV",picks)
    return tuple(picks[k] for k in INJECT)


# fF, rounded *up* from independent physical sweeps of the 247 routing.
# Oppose every terminal, including RUN_OK. Keep the earlier single-point
# lower floor, assembled limits, extra load and pressurized fillet cases.
GEOMETRY=(("air",2.,5.,2.,4.,4.,2.),
          ("flood",10.,20.,10.,22.,21.,6.),
          ("extra",20.,40.,60.,44.,42.,12.))


def network(top,bottom,bias,tol,cs,cf,bridge,cbody):
    """Prove no ringing from the passive network for a monotone input.

    For H(s)=(n2*s^2+n1*s+n0)/(s^2+(p+q)*s+p*q), q>=p>0, subtract
    the direct feedthrough n2. Its impulse response has the form
    A*exp(-pt)+B*exp(-qt). It is nonnegative iff A>=0 and A+B>=0.
    Use kohm, pF and ns. Include R829 body C in the internal bridge.
    """
    from math import sqrt
    ra=1.*(1.+tol[0]*.0125)
    rt=top*.001*(1.+tol[1]*.0125)
    rb=bottom*.001*(1.+tol[2]*.0125)
    rq=bias*.001*(1.+tol[3]*.025)
    u=1./ra
    v=1./rt
    w=1./rb
    z=1./rq
    a=cs+bridge
    b=cf+bridge+cbody
    e=u+v
    f=v+w+z
    d=a*b-bridge**2
    slope=(a*f+b*e-2.*bridge*v)/d
    base=(e*f-v**2)/d
    q=.5*(slope+sqrt(slope*slope-4*base))
    p=base/q
    for label,x,y,o in (("RUN",0.,u*bridge,u*v),
                          ("logic",a*cbody,a*z+e*cbody,e*z),
                          ("return",a*cf,a*w+e*cf,e*w)):
        # Passive shunt displacement on return need not be monotonic.
        # Its DC and charge transfer are opposed separately below.
        direct=x/d
        jump=y/d-direct*slope
        slow=(o/d-direct*base-p*jump)/(q-p)
        yield dict(source=label,wire_sign=tol[0],top_sign=tol[1],bottom_sign=tol[2],
            bias_sign=tol[3],source_pF=cs,shunt_pF=cf,cross_pF=bridge,R831_body_pF=cbody,
            slow_ns=1./p,fast_ns=1./q,feed=direct,settled=o/(d*base),initial_per_ns=jump,
            slow_per_ns=slow,monotone=(direct>=0. and slow>=0. and jump>=0.))


def poles(emit):
    seq=[]
    for signs in product((-1,1),(-1,1),(-1,1),(-2.,-1.4,-1.,1.,1.4,2.)):
        for cs,shunt,bridge,cbody in product((.2,60.),(26.46,52.54,78.5),(.021,.141,1.),(0.,.142,1.)):
            seq.extend(network(TOP,LOW,BIAS,signs,cs,shunt,bridge,cbody))
    emit("RUN-poles",seq)
    actual=[q for q in seq if q["cross_pF"]<=.141 and q["R831_body_pF"]<=.142]
    require(all(r["monotone"] for r in actual if r["source"] in ("RUN","logic")),
            "step or rail overshoot")
    require(any(not r["monotone"] for r in seq if r["source"]=="return"),"ground pressure")
    print("RUN slow pole ns",max(r["slow_ns"] for r in actual))


def unpowered():
    """Min/max pin bias with the supervisor powered down and Y charged.

    A real floating output can be slightly negative at the remote tap.
    Solve both dividers together. Include an independent hard clamp at
    ground to distinguish EN and gate leakage from input bias.
    """
    from handoff import actual,CONFIG
    data=[]
    for old,age,level,source in product((True,False),(.025,.035,.05),(0.,1.45,1.57,1.60,1.80,3.,3.49),
                                    ('clamp','orphan','plus50','late-low','steady')):
        worst=None
        r829,r830,r831=(110000.,31600.,750000.) if old else (TOP,LOW,BIAS)
        for a,b,c,d,e,f in product((-1,1),repeat=6):
            p,q,t,_=actual(CONFIG,(a,b,c,1))
            upper=(r829+1000.)*(1+d*.0125)
            down=r830*(1+e*.0125)
            high=r831*(1+f*age)
            line=p+q+t
            # Input current at the comparator sign '-' is a sink.
            # Positive U154 and comparator return shift lowers the node.
            z,drive,branch=node(upper,down,high,level,.080,-1.e-6)
            back=-10.e-6*t-2.e-6*(q+t)
            drop=drive-.080
            if source in ('orphan','plus50'):
                raw=((50.e-6 if source=='plus50' else 0.)+drive/branch+back/line)/(1./line+1./branch)
            else:
                raw={'clamp':0.,'late-low':.30,'steady':3.001}[source]
            val=drop+(raw-drive)*z/branch
            full=(val,raw,p,q,t,upper,down,high,back)
            if worst is None or full<worst:worst=full
        val,raw,p,q,t,upper,down,high,back=worst
        data.append(dict(version='247' if old else '248',supply_V=level,state=source,
                   R831_drift=age,GND_shift_mV=80.,pin_sink_uA=1.,EN_sink_uA=10.,gate_sink_uA=2.,
                   R159=p,R166=q,R167=t,upper_ohm=upper,R830=down,R831=high,
                   unloaded_RUN_mV=1000.*back,RUN_mV=1000.*raw,min_input_mV=1000.*val))
    return data


def limits(emit,fg,rg):
    """Bound any distinct upward or downward reversal in a switching aperture.

    At this passive RC port the driving point impedance is a positive sum
    of simple poles (diagonalize C^-1/2 G C^-1/2). Thus for injection via a
    parasitic Cx, s Cx Z(s) consists of a positive instantaneous jump and
    a relaxation kernel of equal opposite area. The prefactor is no more
    than Cx / C1415. Arbitrary aggressor activity at fixed amplitude costs
    twice that movement between any two samples. Directional rail/drive
    steps use the nonnegative impulse test above. Include an independent
    adverse motion on the resistor and capacitor returns.
    """
    terms=unpowered()
    emit("RUN-input-bias",terms)
    def low(version,level,source):
        return next(x["min_input_mV"] for x in terms if x["version"]==version
                    and x["supply_V"]==level and x["state"]==source and x["R831_drift"]==.025)
    require(all(low(v,1.60,"orphan")<low(v,1.60,"clamp") for v in ("247","248"))
         and low("248",1.60,"orphan")>low("247",1.60,"clamp")>0.,
         "shared bias and floating EN")
    highZ=1./(1./((1000.+TOP)*1.0125)+1./(LOW*1.0125)+1./(BIAS*1.05))
    raw_gain=highZ/((1000.+TOP)*.9875)
    rail_gain=highZ/(BIAS*.95)
    return_gain=highZ/(LOW*.9875)
    q=[]
    # The 4.25 A return column describes the sum of the absolute current
    # changes on unrelated paths. It is NOT 4.25 A through a comparator.
    variations=(("electrostatic",0.,0.,0.,0.),("DC-returns",1.,0.,0.,0.),
                ("5mV-50mV-50nA",1.,5.,50.,.050),("logic-range",1.,5.,344.,.050),
                ("leakage",1.,0.,0.,2.),("opposed-reference",1.,160.,344.,2.),
                ("double-current",2.,5.,50.,.05))
    for (site,uart,esp,mr,v,s,other),cap,t in product(GEOMETRY,
            (1.26,15.68,26.46,27.54,52.54,53.54,78.50),variations):
        label,scale,raw,rail,current=t
        # RUN_SENSE and +3V3 already enter through the passive network
        # above. No wrong-way motion is assumed for a monotonic collapse.
        # Also price independent full opposing steps on those conductors
        # if the capacitive component is decoupled from the source path.
        caught=((uart+esp+mr)*3.49+other*5.10)/cap
        independent=(v*3.49+s*5.18)/cap
        local=2.*fg*scale+rg*scale*return_gain
        shared=raw_gain*raw+rail_gain*rail+highZ*.001*current
        need=2.*caught+local+shared
        forced=need+2.*independent
        # Two trip observations and two extremum observations, with
        # separate absolute errors at each. The strict inequality avoids
        # claiming a grazing trajectory is immune.
        for error in (0.,.25,1.,2.):
            q.append(dict(material=site,C_pF=cap,motion=label,ground_multiplier=scale,
               raw_motion_mV=raw,rail_motion_mV=rail,leak_motion_uA=current,
               raw_gain=raw_gain,rail_gain=rail_gain,resistance_ohm=highZ,
               external_step_mV=caught,uncorrelated_step_mV=independent,
               return_mV=local,shared_mV=shared,required_gap_mV=need,
               forced_independent_mV=forced,per_endpoint_error_mV=error,
               measured_gap_must_exceed_mV=need+4.*error,independent_gap_mV=forced+4.*error,
               box_spare_mV=.4-need-4.*error,typical_spare_mV=20.-need-4.*error,
               typical_extra_spare_mV=20.-forced-4.*error))
    emit('RUN-hysteresis',q)
    def pick(site,case,error=1.):
        return next(r for r in q if r['C_pF']==26.46 and r['material']==site and
                    r['motion']==case and r['per_endpoint_error_mV']==error)
    require(pick('air','DC-returns')['box_spare_mV']<0. and
            pick('air','5mV-50mV-50nA')['typical_spare_mV']<0. and
            pick('air','5mV-50mV-50nA',.25)['typical_spare_mV']>0. and
            pick('air','opposed-reference')['typical_spare_mV']<0. and
            pick('flood','DC-returns')['required_gap_mV']>pick('air','DC-returns')['required_gap_mV'],
            'hysteresis bookends')
    print("Minimum measured hysteresis mV including four endpoint errors",[
        (t,pick(t,'5mV-50mV-50nA')['measured_gap_must_exceed_mV']) for t, *_ in GEOMETRY])
    # A late orphan cannot be simultaneous with an ESP boot edge under
    # normal sequencing. The service cable can still drive UART. Retain
    # full activity as an adverse pressure, and include the GPIO's last
    # possible edge at the independent 1.57 V test.
    floors=[]
    for r,(site,uart,esp,mr,v,s,other),cap,toggle in product(
               terms,GEOMETRY,(1.26,26.46,52.54,78.50),('quiet','service','all','decorrelated')):
        if r['state'] not in ('orphan','clamp','plus50'):continue
        stress={'quiet':0.,'service':uart*3.49+other*5.10,
                'all':(uart+esp+mr)*3.49+other*5.10,
                'decorrelated':(uart+esp+mr+v)*3.49+s*5.18+other*5.10}[toggle]/cap
        offset=fg+rg*return_gain
        warranted=r["supply_V"]>=1.60
        value=r["min_input_mV"]-stress-offset
        floors.append(dict(version=r['version'],material=site,C_pF=cap,
              logic_V=r['supply_V'],R831_drift=r["R831_drift"],state=r['state'],activity=toggle,
              bias_mV=r["min_input_mV"],field_mV=stress,ground_mV=offset,
              min_VIN_mV=value,headroom_mV=value if warranted else value+300.,
              required_reference_mV=0. if warranted else -300.))
    emit('RUN-partial-noise',floors)
    rows=[r for r in floors if r['C_pF']>=26.46 and r['version']=='248' and
          r['material']=='air' and r['activity']!='decorrelated']
    require(min(r['headroom_mV'] for r in rows)>0. and
            any(r['headroom_mV']<0. for r in floors if r['version']=='247' and
                r['state']=='orphan' and r['activity']=='quiet' and r['logic_V']==1.6),
             'operating floor and displaced direct-control miss')
    print("Partial pin floor mV",min(r['headroom_mV'] for r in rows))


def recross(emit,spice,write):
    if spice:
        subprocess.run([os.environ["CAM"],"-B",str(Path(__file__).resolve())]+
            (["--write"] if write else []),check=True,env=dict(os.environ,OPENBLAS_NUM_THREADS="1"))
    fg,rg=returns(emit)
    poles(emit)
    limits(emit,fg,rg)
    rising_supply(emit)


def rising_supply(emit):
    # Transfer derivative at s=0 bounds lag from every monotone source
    # segment with bounded slope if the impulse kernel is nonnegative.
    # Use the two eigen-time constants with no numerator-zero credit.
    # Treat initial pin charging with RUN absent as the pessimistic
    # partial case and separately account the rival leakage direction.
    with (HERE/'RUN-poles-HOLD.csv').open() as f:
        seen=list(csv.DictReader(f))
    valid=[q for q in seen if q['source']=='logic' and q['monotone']=='True'
           and float(q['cross_pF'])<=.141 and float(q['R831_body_pF'])<=.142]
    with (HERE/'RUN-partial-noise-HOLD.csv').open() as f:
        base=list(csv.DictReader(f))
    rows=[]
    for c,scenario,slope in product((26.46,52.54,78.50),('quiet','service','all','decorrelated'),
                                     (.001,.00346,.010,.025,.050,.10,.25,1.)):
        largest=max((float(q['slow_ns'])+float(q['fast_ns']))*float(q['settled'])
                    for q in valid if float(q['shunt_pF'])<=c)
        floor=min(float(r['headroom_mV']) for r in base if r['version']=='248' and
                  r['material']=='air' and float(r['C_pF'])>=26.46 and
                  r['activity']==scenario and r['state']=='orphan' and float(r['logic_V'])>=1.60)
        # 1 ns * 1 V/us = 1 mV. Round the moment up by 0.1%.
        lag=largest*slope*1.001
        rows.append(dict(load_upper_pF=c,state=scenario,V3_V_us=slope,lag_ns=largest,
                installed_static_mV=floor,rising_lag_mV=lag,rising_margin_mV=floor-lag,
                largest_supported_V_us=floor/(largest*1.001)))
    emit('RUN-supply-lag',rows)
    fit=[r for r in rows if r["load_upper_pF"]<=52.54 and r["V3_V_us"]<=.025 and
                            r["state"]!='decorrelated']
    require(min(r["rising_margin_mV"] for r in fit)>0. and
            min(r["rising_margin_mV"] for r in rows)<0.,"powered floor on ramp")
    print("U1404 input rising corner mV",min(r["rising_margin_mV"] for r in fit))
