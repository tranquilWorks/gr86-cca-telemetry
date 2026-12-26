"""Independent search for a U154 divider that draws at most 800 uA at 3.34 V.

The actual board must demonstrate that loaded voltage in hardware. This
offline sensitivity changes only resistor values and keeps the existing 50 us
loss, 100 ns overlap and 1.65 V enable tests. No circuit changes are issued.
"""
from collections import Counter
from pathlib import Path
from itertools import product
from hashlib import sha256
from tempfile import TemporaryDirectory
from argparse import ArgumentParser
import csv
import math
import os
import re
import subprocess

import handoff
import run_monitor
from report import HERE,require,table


E96=(100,102,105,107,110,113,115,118,121,124,127,130,133,137,140,143,147,150,
     154,158,162,165,169,174,178,182,187,191,196,200,205,210,215,221,226,232,
     237,243,249,255,261,267,274,280,287,294,301,309,316,324,332,340,348,357,
     365,374,383,392,402,412,422,432,442,453,464,475,487,499,511,523,536,549,
     562,576,590,604,619,634,649,665,681,698,715,732,750,768,787,806,825,845,
     866,887,909,931,953,976)
FIELDS=("R159","R166","R167","R164")
CONFIG=tuple(map(int,handoff.CONFIG))
LO,HI=.9875,1.0125
SOURCE=HERE/"RUN_quartets.cpp"
GRID="RUN-E96-search"
SELECTION="RUN-E96-limits"
CROSS="RUN-E96-spice"


def read(name):
    with (HERE/(name+"-HOLD.csv")).open() as stream:
        return list(csv.DictReader(stream))


def e96(a,b):
    return tuple(f*k for k in (1,10) for f in E96 if a<=f*k<=b)


def fixture():
    # Use the actual contact and returns from the coupled +50 mV screen.
    # Branch currents in that screen include 1.2 mA for R164. Keeping
    # R164 >= 4420 covers 5.10 V plus even a 50 mV opposed return shift.
    [r]=[z for z in read("RUN-separate") if z["storage"]=="second500" and
          z["case"]=="pinned50mV" and z["high_Z"]=="False" and
          all(float(z[k])==v for k,v in (("GND_A",4.25),("scale",1.25),
           ("extra_uA",50.),("V3_V",3.49),("other_Y_A",1.25)))]
    require(5.15/(4420.*LO)<.0012 and float(r["RUN_max_V"])==.30,"shunt path")
    return tuple(float(r[k])*f for k,f in
        (("Y_at_R164_V",1.),("pair_mV",.001),("raised_EN_mV",.001)))


def sense(v):
    # Include the series 1k ahead of the 68k1 input, 5% R831 pressure,
    # opposed offsets and current, and both powered V3 endpoints.
    draws=[]
    for hi,lo,bias,i,rail in product((LO,HI),(LO,HI),(.95,1.05),(-1.,1.),(1.6,3.49)):
        _,u,z=run_monitor.node(69100.*hi,19600.*lo,470000.*bias,rail,-.08,i*1.e-6)
        draws.append((v-u)/z)
    return max(draws)


I334,I3001=sense(3.34),sense(3.001)


