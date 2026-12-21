"""Independent timing drift, spread and cycle-to-cycle response experiments.

None of the injected modulation profiles is a measured LM63625 waveform.
A static tolerance crossing cannot approve a dynamic stability stress.
"""
import argparse
from itertools import product
from hashlib import sha256
from pathlib import Path
from collections import defaultdict
from tempfile import TemporaryDirectory
from concurrent.futures import ProcessPoolExecutor
import subprocess
from report import table,require
from limits import R175_K,FMIN,FMAX,FSW_KHZ,LINK_MIN,LINK_MAX,PROTECTION_A
from crossed import batches
from pickup import command,cpp,run_step,run_ac


def budget(write):
    installed=[]
    for rt,histories,span in product((14700.,24900.,25500.,27400.),(0,1,2,4,5,6,7),(65.,100.,125.)):
        # Yageo RT series rev 17. Each separate endurance, high-temp,
        # moisture, shock, humidity or solder trial allows .005R+.05 ohm.
        drift=.001+span*25.e-6+histories*(.005+.05/rt)+.05/rt
        installed.append(dict(R_ohm=rt,count=histories,span_K=span,drift_ppm=drift*1.e6,
                  min_ohm=rt*(1-drift),max_ohm=rt*(1+drift),
                  installed33_spare_ppm=(.033-drift)*1e6,installed35_spare_ppm=(.035-drift)*1e6))
    table("rt-life",installed,write)
    require(min(d["installed35_spare_ppm"] for d in installed if d["count"]<=6)>0 and
            min(d["installed33_spare_ppm"] for d in installed if d["count"]==6)<0 and
            min(d["installed35_spare_ppm"] for d in installed)<0,"RT exposure stack")
    rows=[]
    for r,err,center,depth in product((24.9,25.5,27.4),(.001,.004125,.033,.035),
             (0.,.10,.12,.175,.25),(0.,.01,.05)):
        nom=15770./r
        low=nom*(1-center)*(1-depth)/(1+err)
        high=nom*(1+center)*(1+depth)/(1-err)
        # 5 V nominal, 25 °C, one actual mean-current point.
        dc=.6586+PROTECTION_A
        up=5.-3.3547-(.093+.023)*dc
        dn=3.3547+(.061+.023)*dc
        ripple=up*dn/(up+dn)*1000/(6.8*nom)
        rows.append(dict(R175_k=r,installed_R_error=err,osc_center_fraction=center,spread_fraction=depth,
               nominal_kHz=nom,low_kHz=low,high_kHz=high,lower_kHz=low-FMIN,upper_kHz=FMAX-high,
               nominal_ripple_mA=ripple*1000,ten_percent_spare_mA=ripple*1000-250,
               overlap_with_U121_kHz=max(0.,min(high,560.)-max(low,440.)),
               instantaneous_band_ok=(low>=FMIN and high<=FMAX)))
    table("rt-spread",rows,write)
    fitted=[d for d in rows if d["R175_k"]==R175_K and d["installed_R_error"]==.035]
    challenged=[d for d in fitted if d["osc_center_fraction"]<=.12]
    require(all(d["instantaneous_band_ok"] and d["ten_percent_spare_mA"]>0. for d in challenged) and
            any(not d["instantaneous_band_ok"] for d in fitted if d["osc_center_fraction"]==.175 and
            d["spread_fraction"]==.05),"independent clock tolerances")
    print("RT oscillator ±12%, spread ±5%, installation ±3.5% kHz",
             min(d["low_kHz"] for d in challenged),max(d["high_kHz"] for d in challenged))


