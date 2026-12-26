"""Joint U801 loss and host release. Preserve the measured eight-branch network."""
import argparse, csv, subprocess, tempfile
from collections import defaultdict
from pathlib import Path
from hashlib import sha256
import native_tracking as nt
from check import require

HERE=Path(__file__).resolve().parent
HEAD=("id offset_us taper_us dt_us cap_uF card_A slew_mV_us conducting_A ref_us family "
      "ppmK dT_K life_ppm R816min_ohm gain beta pole_us V3min V3max pre_gap_V open_gap_V "
      "Jopen_V crossing_us V3trip Jtrip V3filtered gap_trip_V OD800_mV to300_ns to298_ns "
      "spare300_mV spare2700_mV").split()
PROFILES={"V11920","V11960","V11965","V12009"}
# -55 and +75 exercise steady high and low host demand. The middle 25
# origins match the programmable four-current qualification sweep.
OFFSETS=(-55,-15,-10,-7,-5,-4,-3,-2,-1.5,-1,-.75,-.5,-.25,-.1,0,.1,.25,.5,
         .75,1,1.5,2,4,8,15,25,75)
TAPERS=(0.,.02,.1)
DENSE=tuple(n/40 for n in range(-130,131))

def source(fine=False):
    body=nt.cpp()
    require(body.count('if(t>=first-25.){')==1,'instrumentation anchor')
    body=body[:body.index("if(t>=first-25.){")]
    body="#include <vector>\n"+body.replace("struct Model{","struct Model{\n    Vec imposed={};")
    body=body.replace("    void run(ostream &out,ostream &waves){",
              (HERE/"socket_boundary.inc").read_text()+"\n    void run(ostream &out){")
    target="for(int j=0;j<n;++j)for(int k=0;k<n;++k)z.i[j]+=inv[j][k]*w[k];"
    require(body.count(target)==1,"injected KVL")
    body=body.replace(target,target+"\n        for(int j=0;j<n;++j)z.i[j]+=imposed[j];")
    # Fork at a regulator cycle boundary before the first possible opening.
    # Each copy preserves the entire state including compensator, filters
    # and switching phase. Hold the socket load through the host-only edge.
    body=body.replace("const double until=first+(pulses-1)*interval+hold+300.;",r"""
        if(n!=8 || abs(base[4]+delta[4]-.18367)>1e-8 || pulses!=1 || hold!=1000.)
            throw runtime_error("fixture branch");
        advance_to_cut(out,x,first,t,x.v[3],x.v[3],true,0.,0.);
    }
    void advance_to_cut(ostream &out, State x,double first,double t,double fa,double sl,
                        bool initial,double offset,double taper){
        const double interval=hold+45.;
        const double cutTime=first+hold+offset;
        const double until=initial ? first+hold-62. : cutTime+taper+38.;
        const double end4=taper;
        bool opened=false,disconnected=false;
        double initial_gap=0.,prevgap=0.,before_A=0.;
        vector<Reading> samples;
        int limits=0,shorts=0;
        if(!initial){
            base[4]+=.18;
            delta[4]=0.;
        }
        """)
    body=body.replace("double h=min(dt,stop-t);", r"""
                if(!initial && !disconnected){
                    if(t<cutTime-1.e-9)stop=min(stop,cutTime);
                    else {
                        if(!opened) {
                            initial_gap=prevgap;
                            before_A=x.i[4];
                            isolate(taper>0.?-before_A/taper:0.);
                            opened=true;
                        }
                        if(t<cutTime+taper-1.e-9)stop=min(stop,cutTime+taper);
                        else{
                            if(taper>0. && abs(x.i[4])>1.e-6)
                                throw runtime_error("cut endpoint");
                            disconnected=true;
                            x.i[4]=0.;
                            imposed.fill(0.);
                        }
                    }
                }
                double h=min(dt,stop-t);""")
    body+=r"""
                if(!isfinite(next.i[0]) || abs(next.i[0])>30)
                    throw runtime_error("unstable integration "+name);
                fa=lp(fa,startv.u[3],endv.u[3],h/3.60);
                sl=lp(sl,startv.u[3],endv.u[3],h/4.25);
                prevgap=endv.u[3]-endv.u[4];
                t+=h;
                if(!initial && t>=cutTime-12.)
                    samples.push_back({t-cutTime,endv.u[3],endv.u[4],fa,sl});
                x=next;
            }
            t=origin+period;
        }
        if(limits || shorts)throw runtime_error("duty or current clamp");
        if(initial){
            for(double off:vector<double>{OFFSETS})
                for(double dur:vector<double>{TAPERS}) {
                    Model b=*this;
                    b.advance_to_cut(out,x,first,t,fa,sl,false,off,dur);
                }
        }else{
            if(!disconnected || before_A<=0.)throw runtime_error("incomplete edge");
            evaluate(out,samples,offset,taper,before_A,end4,initial_gap);
        }
    }
};
int main(int argc,char** argv) {
    if(argc!=3)return 2;
    ifstream in(argv[1]);ofstream out(argv[2]);
    if(!in || !out)return 3;
    out<<setprecision(13);
    for(;;){
        Model m;
        if(!m.read(in))break;
        try{m.run(out);}
        catch(const exception &e){cerr<<m.name<<" "<<e.what()<<'\n';return 4;}
    }
    return in.eof() && out?0:5;
}
"""
    if fine:
        # Additional resolution around the coincident host step. Re-use
        # the same eight-port projection, transfer and voltage markers.
        a="for(double current:{.088,.18367,.244,.248})"
        b="for(int p:{0,1})for(auto &m:parts){"
        require(body.count(a)==body.count(b)==1,"pressure loops")
        body=body.replace(a,"for(double current:{.248})").replace(
            b,'for(int p:{1})for(auto &m:parts){if((string(m.family)!="A10" && '
              'string(m.family)!="A05") || m.age!=4500 || m.cost!=125)continue;')
    for key,values in (("OFFSETS",DENSE if fine else OFFSETS),
                       ("TAPERS",(0.,.1) if fine else TAPERS)):
        body=body.replace("{"+key+"}","{"+",".join(map(str,values))+"}")
    return body