def static(p,q,t,x):
    """Necessary DC witnesses. Each row can disqualify an unfitted option."""
    y,pair,offset=x
    # Maximum current of the series path has all parts low. The
    # opposing EN and gate current is supplied by the supervisor.
    total=(p+q+t)*LO
    extra=(t*10.e-6+(q+t)*2.e-6)*LO
    u3=1.e6*((3.001+extra)/total+I3001)
    u34=1.e6*((3.34+extra)/total+I334)
    # Minimize EN with the bottom resistor low, the others high.
    en=(3.001-(p+q)*HI*10.e-6-p*HI*2.e-6)*t*LO/((p+q)*HI+t*LO)
    # Oppose the 0.30 V output clamp with positive pin sources and
    # maximum gate elevation. Test both old and measured return bounds.
    a=p*LO
    b=(q+t)*HI
    base=(.30*b+a*(10.e-6*t*HI+2.e-6*b))/(a+b)+.05
    elevated=base+a*offset/(a+b)
    def channel(gs):
        return 2.e-8+min(2.,.000625*math.exp((gs-.4)/.035))
    g,g2=map(channel,(base,elevated))
    vi=4.25-.125-.10-.93*(.12+80./210.56)-40.*4.2/210.56
    # Static gate model and timed second-peak with separate terminal
    # shifts. Solve R164<ceiling on each using the exact inequalities.
    r1=(vi+.05-2.50)/((2.5*g+11.e-6)*HI)
    r2=(y-2.50)/(((2.5+pair)*g2+11.e-6)*HI)
    # Opposing +50 uA on open output, high input bias and weak ground.
    # Check both independent resistance endpoints on the input side.
    b0=470000.*.95
    z=1./(1./(19600.*HI)+1./b0)
    branch=.08+z*(3.49/b0+1.e-6)
    n=(p+q+t)*HI
    release=max((50.e-6+branch/(lead+z)+(t*10.e-6+(q+t)*2.e-6)*HI/n)/
                (1./n+1./(lead+z)) for lead in (69100.*LO,69100.*HI))
    return (u3,u34,en,g,g2,r1,r2,release,vi)


def candidates(x):
    branches=(e96(1000,2320),e96(100,1000),e96(2200,3480),e96(4420,10000))
    count=math.prod(map(len,branches))
    first=Counter()
    selected=[]
    for p,q,t in product(*branches[:3]):
        u3,u34,en,g,g2,r1,r2,v,_=static(p,q,t,x)
        for failure,flag in (("current",u34>800. or u3>800.),("enable",en<=1.65),
                 ("gate",g2>20.e-6),("orphan",v>=.30)):
            if flag:
                first[failure]+=len(branches[3])
                break
        else:
            for r in branches[3]:
                if r>=r1:first["static"]+=1
                elif r>=r2:first["returns"]+=1
                else:selected.append((p,q,t,r))
    require(sum(first.values())+len(selected)==count and selected,"E96 grid")
    return selected,dict(total=count,**{k:first[k] for k in
        ("current","enable","gate","orphan","static","returns")})


def delimiters(g,step):
    return "".join("%d %d %d %d %s\n"%(*p,step) for p in g).encode("ascii")


def solve(points,step):
    with TemporaryDirectory() as folder:
        exe=Path(folder)/"RUN"
        subprocess.run(["g++","-std=c++17","-O3","-ffp-contract=off",
                        str(SOURCE),"-o",str(exe)],cwd=folder,check=True)
        result=subprocess.run([str(exe)],cwd=folder,input=delimiters(points,step),
                                capture_output=True,check=True)
    data=[tuple(map(float,r.split())) for r in result.stdout.splitlines()]
    require(len(data)==len(points) and all(len(r)==2 and -4.<r[0]<4. and
              (0.<r[1]<65. or r[1]==99.) for r in data),"finite sign pair")
    return data


def ranking(g,counts,step):
    times=solve(g,step)
    wait=[j for j,(a,b) in enumerate(times) if b<50.]
    pulse=[j for j,(a,b) in enumerate(times) if a<.1]
    both=sum(times[j][0]<.1 for j in wait)
    valid=range(len(times))
    jw=min(wait,key=lambda j:times[j][0])
    jp=min(pulse,key=lambda j:times[j][1])
    jt=min(valid,key=lambda j:max(times[j][0]-.1,times[j][1]-50.))
    # Bind all outcomes, including late controls, with 10 ps time bins.
    digest=sha256("".join(f"{round(1.e5*a)} {round(1.e5*b)}\n" for a,b in times).encode()).hexdigest()
    return dict(**counts,step_ns=step*1000.,survivors=len(g),
                overlap_below_100ns=len(pulse),residual_below_50us=len(wait),both=both,
                no_300_by_65us=sum(b==99. for a,b in times),
                minimum_overlap_ns=times[jw][0]*1000.,minimum_wait_us=times[jp][1],
                nearest_loss_ns=1000.*max(times[jt][0]-.1,times[jt][1]-50.),
                residual_best=jw,overlap_best=jp,nearest=jt,
                source=sha256(SOURCE.read_bytes()).hexdigest(),
                inputs=sha256(delimiters(g,step)).hexdigest(),time_bins=digest)


