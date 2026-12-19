"""Additional stimulus set using C(V) rather than a constant pair value.

Keep the existing capacitor points and threshold guards in all original
jobs. Use separate charge laws at the two pads on the installed network.
The approximate DC curve is a sensitivity input, not a production limit.
"""
from itertools import product
from math import log10
import subprocess

import split_pair as split
from results import HOME, read, require, table, output
from power import retrofit

OUT = HOME/"checks/power"
chart = [(float(r["volts"]), .01*float(r["approx_delta_pct"]))
         for r in read(OUT/"TDK-chart.csv") if r["chart"]=="DC_only" and float(r["volts"])<=6.3]
require(len(chart)==8 and chart[0][0]==0 and chart[-1][0]==6.3, "chart")
# Each (scale,offset) means 33 uF * initial * aging * (1+bias+thermal+guard).
# No second X7S multiplier is applied to an already coupled chart.
LOW = (.8*.8, -.22-.10)
HIGH = (1.2, .22+.05)
NOM = (1., 0.)
MAX_AGE = (.8*.8, 0.)
MAX_INIT = (1.2, 0.)
LAWS = [
    ("room estimate", NOM, NOM),
    ("both low", LOW, LOW),
    ("both high", HIGH, HIGH),
    ("C127 low", LOW, HIGH),
    ("C128 low", HIGH, LOW),
    ("matched T, C127 aged", MAX_AGE, MAX_INIT),
    ("matched T, C128 aged", MAX_INIT, MAX_AGE),
]


def integral(profile, stop):
    """Independent piecewise integration. C in uF, charge in uC and energy in uJ."""
    scale, shift = profile
    q = energy = 0.
    require(0<=stop<=6.3, "range")
    for (x,a),(y,b) in zip(chart,chart[1:]):
        start = 33*scale*(1+shift+a)
        slope = 33*scale*(b-a)/(y-x)
        span = min(y,stop)-x
        dq = (start + .5*slope*span)*span
        q += dq
        energy += x*dq + .5*start*span**2 + slope*span**3/3
        if y>=stop:
            return start+slope*span, q, energy
    raise ValueError("charge integral")


def points():
    data = []
    for (label, first, second),volts in product(LAWS,(0.,1.2,2.,2.5,3.2,4.,4.9,5.,5.1,6.3)):
        a,u,h = integral(first,volts)
        b,v,g = integral(second,volts)
        require(13.2<=a+b<=102.96 and 13.2*volts<=u+v<=102.96*volts
                and 13.2*volts**2/2<=h+g<=102.96*volts**2/2, "charge and energy box")
        data.append(dict(law=label,voltage_V=volts,C127_scale=first[0],C128_scale=second[0],
                         C127_offset=first[1],C128_offset=second[1],
                         C127_uF=a,C128_uF=b,pair_uF=a+b,C127_fraction=a/(a+b),
                         charge_uC=u+v,energy_uJ=h+g,upper_charge_reserve_uC=102.96*volts-(u+v)))
    require(abs(min(r["pair_uF"] for r in data)-19.008)<1e-8 and
            abs(max(r["pair_uF"] for r in data)-102.168)<1e-8, "match TDK envelope")
    table(OUT/"TDK-charge.csv", data)
    # Recheck losses above the assumed 20% ceiling as adverse controls.
    extra=[]
    for rate,v in product((.04,.05,.075,.10,.12), (4.9,5.,5.1,6.3)):
        factor=1-rate*log10(87660.)
        c=2*integral((.8*factor,LOW[1]),v)[0]
        extra.append(dict(loss_per_decade=rate,hours=87660,age_factor=factor,voltage_V=v,
                     combined_uF=c,age_within_box=factor>=.80,clears_16u5=c>=16.5,clears_13u2=c>=13.2))
    require(all(t["clears_16u5"] for t in extra if t["age_within_box"]) and
            any(not t["clears_13u2"] and t["voltage_V"]==5.1 for t in extra),"aging controls")
    table(OUT/"TDK-life-stress.csv",extra)


