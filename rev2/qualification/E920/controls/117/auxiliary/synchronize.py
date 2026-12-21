"""Challenge external and internal timing with the same U151 model and copper."""
from argparse import ArgumentParser
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory
from subprocess import run
from spread import pulsed
from pickup import command,run_step,run_ac
from crossed import batches
from limits import PROTECTION_A, LINK_MIN, LINK_MAX
from report import HERE,require,table

NOM=50000./80.6
NUMERIC=(560.,NOM,690.)
# The 700+ kHz and alternate coils are design controls only. Keep the small
# coil AC checks since changing RT in isolation violates the ripple guidance.
COILS=(2.112,2.496,3.008,3.584,4.352)
CANDIDATES=(900.,950.,1000.,1050.,1100.,1150.,1200.,1300.,1400.)
KEYS=("low_mV","high_mV","unity_recovery_mV","U202_hold_mV","steady_ripple_mV")


def source():
    text=pulsed()
    pivot='double relative=1.+amplitude*modulation;'
    require(text.count(pivot)==1,"transfer clock source")
    return text.replace(pivot,'''double relative=1.+amplitude*modulation;
        // Do not reset any plant or controller state across a change.
        if(name[0]=='J')relative=1.+.02*modulation;
        if(name[0]=='T'){
            int test=name[3]-'0';
            bool fallen=t>=first && t<first+30.;
            double target=test%2==0?490.:775.;
            if(test<=1)relative=fallen?target/hz:1.;
            // Delay one trigger at the transfer edge. This is an
            // injected fault. TI does not publish its lock algorithm.
            if(test>=2 && test<=5){
                int skipped=(test<=3)?1:2;
                bool lost=t+1000./hz>first && t<=first;
                relative=lost?1./(1.+skipped):(fallen?target/hz:1.);
            }
        }''')


def trials():
    def sample(group,f,scale,n,sign,esr,tag="N",L=4.352,temp=-40,
               shape='sheet',phase=.5,extra=0.,mode=0):
        opts=command(temp,sign,f=f,r=LINK_MIN if temp<0 else LINK_MAX,esr=esr,esl=.00025,p=phase,
                     bank=8.,coil=L,cf=323.4,added_A=PROTECTION_A+extra)
        params=(opts,shape,2. if shape=='sheet' else .20,.542 if temp<0 else 1.,
                          .00025*sign,.04,"mesh")
        return (group,f,scale,mode,L),(tag+chr(65+n)+scale+str(mode),params)

    for f,scale,n,sign,esr,L,q in product(NUMERIC,"FS",range(12),(-1,1),(.001,.01),(4.352,8.16),"NJ"):
        yield sample("locked" if q=="N" else "double",f,scale,n,sign,esr,q,L)
    for f,scale,n,sign,phase,temp in product(NUMERIC,"FS",(1,7,8,9),(-1,1),(.05,.55),(-40,125)):
        yield sample("separate",f,scale,n,sign,.001 if sign<0 else .01,
               temp=temp,shape="line",phase=phase,extra=.001)
    for f,scale,mode,sg,phase,esr in product(NUMERIC,"FS",range(6),(-1,1),(.05,.55),(.001,.01)):
        yield sample("lost",f,scale,0,sg,esr,"T",phase=phase,mode=mode)
    for f,L,n,sg,esr in product(CANDIDATES,COILS,(2,4,6,7,8,9,11),(-1,1),(.001,.01)):
        yield sample("raised",f,"F",n,sg,esr,"W",L)