def pick(g,s):
    return [
       ("fitted",CONFIG),
       ("prior_nominal_try",(1500,453,2550,8250)),
       ("475_loaded",(1470,475,2550,6980)),
       ("487_loaded",(1470,487,2550,7150)),
       ("residual_best",g[int(s["residual_best"])]),
       ("overlap_best",g[int(s["overlap_best"])]),
       ("nearest",g[int(s["nearest"])]),
    ]


def deck(parts,tick):
    # Use the original deck generator with explicit per-part tolerance.
    # Only two independent trajectories are needed to disqualify a set.
    # Include the preceding source transition and its nonlinear clamp.
    lines=[]
    old=handoff.PRECISION
    try:
        handoff.PRECISION=old+(parts,)
        for case,vertex in ((41,(-1,-1,1,-1)),(51,(1,1,1,1))):
            job=("full",vertex,5.1,19600.,52.54,-1,1.,50.,2.,.0125,.05)
            source,cases=run_monitor.make(job,parts)
            require(cases[case]==(True,-1 if case==41 else 1,1. if case==41 else .4,
                     1300,3.001 if case==41 else 5.1,2800),"case key")
            all_lines=source.splitlines()
            if not lines:lines.extend(all_lines[:3])
            selected=[z for z in all_lines
                       if re.search(rf"{case}$",z.split()[2 if z.startswith(".meas") else 0])]
            require(selected[0].startswith("Vraw") and
                    sum(z.startswith("R") for z in selected)==8,"signed circuit")
            lines.extend(selected)
    finally:
        handoff.PRECISION=old
    lines.extend([f".tran {tick}n 160u 0 {tick}n",".end",""])
    return "\n".join(lines)


def run(text):
    with TemporaryDirectory() as root:
        Path(root,"cross.cir").write_text(text)
        p=subprocess.run([os.environ.get("NGSPICE","ngspice"),"-n","-b","cross.cir"],
             cwd=root,text=True,capture_output=True,timeout=60,check=True)
    m={k:float(v)*1.e6 for k,v in re.findall(
           r"^(stop41|release41|rl51)\s*=\s*([0-9.eE+\-]+)",p.stdout,re.M)}
    require(len(m)==3,"loss or overlap measurement")
    return (m["stop41"]-m["release41"])*1000.,m["rl51"]-85.


def compare(chosen,x):
    points=[p for label,p in chosen]
    trials=[]
    for tick in (20.,2.5):
        for (label,parts),(pulse,wait) in zip(chosen,solve(points,tick*.001),strict=True):
            text=deck(parts,tick)
            time,end=run(text)
            # The low 1.60 V bias in the screen tests weak sensor
            # operation. Repeat the same forced loss at the qualified
            # 3.11605 V logic floor with every other stimulus fixed.
            active,count=re.subn(r"^(Vref(?:41|51) ref[0-9]+ pu[0-9]+ )1\.6$",
                                 r"\g<1>3.11605",text,flags=re.M)
            require(count==2,"input supply")
            act_time,act_end=run(active)
            trials.append(dict(selection=label,**dict(zip(FIELDS,parts)),tick_ns=tick,
                   overlap_ns=pulse*1.e3,RUN300_us=wait,spice_overlap_ns=time,spice_RUN300_us=end,
                   delta_overlap_ns=time-1.e3*pulse,delta_RUN300_ns=(end-wait)*1.e3,
                   active_overlap_ns=act_time,active_RUN300_us=act_end,
                   deck=sha256(text.encode()).hexdigest(),active_deck=sha256(active.encode()).hexdigest()))
            require(max(abs(time-1.e3*pulse),abs(end-wait)*1.e3)<2.,
                    ("dynamic cross-check",label,time,pulse,end,wait))
    rows=[]
    for label,parts in chosen:
        a,b,c,r=parts
        i,u,en,g,h,r1,r2,v,vi=static(a,b,c,x)
        rmax=r*HI
        # Independently compare the old all-activity bound under every
        # resistor sign, including the explicit 1.65 V EN requirement.
        old=handoff.PRECISION
        try:
            handoff.PRECISION=old+(parts,)
            exact=[handoff.evaluate(parts,w,s) for w,s in
             product(run_monitor.VERTICES,(-1,1))]
        finally:
            handoff.PRECISION=old
        hold=(r1-r)*(2.5*g+11.e-6)*HI*1.e3/(1.+rmax*g)
        coupled=(r2-r)*((2.5+x[1])*h+11.e-6)*HI*1.e3/(1.+rmax*h)
        require(abs(min(d["retained_spare_mV"] for d in exact)-hold)<1.e-8 and
                abs(min(d["EN_active_V"] for d in exact)-en)<1.e-10,"precision vertices")
        tst=[z for z in trials if z["selection"]==label]
        rows.append(dict(selection=label,**dict(zip(FIELDS,parts)),
           load_3V001_uA=i,load_3V340_uA=u,loaded_spare_uA=800.-u,
           EN_V=en,EN_spare_mV=(en-1.65)*1000.,raw_orphan_V=v,
           Q153_uS=h*1.e6,static_ceiling_ohm=r1,return_ceiling_ohm=r2,
           hold_mV=hold,second500_mV=coupled,
           overlap_spare_ns=100.-max(z["spice_overlap_ns"] for z in tst),
           RUN300_spare_us=50.-max(z["spice_RUN300_us"] for z in tst),
           active_overlap_spare_ns=100.-max(z["active_overlap_ns"] for z in tst),
           active_RUN300_spare_us=50.-max(z["active_RUN300_us"] for z in tst)))
    return rows,trials