def pulsed():
    src=cpp()
    k="double origin=t;"
    j="while(t<until){"
    require(src.count(j)==1 and src.count(k)==1,"clock anchors")
    # No state reset at modulation changes. The elapsed switching count is
    # independent of the reporting count and also runs during equilibration.
    src=src.replace(j,'''int tick=0;
        unsigned seq=0xACE1u;
        double nominal_slope=slope;
        double low_clock=1.e9,high_clock=-1.;
        while(t<until){''')
    src=src.replace(k,'''double origin=t;
        int mode=name[1]-'A';
        bool scale=name[2]=='S';
        double amplitude=name[0]=='W'?.05:(name[0]=='N'?.01:0.);
        double modulation;
        if(mode==0)modulation=sin(twopi*(t-first)/80.);
        else if(mode<=7)modulation=(tick/(1<<(mode-1)))%2?1.:-1.;
        else if(mode==8 || mode==9){
            seq=(seq>>1)^((0u-(seq&1u))&0xb400u);
            modulation=mode==8?(2.*seq/65535.-1.):((seq&1u)?1.:-1.);
        } else if(mode==10) modulation=sin(twopi*.98e-6*(t-first));
        else if(mode==11) modulation=t<first?1.:-1.;
        else throw runtime_error("unknown oscillator profile");
        double relative=1.+amplitude*modulation;
        period=1000./(hz*relative);
        low_clock=min(low_clock,hz*relative);
        high_clock=max(high_clock,hz*relative);
        if(scale)slope=nominal_slope*relative;
        tick++;''')
    src=src.replace('<<plateau_high<<',"<<plateau_high<<','<<low_clock<<','<<high_clock<<")
    src=src.replace('plateau_high_V','plateau_high_V,minimum_clock_kHz,maximum_clock_kHz')
    return src


def plan():
    patterns=["sine80us","flip1","flip2","flip4","flip8","flip16","flip32",
              "flip64","LFSR-uniform","LFSR-binary","sine0p98Hz","step-at-load"]
    def deck(group,f,q,scale,profile,cff,sign,esr,L,temp=-40,bank=8.,phase=.5,link=LINK_MIN,extra=0.,shape="sheet"):
        # Keep E920 input, minimum storage, both signs and observed startup
        # allocation. In the independently switched stresses add +1 mA.
        opts=command(temp,sign,f=f,r=link,esr=esr,esl=.00025,p=phase,bank=bank,coil=L,
                 cf=cff*.98,added_A=PROTECTION_A+extra)
        tag=q+chr(65+profile)+("S" if scale else "F")
        name=(group,patterns[profile],q,scale,f,cff,shape)
        return tag,name,(opts,shape,2. if shape=="sheet" else .2,
                         .542 if temp<0 else 1.,.000250*sign,.04,"mesh")
    # Profiles include discontinuous, rapidly alternating, smooth,
    # pseudo-random and slowly varying clocks. The 0.98 Hz test is a
    # single smooth sine, not a reconstruction of TI's modulation.
    for f,q,scale,n,sg,esr,L in product((516.,FSW_KHZ,738.),("W","N"),(0,1),
                     range(len(patterns)),(-1,1),(.001,.01),(4.352,8.16)):
        yield deck("irregular",f,q,scale,n,330.,sg,esr,L)
    for f,g,shift,cff,t,L,sg in product((468.,469.,FMIN,FSW_KHZ,FMAX,790.,791.),(0.,.001),
                    (.05,.55),(330.,),(-40,125),(4.352,8.16),(-1,1)):
        yield deck("fixed",f,"F",0,0,cff,sg,.010 if sg>0 else .001,L,t,phase=shift,
                   extra=g,shape="line")
    for cff,n,sg,esr,L in product((330.,390.,430.,470.,560.,680.,820.),
                   (0,1,2,3,5,7),(-1,1),(.001,.01),(4.352,8.16)):
        yield deck("C170",516.,"W",0,n,cff,sg,esr,L)
    # Carry actual probe load to the switching corner. Also vary hot
    # copper, phase, terminal loss and card bank for the same oscillator.
    for f,n,sg,t,bank,link,phase in product((516.,FSW_KHZ,738.),(1,7,8,9),
                (-1,1),(-40,125),(8.,34.632),(LINK_MIN,LINK_MAX),(.05,.55)):
        yield deck("overlap",f,"W",0,n,330.,sg,.010 if sg>0 else .001,
                   4.352,t,bank,phase,link,.001,"line")