def run_clock(exe,jobs,write):
    jobspec=[]
    labels=[]
    for i,(key,(tag,params)) in enumerate(trials()):
        labels.append(key)
        jobspec.append((tag+"_"+str(i),key[0],params))
    lookup={n:(g,p) for n,g,p in jobspec}
    groups=defaultdict(list)
    with ProcessPoolExecutor(jobs) as pool:
        flat=[r for block in pool.map(run_step,((exe,b) for b in batches(jobspec,16))) for r in block]
    for key,row,(tag,_,_) in zip(labels,flat,jobspec,strict=True):
        require(row["id"]==tag,"clock replay index")
        groups[key].append(row)
    rows=[]
    corners={}
    for (name,f,scale,idx,L),cases in groups.items():
        digest=sha256()
        for r in cases:
            digest.update((",".join(format(v,".10g") if isinstance(v,float) else str(v)
                                     for v in r.values())+"\n").encode())
        summary=dict(profile=name,center_kHz=f,slope="scaled" if scale=="S" else "fixed",
                   fault=idx,L_uH=L,cases=len(cases),failures=sum(not c["all_pads"] for c in cases),
                   min_kHz=min(c["minimum_clock_kHz"] for c in cases),
                   max_kHz=max(c["maximum_clock_kHz"] for c in cases),
                   hash=digest.hexdigest())
        for col in KEYS:
            c=min(cases,key=lambda r:r[col])
            summary[col],summary[col+"_id"]=c[col],c["id"]
            key=name,col
            if key not in corners or c[col]<corners[key][col]:
                corners[key]=c
        rows.append(summary)
    refined=[]
    for (name,col),r in corners.items():
        tag=r["id"]
        group,(opts,*params)=lookup[tag]
        finer=run_step((exe,[(tag,group,(dict(opts,dt=.0025),*params))]))[0]
        refined.append(dict(injection=name,metric=col,coarse=r[col],refined=finer[col],
                        change=finer[col]-r[col],**finer))
    table("sync-response",rows,write)
    table("sync-refined",refined,write)
    for group in ("locked","double","separate","lost","raised"):
        selection=[r for r in rows if r["profile"]==group]
        print(group,sum(c["cases"] for c in selection),sum(c["failures"] for c in selection),
                 *(round(min(r[k] for r in selection),5) for k in KEYS))
    required=("locked","separate")
    require(all(not c["failures"] for c in rows if c["profile"] in required) and
            all(r["all_pads"] for r in refined if r["injection"] in required),"external locked margin")
    require(any(c["failures"] for c in rows if c["profile"]=="lost"),"missing trigger control")
    return rows


def alternatives(rows,write):
    out=[]
    for f,lo in product(CANDIDATES,COILS):
        sample=next(d for d in rows if d["profile"]=="raised" and d["center_kHz"]==f and d["L_uH"]==lo)
        ac=[]
        for t,sign,v,l,bank in product((-40,125),(-1,1),(4.55,5.1),(lo,lo*1.875),(8.,34.476)):
            opt=command(t,sign,f=f*.95,r=LINK_MAX,esr=.001,esl=.00025,p=.5,bank=bank,
                        coil=l,v=v,cf=336.6)
            ac.append(run_ac("hf","hf",(opt,"sheet",2.,1.,.00025*sign,.04,"mesh")))
        I=.6586+PROTECTION_A
        up=5.-3.3547-(.093+.023)*I
        dn=3.3547+(.061+.023)*I
        # Force this center as the low test. Compute the corresponding
        # nominal and high RT corners against ±17.5%, ±3.5% and ±5% spread.
        nom=f*1.035/.825
        high=nom*1.175*1.05/.965
        ripple=up*dn/(up+dn)*1e6/((lo/.64)*nom)
        hot=4.55-3.3547-(2*.093+.0410935)*I
        dn=3.3547+(2*.061+.0410935)*I
        duty=dn/(hot+dn)
        di=hot*duty*1000./(lo*high)
        irms=I*I+di*di/12.
        loss=irms*(.0410935+2*(duty*.093+(1.-duty)*.061)) + (.5*4.55*(I+.5*di)*40+100.)*high*1e-6
        out.append(dict(low_center_kHz=f,L_min_uH=lo,L_nom_uH=lo/.64,nom_kHz=nom,
                   RT_ideal_k=15770./nom,high_kHz=high,ceiling2200_kHz=2200-high,
                   nominal_ripple_mA=ripple,excess250_mA=ripple-250.,
                   high_edge40ns100nJ_W=loss,eta_pct=100*3.3547*I/(3.3547*I+loss),
                   hot_off_margin_ns=(1.-duty)*1e6/high-100.,
                   directed_switch=sample["cases"],switch_miss=sample["failures"],
                   ac_count=len(ac),ac_miss=sum(not c["all_pads"] for c in ac),
                   gain_dB=min(float(c["gain_margin_dB"] or -1.) for c in ac),
                   phase_deg=min(float(c["phase_margin_deg"] or -1.) for c in ac)))
    table("sync-coil",out,write)
    require(all(c["ac_miss"] or c["switch_miss"] or c["excess250_mA"]<0.
                or c["ceiling2200_kHz"]<0. for c in out),"investigate new passive solution")


if __name__=="__main__":
    cli=ArgumentParser(description=__doc__)
    cli.add_argument("--jobs",type=int,choices=range(1,6),default=2)
    cli.add_argument("--write",action="store_true")
    args=cli.parse_args()
    with TemporaryDirectory() as folder:
        exe=Path(folder)/"synchronize"
        src=exe.with_suffix(".cpp")
        src.write_text(source())
        run(["g++","-std=c++17","-O3","-ffp-contract=off",src,"-o",exe],check=True)
        results=run_clock(exe,args.jobs,args.write)
        alternatives(results,args.write)
