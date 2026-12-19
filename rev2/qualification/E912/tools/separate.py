"""Challenge U121 with spatially separate C401, C1401, C1402 and C1408.

A shared path contributes R*sum(I) + L*d(sum(I))/dt to each descendant.
Conserve all nodal charge using each updated branch current exactly twice.
"""
import os
import subprocess
from collections import Counter
from functools import lru_cache
from itertools import product
import numpy as np
import isolation as iso
from isolation import sets,parts,work,HOME,read,require,run,pack,table,ThreadPoolExecutor
from power import retrofit
from remote_caps import matrices,corners

require([round(parts[r],14) for r in ("C401","C1401","C1402","C1408")]==[10e-6,22e-6,10e-6,10e-6],"branch allocation")
parts["distributed"]=True
source=iso.source.with_name("remote.cpp")
source.write_bytes(iso.source.read_bytes())
retrofit(source,"    long clipped=0;",r'''    long clipped=0;
    double gi[4]={},gv[4]={};
    const bool old=knob("REMOTE_OLD",0)>0;
    const double direct=old?excitation/3:excitation/2;
    const double capbranch[4]={gps_cap,old?direct:knob("LOCAL_UF",gps_cap*2.2e6)*1.e-6,direct,direct};
    double gm[4][4],lm[4][4];
    for(int i=0;i<4;i++)for(int j=0;j<4;j++){
        auto id=std::to_string(i)+std::to_string(j);
        gm[i][j]=std::stod(std::getenv(("G"+id).c_str()));
        lm[i][j]=std::stod(std::getenv(("M"+id).c_str()));
    }''')
retrofit(source,"""        double igps=(out-gps)/r_gps;
        gps+=dt*igps/gps_cap;""",r"""        double gn[4]={};
        for(int i=0;i<4;i++)
            for(int j=0;j<4;j++)gn[i]+=gm[i][j]*(out-gv[j])+lm[i][j]*gi[j];
        for(int i=0;i<4;i++){gi[i]=gn[i]; gv[i]+=dt*gn[i]/capbranch[i];}
        double igps=gn[0];""")
retrofit(source,"""        double iaux=0;
        if (excitation>0) { iaux=(out-aux)/r_aux; aux+=dt*iaux/excitation; }""","""        double iaux=gn[1]+gn[2]+gn[3];""")
iso.exe=source.with_suffix("")
subprocess.run(["g++","-O3","-std=c++17",source,"-o",iso.exe],check=True)
data=read(HOME/"checks/power/remote.csv")
from controls import switch_layout
from results import sha
control_file=HOME/"tools/remote-control.csv"
require(sha(control_file)=="aee75d214edf163641c4af24e70b67a3d53999da91dcc66d36ba3036a9998bdb","historical matrix")
control=read(control_file)
pilot=HOME/"tools/zero-link.csv"
require(sha(pilot)=="18ab10f42fc59440d1548225aca2fbf7382f4a9eebf448e21485d61774a05243","zero link matrix")
zero_paths=read(pilot)
catalog={r[0]:r for r in corners()}
jobs=read(HOME/"tools/critical.csv")


@lru_cache(None)
def model(key,h,old=False,ohm=None,nH=None,zero=False,damper=None):
    r,l=matrices(control if old else zero_paths if zero else data,catalog[key],old,zero,damper)
    if ohm is not None:
        require(not old and nH>0 and ohm>0 and not any(r[1,[0,2,3]]),"local only")
        r[1,1],l[1,1]=ohm/1000,nH
    # nanohenry / nanosecond = ohm. Backward Euler in series L,
    # explicit capacitor state as in the earlier integrator.
    m=np.linalg.inv(r+l/h)
    a=m@(l/h)
    require(np.allclose(m@r+a,np.eye(4),atol=1e-12,rtol=0.),"RL inverse")
    return {f"{prefix}{i}{j}":str(float(arr[i,j])) for prefix,arr in (("G",m),("M",a))
            for i,j in product(range(4),repeat=2)}


def trial(args):
    key,row,h,shift,old,cap,ar,az,*settings=args
    zero,damper=settings or (False,None)
    s,i,k=row["suite"],int(row["line"]),row["corner"]
    issue=sets[s][i-2]
    c=float(issue["C_fraction"])
    cf=.2 if c<=.35 else 1.56 if c>=1.1 else .60
    dt=h or float(issue["dt_ns"])
    env=dict(model(key,dt,old,ar,az,zero,damper),REMOTE_OLD=str(int(old)))
    if cap is not None:env["LOCAL_UF"]=str(cap)
    x=run(("separate",s,i,k,cf,dt,shift,25,1,.96,.0052,100,0.),env)
    ok=(x["pass"] and x["floor_guard_mV"]>=0 and x["high_guard_mV"]>=0 and
        x["ripple_mV"]>=13 and x["short_ns"]>=1001+2*dt)
    link=catalog[key][3] if old or zero else damper if damper is not None else 18.+catalog[key][3]
    return dict(layout="remote" if old else "zero" if zero else "local",path=key,R128_mOhm=link,C1401_uF=cap if cap is not None else c*(10 if old else 22),
                override_mOhm=ar,override_nH=az,passage=ok,**x)