def prepare():
    # Statically compare an independent integration to the compiled inverse
    # while charging and discharging. Reverse sign to cross zero on every law.
    header=(HOME/"tools/tdk_charge.hpp").read_text()
    cpp=split.cpp.with_name("charge_check.cpp")
    tests=[]
    for profile in sorted({q for _,a,b in LAWS for q in (a,b)}):
        a,b=profile
        tests.append("{DifferentialC law("+repr(a)+","+repr(b)+");")
        prior=0.
        for v in (0.,1.2,2.5,5.1,4.9,3.2,5.,6.299999,-6.29,-4.421,-.025,0.):
            q=integral(profile,abs(v))[1]*(-1 if v<0 else 1)
            tests.append(f"if(std::abs(law.step({q-prior})-({v}))>1.e-10) return 1;")
            prior=q
        tests.append("}")
    cpp.write_text("#include <cmath>\n#include <stdexcept>\n"+header+"\nint main(){\n"+"\n".join(tests)+"\n}\n")
    def compile(path):
        out = path.with_suffix("")
        subprocess.run(["g++","-O3","-ffp-contract=off","-std=c++17",path,"-o",out],check=True)
        return out
    subprocess.run([compile(cpp)],check=True)
    code=split.cpp.with_name("charge_buck.cpp")
    code.write_bytes(split.cpp.read_bytes())
    retrofit(code,"struct Interval {",header+"\nstruct Interval {")
    params = ",\n".join("{"+",".join(map(str,(*a,*b)))+"}" for _,a,b in LAWS)
    retrofit(code,"    const double asym=", "    const double laws[][4]={"+params+"};\n"+
             """    const int pair=static_cast<int>(knob("PAIR_LAW",-1));
    if(pair<0 || pair>=int(sizeof(laws)/sizeof(laws[0])))return 1;
    const auto& law=laws[pair];
    DifferentialC left(law[0],law[1]),right(law[2],law[3]);
    const double asym=""")
    # The same RL matrix uses the previous capacitor voltages. It does not
    # use the first two gain entries except for Euler voltage increments.
    # Replace both of those increments with the exact inverse charge update.
    retrofit(code,"        out=tap[6];","""        volt[0]=left.step(amps[0]*dt*1e6);
        volt[1]=right.step(amps[1]*dt*1e6);
        out=tap[6];""")
    split.iso.exe=compile(code)


def stimuli():
    for j,(_,a,b) in enumerate(LAWS):
        # Nominal parameters passed to the source record are the tangent
        # capacitances at 5 V. The kernel advances using Q on each step.
        c=integral(a,5.)[0]
        total=c+integral(b,5.)[0]
        for (i,ns,phase),f,h,pf in product(((230,10.,.5),(231,2.,.25),(1328,50.,.25),(1457,50.,.25)),
                                         (360000,400000,440000),(5.,1.25),("fast","reactive")):
            high=i<1000
            key="foil@6.0@10.35@1.0@0.5" if high else "foil@48.0@10.35@1.0@0.5"
            row=dict(suite="timing" if high else "uvlo",line=i,corner="fast" if high else "hot",
                     pwm=(f,5.1,ns,phase),charge_law=j)
            # The finer test resolves fast PWM edges. Retain the 5 ns
            # approximation on the slower cases for comparison.
            if ns<5 and h==5:
                h=.3125
            yield row,key,h,1.,.5,c/total,pf,.8,0.,.99,50.,total/66


def main():
    points()
    prepare()
    cases=list(stimuli())
    rows = split.exercise(cases)
    for t,a in zip(rows,cases,strict=True):
        t["curve"]=LAWS[a[0]["charge_law"]][0]
    require(len(rows)==336,"nonlinear sample count")
    report=split.inspect("dynamic pair",rows)
    table(OUT/"TDK-dynamic.csv", rows)
    output(OUT/"TDK-dynamic.json",dict(total=report,by_curve={
           v:split.summary([r for r in rows if r["curve"]==v]) for v,_,_ in LAWS},
           status="HOLD. Piecewise DC approximation. Obtain actual C(V,T,frequency,history), ESR and loss." ))
    bad=[t for t in rows if t["flags"]]
    require(all(t["installed"] and t["R124_nominal"]==8450 for t in rows) and not bad,
            ("nonlinear response",len(bad),bad[:1]))
    print("PASS voltage-dependent TDK pair",len(rows),report)


if __name__=="__main__":
    main()