def stimuli():
    seen=set()
    for row,txt in nt.grid(True):
        name=row["id"]
        if name not in PROFILES:continue
        seen.add(name)
        line=txt.split()
        require(line[0]==name and line[1:4]==["0","0","1"] and float(line[15])==.1 and
                float(line[25])==1000. and float(line[32])==8 and abs(float(line[45])-.23)<1e-8 and
                abs(float(line[46])-.22793)<1e-8,"loaded profile")
        def generate(tag,cap,amp,tr,dt):
            items=line.copy()
            items[0]=name+"_"+tag
            items[15]=str(tr)
            items[17]=str(dt)
            items[32]=str(cap)
            for i in (45,46):items[i]=str(float(line[i])*amp)
            return " ".join(items)
        yield generate("base",8.,1.,.10,.01)
        yield generate("fine",8.,1.,.10,.005)
        for cap in (8.,8.16):
            for amp in (.99,1.01):
                for tr in (.09,.11):
                    yield generate("c%d-a%d-t%d"%(cap*1000,round(amp*100),tr*100),cap,amp,tr,.01)
    require(seen==PROFILES,"profile set")

def decode(path):
    """Retain actual worst rows. Time and voltage extrema can lie on different traces."""
    with path.open() as f:
        return reduce_traces(csv.DictReader(f,fieldnames=HEAD))


def reduce_traces(data):
    totals=defaultdict(int)
    worst={}
    seen=set()
    convergence={}
    for r in data:
        names,tag=r["id"].split("_")
        t,wd,current,dt,RC=[float(r[k]) for k in
            ("offset_us","taper_us","card_A","dt_us","ref_us")]
        require(names in PROFILES and t in OFFSETS and wd in TAPERS and
                current in (.088,.18367,.244,.248) and RC in (3.6,4.25)
                and float(r["pre_gap_V"])<=.050 and float(r["crossing_us"])>wd
                and 3.11605<=float(r["V3min"])<=float(r["V3max"])<=3.46
                and float(r["spare2700_mV"])>0 and float(r["OD800_mV"])>=5,r)
        pulse="high" if t==-55 else "low" if t==75 else "stepped"
        key=r["family"],r["dT_K"],r["life_ppm"],r["card_A"],pulse
        trial=(key,names,t,wd,RC)
        require((trial,tag) not in seen,"duplicate pressure row")
        seen.add((trial,tag))
        totals[key]+=1
        if tag in ("base","fine"):
            require((tag,dt) in (("base",.01),("fine",.005)),"integration step")
            value=float(r["spare300_mV"])
            if tag=="base":convergence[trial]=value
            else:
                diff=abs(convergence.pop(trial)-value)
                ck=(key,"step_delta")
                worst[ck]=max(worst.get(ck,0.),diff)
        for field in ("spare300_mV","to298_ns","spare2700_mV","crossing_us"):
            if (key,field) not in worst or float(worst[key,field][field])>float(r[field]):
                worst[key,field]=r
    require(not convergence and len(totals)==120 and len(seen)==259200,"joint coverage")
    rows=[]
    for key,count in sorted(totals.items()):
        r=worst[key,"spare300_mV"]
        t=worst[key,"to298_ns"]
        rows.append(dict(group=key[-1],cases=count,**r,
            earliest298_ns=t["to298_ns"],earliest_profile=t["id"],
            earliest_offset_us=t["offset_us"],earliest_taper_us=t["taper_us"],
            earliest_ref_us=t["ref_us"],min_2700_mV=worst[key,"spare2700_mV"]["spare2700_mV"],
            first_crossing_us=worst[key,"crossing_us"]["crossing_us"],
            max_dt_change_mV=worst[key,"step_delta"]))
    return rows