def ac(write):
    rows=[]
    for f,cff in product((468.,469.,FMIN,790.,791.),(330.,390.,430.,470.,560.,680.,820.)):
        tests=[]
        for sg,L,bank in product((-1,1),(4.352,5.44,6.8,8.16),(8.,34.476)):
            opt=command(125,sg,v=4.55,f=f,r=LINK_MAX,bank=bank,cf=cff*1.02,coil=L)
            tests.append(run_ac("envelope","envelope",(opt,"sheet",2.,1.,.00025*sg,.04,"mesh")))
        rows.append(dict(kHz=f,C170_pF=cff,samples=len(tests),
                failures=sum(not r["all_pads"] for r in tests),
                gain_dB=min(float(r["gain_margin_dB"] or 0) for r in tests),
                phase_deg=min(float(r["phase_margin_deg"] or 0) for r in tests),
                on_ns=min(r["Ton_margin_us"] for r in tests)*1000,
                off_ns=min(r["Toff_margin_us"] for r in tests)*1000))
    table("spread-loop",rows,write)
    require(not any(r["failures"] for r in rows if r["C170_pF"]==330.) and
            any(r["failures"] for r in rows if r["C170_pF"]>=560.),"compensation stress")


def dynamic(exe,write,jobs):
    groups=defaultdict(list)
    entries=[]
    for i,(prefix,key,params) in enumerate(plan()):
        entries.append((prefix+str(i),key[0],params))
    index={tag:(kind,params) for tag,kind,params in entries}
    with ProcessPoolExecutor(jobs) as pool:
        results=[r for block in pool.map(run_step,((exe,g) for g in batches(entries,16))) for r in block]
    for (_,key,_),row in zip(plan(),results,strict=True):
        groups[key].append(row)
    summary=[]
    measured=[]
    worst={}
    for key,cases in sorted(groups.items()):
        family,profile,bound,scale,f,cff,shape=key
        low=min(r["minimum_clock_kHz"] for r in cases)
        high=max(r["maximum_clock_kHz"] for r in cases)
        digest=sha256()
        for r in cases:
            digest.update((",".join(format(v,".10g") if isinstance(v,float) else str(v)
                                     for v in r.values())+"\n").encode())
        row=dict(group=family,profile=profile,spread_pct={"W":5,"N":1,"F":0}[bound],
              ramp="scaled" if scale else "fixed",center_kHz=f,C170_pF=cff,geometry=shape,
              minimum_kHz=low,maximum_kHz=high,inside_frequency_band=FMIN<=low and high<=FMAX,
              cases=len(cases),failures=sum(not d["all_pads"] for d in cases),sha256=digest.hexdigest())
        for col in ("low_mV","high_mV","unity_recovery_mV","U202_hold_mV"):
            w=min(cases,key=lambda r:r[col])
            row[col],row[col+"_id"]=w[col],w["id"]
            idx=family,col
            if idx not in worst or worst[idx][col]>w[col]:
                worst[idx]=w
        summary.append(row)
    for (group,col),r in sorted(worst.items()):
        tag=r["id"]
        kind,args=index[tag]
        opts,*other=args
        ref=run_step((exe,[(tag,kind,(dict(opts,dt=.0025),*other))]))[0]
        measured.append(dict(group_name=group,metric=col,coarse=r[col],refined=ref[col],
                         delta=ref[col]-r[col],**ref))
    table("spread-cycle",summary,write)
    table("spread-limits",measured,write)
    for ch in ("fixed","irregular","C170","overlap"):
        values=[r for r in summary if r["group"]==ch]
        print(ch,sum(d["cases"] for d in values),sum(d["failures"] for d in values),
           *(min(d[col] for d in values) for col in ("low_mV","high_mV","unity_recovery_mV")))
    require(not any(r["failures"] for r in summary if r["group"]=="fixed"
                     and r["inside_frequency_band"]),"fixed controls")
    require(any(r["failures"] for r in summary if r["group"]=="irregular" and
             r["inside_frequency_band"] and r["spread_pct"]==5),"abrupt modulation sensitivity")
    print("Actual clock pattern and dynamic ramp unverified. HOLD.")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write",action="store_true")
    p.add_argument("--jobs",type=int,default=3,choices=range(1,6))
    args=p.parse_args()
    budget(args.write)
    ac(args.write)
    with TemporaryDirectory() as tmp:
        path=Path(tmp)
        (path/"spread.cpp").write_text(pulsed())
        subprocess.run(["g++","-O3","-std=c++17","-ffp-contract=off",str(path/"spread.cpp"),
                        "-o",path/"spread"],check=True)
        dynamic(path/"spread",args.write,args.jobs)