def verify(full=False,write=False):
    x=fixture()
    g,counts=candidates(x)
    if full or write:
        grid=[ranking(g,counts,h) for h in (.020,.010)]
        table(GRID,grid,write)
    proof=HERE/(GRID+"-HOLD.csv")
    require(sha256(proof.read_bytes()).hexdigest()==
            "d9823cdaeee204bb4667ae502e8589a2a44f272e095eecdf3c9b9e5eddf1e3b5",
            "unverified E96 timing receipt")
    grid=read(GRID)
    require(len(grid)==2,"two E96 time grids")
    for s,h in zip(grid,(.020,.010),strict=True):
        require(all(int(s[k])==v for k,v in counts.items()) and
             len(g)==int(s["survivors"]) and float(s["step_ns"])==h*1000. and
             sha256(SOURCE.read_bytes()).hexdigest()==s["source"] and
             sha256(delimiters(g,h)).hexdigest()==s["inputs"],"E96 input digest")
        require(int(s["both"])==0 and float(s["minimum_overlap_ns"])>100. and
                float(s["minimum_wait_us"])>50.,"renew candidate review")
    witness=pick(g,grid[-1])
    require(witness==pick(g,grid[0]),"refinement changed boundary cases")
    rows,tests=compare(witness,x)
    table(CROSS,tests,write)
    table(SELECTION,rows,write)
    require(rows[0]["loaded_spare_uA"]<0. and rows[0]["load_3V001_uA"]<800. and
              min(rows[0][k] for k in ("overlap_spare_ns","RUN300_spare_us",
                      "active_overlap_spare_ns","active_RUN300_spare_us"))>0. and
              all(min(z[k] for k in ("active_overlap_spare_ns","active_RUN300_spare_us"))<0.
                      for z in rows[1:]) and
              all(min(z[k] for k in ("loaded_spare_uA","EN_spare_mV","hold_mV",
                  "second500_mV","overlap_spare_ns","RUN300_spare_us"))<0. for z in rows),
             "qualify actual loaded voltage separately")
    print("E96 DC survivors",len(g),"joint timing survivors",grid[-1]["both"],
        "minimum overlap ns at <50us",grid[-1]["minimum_overlap_ns"],
        "earliest RUN300 us at <100ns",grid[-1]["minimum_wait_us"])
    print("Disposition unchanged. Verify loaded U154 at 3.34 V in hardware. HOLD.")


if __name__=="__main__":
    a=ArgumentParser(description=__doc__)
    a.add_argument("--full",action="store_true",help="recompute both full dynamic grids")
    a.add_argument("--write",action="store_true",help="reissue candidate comparison only")
    opts=a.parse_args()
    verify(opts.full,opts.write)