def verify(rows):
    families=defaultdict(list)
    require(len(rows)==120 and sum(int(r["cases"]) for r in rows)==259200,"boundary coverage")
    for r in rows:
        require(int(r["cases"])==(6000 if r['group']=='stepped' else 240)
                and float(r["first_crossing_us"])>.1 and float(r["min_2700_mV"])>0,r)
        families[(r["family"],r["dT_K"],r["life_ppm"])].append(r)
    require(len(families)==10,"R816/R817 sensitivity families")
    for (name,temp,life),subset in sorted(families.items()):
        require(len(subset)==12,"loaded card coverage")
        minimum=lambda k:min(float(r[k]) for r in subset)
        spare=minimum("spare300_mV")
        time=minimum("earliest298_ns")
        delta=max(float(r["max_dt_change_mV"]) for r in subset)
        print(name,temp,life,"300 mV spare",spare,"mV, first 298 mV",time,
              "ns, step change",delta,"mV")
        if name in ("254","TNPW"):
            require(spare<0 and time<800,"missing branch opening failures")
        else:
            require(spare>2+delta and time>800 and delta<.01,"combined detector pressure")


def dense(lines):
    for line in lines:
        fields=line.split()
        if fields[0].endswith("_c8000-a101-t9"):
            fields[17]=".005"
            yield " ".join(fields)


def refine(path):
    # Pin separate time and voltage extrema by transfer and taper.
    from itertools import product
    data=defaultdict(dict)
    with path.open() as f:
        for row in csv.DictReader(f,fieldnames=HEAD):
            name=row["id"].split("_")[0]
            family=row["family"]
            t=float(row["offset_us"])
            k=(name,family,float(row["taper_us"]))
            require(t in DENSE and t not in data[k] and row["life_ppm"]=="4500" and
                    row["dT_K"]=="125" and float(row["card_A"])==.248 and
                    float(row["dt_us"])==.005 and float(row["ref_us"])==4.25 and
                    float(row["pre_gap_V"])<=.050 and float(row["crossing_us"])>.1 and
                    3.11605<=float(row["V3min"])<=float(row["V3max"])<=3.46 and
                    float(row["spare2700_mV"])>0 and float(row["OD800_mV"])>=5,row)
            data[k][t]=row
    require(set(data)==set(product(PROFILES,("A05","A10"),(0.,.1))),"dense coverage")
    rows=[]
    for key,sweep in sorted(data.items()):
        require(set(sweep)==set(DENSE),"25 ns spacing")
        v=min(sweep.values(),key=lambda r:float(r["spare300_mV"]))
        t=min(sweep.values(),key=lambda r:float(r["to298_ns"]))
        rows.append(dict(cases=len(sweep),**v,earliest298_ns=t["to298_ns"],
                         earliest_offset_us=t["offset_us"]))
    return rows


def main():
    from check import save
    ap=argparse.ArgumentParser(description=__doc__)
    group=ap.add_mutually_exclusive_group()
    group.add_argument("--write",action="store_true")
    group.add_argument("--quick",action="store_true")
    args=ap.parse_args()
    lines=list(stimuli())
    objects=[("socket_boundary.py",Path(__file__).read_bytes())]
    for stem,drive,fine in (("socket-boundary",lines,False),("socket-fine",list(dense(lines)),True)):
        cpp=source(fine).encode()
        tests=("\n".join(drive)+"\n").encode()
        path=HERE/(stem+"-HOLD.csv")
        if args.quick:
            with path.open() as f:
                rows=list(csv.DictReader(f))
        else:
            with tempfile.TemporaryDirectory() as d:
                root=Path(d)
                (root/"fixture.cpp").write_bytes(cpp)
                (root/"drive").write_bytes(tests)
                subprocess.run(["g++","-O3","-std=c++17","-ffp-contract=off",
                                "fixture.cpp","-o","socket"],check=True,cwd=root)
                subprocess.run(["./socket","drive","outputs"],check=True,cwd=root)
                rows=(refine if fine else decode)(root/"outputs")
            save(stem,rows,args.write)
        if fine:
            require(len(rows)==16 and sum(int(r["cases"]) for r in rows)==4176 and
                    all(float(r["spare300_mV"])>2.01 and float(r["earliest298_ns"])>800
                        for r in rows),"refined offsets")
        else:
            verify(rows)
        objects.extend([(stem+".cpp",cpp),(stem+" profiles",tests),(path.name,path.read_bytes())])
    save("socket-sources",[dict(input=k,sha256=sha256(v).hexdigest()) for k,v in objects],args.write)


if __name__=="__main__":
    main()
