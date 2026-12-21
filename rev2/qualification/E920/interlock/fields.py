"""Estimate unguarded and grounded SOIC pin coupling without claiming package limits."""
from collections import defaultdict
from csv import DictReader
from itertools import product
from pathlib import Path
from subprocess import run
from tempfile import TemporaryDirectory
from check import BASE,require
from coupling import read,mid_effect

def mesh():
    # Values in mm. Omit the guard, then retain its actual nominal width
    # and the lower 80% manufacturing width. Max solder is a sensitivity,
    # it is not a controlled fillet measurement.
    for high,height,guard in product((False,True),(0.,.08,.20,.35),(False,True)):
        w,h,t,g,mask,er=(.72,.224,.08,.176,.035,4.6) if high else (.60,.203,.070,.220,.020,4.4)
        for step,extent in ((.035,3.),(.020,3.),(.015,4.)):
            yield dict(upper=high,pitch_mm=1.27,width_mm=w,length_mm=1.95,h_mm=h,t_mm=t,
                fillet_mm=height,guard_mm=g if guard else 0.,mask_mm=mask,er=er,
                mesh_mm=step,extent_mm=extent)

def field(emit,solve):
    inputs=list(mesh())
    if solve:
        text="".join(" ".join(map(str,list(row.values())[1:]))+"\n" for row in inputs)
        with TemporaryDirectory() as temp:
            exe=Path(temp)/"land"
            run(["g++","-std=c++17","-O3","-ffp-contract=off",str(BASE/"fields.cpp"),"-o",exe],check=True)
            raw=run([exe],check=True,text=True,capture_output=True,input=text).stdout.splitlines()
        require(len(raw)==len(inputs),"land solver count")
        data=[]
        for k,line in zip(inputs,raw):
            n,steps,c,cm,res=line.split()
            data.append(dict(**k,nodes=int(n),iterations=int(steps),driven_fF=float(c),
                             mutual_fF=float(cm),residual_fF=float(res)))
        emit("land-field",data)
    data=read("land-field")
    require(len(data)==len(inputs) and all(all(q[k]==str(v) if type(v) is bool else float(q[k])==v
                                for k,v in d.items()) for q,d in zip(data,inputs)),"land grid")
    pairs=defaultdict(list)
    for q,k in zip(data,inputs):
        cm=float(q["mutual_fF"])
        require(float(q["residual_fF"])<1.e-5 and 0<cm<float(q["driven_fF"]),"land conservation")
        pairs[k["upper"],k["fillet_mm"],k["guard_mm"]>0].append(cm)
    for (high,height,guard),values in pairs.items():
        require(abs(values[-1]/values[-2]-1)<.05 and max(values)/min(values)<1.1,"field refinement")
        if guard:require(max(values)<min(pairs[high,height,False]),"guard ordering")
    return pairs

def qualification(emit,solve=False):
    pairs=field(emit,solve)
    pads=read("comparator-pads")
    trig={"SD_BUS_ON","CORE_RAILS_GOOD"}
    for q in pads:
        if q["neighbor"] in trig:
            require(float(q["guard_mm"])>=.22 and float(q["overlap_mm"])>=1.95-1.e-6,
                       "missing output guard")
        require(abs(float(q["width_mm"])-.60)<1.e-6 and abs(float(q["length_mm"])-1.95)<1.e-6,
                "land dimensions")
    require(len(pads)==4 and {r["neighbor"] for r in pads}==trig|{"INPUT_MON","CARD_MON"},"land pairs")
    traces=read("parallel")
    def ct(net,other):
        return sum(float(q["image_proxy_pF"]) for q in traces
                   if q["net"]==net and q["neighbor"]==other)
    out=sum(ct("SD_REF",key) for key in trig)
    mon=max(ct("SD_REF","INPUT_MON"),ct("INPUT_MON","SD_REF"))
    card=max(ct("SD_REF","CARD_MON"),ct("CARD_MON","SD_REF"))
    vin=ct("INPUT_MON","5V_VIN")
    with (BASE.parent/"auxiliary/ground-veto-HOLD.csv").open() as stream:
        ground=1.1*max(abs(float(row[k])) for row in DictReader(stream)
                       for k in ("warning_diff_mV","veto_diff_mV"))
    # Sensitive trigger only while both rails have qualified, RC settled
    # and request is permitted. Oppose both reference inputs to the active
    # sense input. A pulse on either output can move the common reference.
    static=2.+670.*10.**(-50./20.)+.19+ground+2.e-6*(2.*8141.+9250.)
    cases=[]
    for C,guard,height,scale,extra,model in product(
             (0.,150.,220.,470.,510.,560.,1000.),(False,True),(.20,.35),(1.,1.5,2.),
             (0.,.005,.020,.100),("qualified","full input step","package bypass")):
        c=max(pairs[True,height,guard])*.001
        bare=max(pairs[True,height,False])*.001
        # One package contribution per output, both polarity combinations
        # charged against us. Use the unguarded pair for the input neighbors.
        p=scale*(out+2.*c)+2.*extra
        a=scale*(mon+bare)+extra
        b=scale*(card+bare)+extra
        h=scale*vin
        den=.95*C+5.
        # Independent extremes, including a full 700mV change on CARD_MON.
        # Use 70mV on INPUT_MON and also at the tap as a switching kick
        # above a .25V/us ramp. A full 44V input step defeats this envelope.
        top,adc=(44000.,3700.) if model=="full input step" else (70.,70.)
        ref_kick=(3460.*p+adc*a+700.*b)/den
        # Bound instantaneous transfer without claiming any pulse filtering.
        # Credit no attenuation from the driven mutual capacitance itself.
        monitor=(ref_kick*max(a,b)+top*h)/5.
        if model=="package bypass":monitor+=3460.*.005/5.
        # Bound source displacement on the monitor through the maximum
        # estimated input resistance. A 70mV reference displacement over
        # the fastest admitted RC bounds its sustained derivative.
        slew=9250.*.001*(.25*h+.25/11.9*a+.070/3.5*max(a,b))
        # 5 pF minimum for each input. Round the secondary feedback gain
        # upward rather than treating two coupled inputs as independent.
        gain=1./(1.-(a+b)**2/(5.*den))
        mid=mid_effect(ct,scale,top)
        pulse=(ref_kick+monitor+slew+mid)*gain
        case=C==470. and guard and model=="qualified" and height==.20 and extra==0.
        cases.append(dict(selected=case,model=model,ceramic_pF=C,guard=guard,fillet_mm=height,
             multiplier=scale,extra_each_pF=extra,pad_fF=c*1000.,unguarded_fF=bare*1000.,
             ref_outputs_pF=p,input_pF=a,card_pF=b,tap_pF=h,ground_mV=ground,DC_mV=static,
             ref_kick_mV=ref_kick,monitor_kick_mV=monitor,slew_mV=slew,secondary=gain,
             midpoint_mV=mid,sum_mV=static+pulse,spare_mV=5.-static-pulse))
    emit("comparator-kick",cases)
    cond=min(r["spare_mV"] for r in cases if r["selected"])
    print("Comparator conditional full land model mV",cond)
    require(cond>0 and any(r["spare_mV"]<0 and r["guard"] and r["ceramic_pF"]==470.
                           and r["model"]=="qualified" for r in cases),"coupling envelope")