def challenges():
    for line in (230,231):
        row=dict(suite="timing",line=line,corner="fast")
        for key,dt,shift in product(catalog,(5.,2.5,1.25,.625,.3125),(0,250,1250,1750,2000)):
            yield key,row,dt,shift,False,None,None,None
        for cap,(r,l),key,dt in product((7.7,8.8,10.,12.32,16.5,22.,28.,34.32),
            ((2,1),(4,2),(5,3),(10,4),(12,5),(20,6),(25,7),(30,3),(40,2)),
            ("highQ","highL","typ","hot"),(5.,2.5,1.25)):
            yield key,row,dt,0,False,cap,r,l
        for cap,dt in product((4.4,5.5), (5.,2.5,1.25)):
            yield "highQ",row,dt,0,False,cap,5,3


def link_checks(zero):
    # Include the 102-case exploratory sweep in original order. The last
    # group intentionally repeats eight combinations of the first group.
    rows=[dict(suite="timing",line=i,corner="fast") for i in (230,231)]
    for row,(r,l),dt in product(rows,((2,1),(4,2),(5,3),(10,4),(12,5),(20,6),(25,7),(30,3),(40,2)),(5.,2.5,1.25)):
        yield "highQ",row,dt,0.,False,7.7,r,l,zero,None
    for row,z,k,dt in product(rows,(7.7,8.8,9.504,10.,12.32,16.5),(.5,1.),(5.,2.5)):
        yield "highQ",row,dt,0.,False,z,4*k,2*k,zero,None
    for row,z,dt in product(rows,(4.4,5.5),(5.,2.5,1.25)):
        yield "highQ",row,dt,0.,False,z,5,3,zero,None


def damper_checks():
    for idx,m,dt,c,(r,l) in product((230,231),(18,19,20,21,22,23),(5.,2.5,1.25),(7.7,8.8,9.504),
                    ((2,1),(4,2),(5,3),(10,4),(12,5),(20,6),(25,7),(30,3),(40,2))):
        yield "highQ",dict(suite="timing",line=idx,corner="fast"),dt,0.,False,c,r,l,False,m


def summary(key,sel):
    print(key,len(sel),Counter(r["reason"] for r in sel if not r["passage"]),
          *[round(min(r[k] for r in sel),5) for k in ("floor_guard_mV","high_guard_mV","ripple_mV","short_ns")])


if __name__=="__main__":
    rows=[]
    with ThreadPoolExecutor(int(os.environ.get("JOBS",4))) as pool:
        for old in (True,False):
            switch_layout(parts,old)
            for key in catalog:
                sel=list(pool.map(trial,((key,t,0.,0,old,None,None,None) for t in jobs)))
                summary(("remote " if old else "local ")+key,sel)
                rows+=sel
        # Reproduce both previous layouts on their own ramp first.
        require(parts["R124"]==8450,"R124 model")
        chosen_data=data
        historical=HOME/"tools/tee-control.csv"
        require(sha(historical)=="2afd99b72e9bd3a7493b35f7fcbc1cde579b458cbb195e169f080f5bf3094565","previous tee")
        data=read(historical)
        model.cache_clear()
        parts["R124"]=8660
        past=list(pool.map(trial,link_checks(True)))
        damped=list(pool.map(trial,link_checks(False)))
        for t in damped:t["layout"]="8k66"
        parts["R124"]=8250
        second=list(pool.map(trial,link_checks(False)))
        for t in second:t["layout"]="8k25"
        data=chosen_data
        model.cache_clear()
        parts["R124"]=8450
        now=list(pool.map(trial,link_checks(False)))
        summary("zero pilot",past[:102])
        summary("damped",now[:102])
        challenge=list(pool.map(trial,damper_checks()))
        summary("R128",challenge)
        require(len(challenge)==972 and len(now)==len(past)==114,"additional challenges")
        require(sum(not t["passage"] for t in past[:102])==29 and
                abs(max(t["high_V"] for t in past[:102])-5.10467243373)<1.e-6,"zero pilot")
        extra=list(pool.map(trial,challenges()))
        summary("time and part",extra)
    file=work/"results/remote.csv"
    table(file,rows+extra+past+damped+second+now+challenge)
    pack(file,"checks/regulator/remote.csv.gz")
    before=rows[:1176]
    require(len(rows)==2352 and len(extra)==2140,"distributed coverage")
    require(sum(not r["passage"] for r in before)==6 and
            abs(max(r["high_V"] for r in before)-5.1494097289)<1.e-6,"distributed control")
    out=[r for r in extra if r["C1401_uF"]<7.7-1e-6]
    require(len(out)==12 and sum(not r["passage"] for r in past[102:])==12 and
            any(r["high_V"]>5.1 for r in past[102:]),"pilot under-capacitance")
    require(Counter((r["C1401_uF"],r["reason"]) for r in damped[102:] if not r["passage"])==
            {(4.4,"rail"):4,(5.5,"rail"):1} and max(r["high_V"] for r in damped[102:])>5.103,
            "damped under-capacitance controls")
    require(all(a["high_V"]==b["high_V"] for a,b in zip(out,now[102:],strict=True)),"repeat small capacitor")
    require(Counter((r["C1401_uF"],r["reason"]) for r in second[102:] if not r["passage"])==
            {(4.4,"rail"):6,(5.5,"rail"):4} and max(r["high_V"] for r in second[102:])>5.105,
            "prior 8.25 kOhm under-capacitance controls")
    require(Counter((r["C1401_uF"],r["reason"]) for r in out if not r["passage"])==
            {(4.4,"rail"):6,(5.5,"rail"):3} and max(r["high_V"] for r in out)>5.104,
            "selected under-capacitance controls")
    print("Under-capacitance high",max(r["high_V"] for r in out))
    bad=[r for r in rows[1176:]+extra+challenge+now if r["C1401_uF"]>=7.7-1e-6 and not r["passage"]]
    require(not bad,bad[:1])
