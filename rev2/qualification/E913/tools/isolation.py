"""Independent DC KCL and extended passives model for the shunt level translator and current limiting.

DC positive leakage is taken from FB towards ground. Unlike the frozen E6 estimator,
charge on the lower plate of C125 also contributes to the external 5 V node.
"""
import sys,os,subprocess,math
from pathlib import Path
from itertools import product
from concurrent.futures import ThreadPoolExecutor
from checkpoint import compute
from results import require,table,pack,sha,HOME,read
from power import retrofit,clean_env

work=Path(sys.argv[1]).resolve()
power=work/"power"
sys.path.insert(0,str(power))
from regulated import conditions
from model import bind
for f,d in [("native.xml","checks/native.xml"),("BOM.csv","assembly/BOM.csv")]:
    require(sha(work/"evidence"/f)==sha(HOME/d),f)
parts=bind(work/"evidence/native.xml",work/"evidence/BOM.csv")
require([parts[r] for r in ("R121","R122","R123","R124","R129","R137")]==[23700,22000,261000,8450,5110,390],"divider identity")
parts["C131"]+=parts["C136"]
dest=HOME/"checks/regulator"
sets={s:read(power/"issued"/(s+".csv")) for s in ("main","uvlo","timing")}
exe=power/"coupled"
source=exe.with_suffix(".cpp")
source.write_bytes((power/"passives.cpp").read_bytes())
retrofit(source,"igps=(out-gps)/.10;","igps=(out-gps)/r_gps;")
retrofit(source,"iaux=(out-aux)/.10;","iaux=(out-aux)/r_aux;")
retrofit(source,"    long clipped=0;",'''    long clipped=0;
    const double r_gps=knob("GPS_PATH",.10), r_aux=knob("OIL_PATH",.10);
    const double leak=knob("IBIAS_NA",0.)*1e-9;
    const double bypass_cap=knob("CA_PLATE",1.);
    const double leakage_pair=knob("TWO_CANS_MA",0.)*.001;''')
retrofit(source,"double iq=(fb-out)/rb-upper; out+=dt*","""double iq=(fb-out)/rb-upper;
        double ia_plate=bypass_cap*((sw-out-vca)/ra-iq-leak);
        out+=dt*""")
retrofit(source,"(out-shunt_v)/rz+iq)/cout;","(out-shunt_v)/rz+iq+ia_plate-leakage_pair*std::clamp(out/4.,0.,1.))/cout;")
retrofit(source,"if (feed_resistance>0) iq+=", "iq+=leak; if (feed_resistance>0) iq+=")
retrofit(source,"    double fb_lo=1e3", """    // Record *every* complete pulse at the applied load. The issued CCM
    // qualification still requires consecutive cycles above 10 mA.
    double ripple_all=1e6,pp_all=0.,fmin=1e6,fmax=-1e6,imin=1e6,imax=-1e6,last_edge=-1.;
    long periods=0,cut_load=0;
    double fb_lo=1e3""")
retrofit(source,"            pulse_start=t; detected=", """            if(t>=.007 && t<.008) {
                if(last_edge>=.007){
                    ripple_all=std::min(ripple_all,fmax-fmin);
                    pp_all=std::max(pp_all,imax-imin);
                    ++periods;
                }
                fmin=1e6;fmax=-1e6;imin=1e6;imax=-1e6;last_edge=t;
            }
            pulse_start=t; detected=""")
retrofit(source,"++clipped;", "++clipped; if(t>=.007 && t<.008)++cut_load;")
retrofit(source,"irms2+=il*il*dt;", """irms2+=il*il*dt;
            fmin=std::min(fmin,fb);fmax=std::max(fmax,fb);imin=std::min(imin,il);imax=std::max(imax,il);""")
retrofit(source,"std::sqrt(irms2/.001)<<", """std::sqrt(irms2/.001)<<' '<<periods<<' '<<ripple_all*1e3<<' '<<pp_all<<' '<<cut_load<<""")
# A second numerical path splits the can ESR, capacitance and loop inductance.
# Matched branches must reproduce the collapsed model. Keep metrics even in controls.
retrofit(source,"    double fb_lo=1e3", """    const double c1=knob("CAN_A_UF",0.)*1e-6,c2=knob("CAN_B_UF",0.)*1e-6;
    const double r1=knob("CAN_A_R",.12),r2=knob("CAN_B_R",.12);
    const double k1=-std::expm1(-dt*r1/(knob("A_NH",100)*1e-9));
    const double k2=-std::expm1(-dt*r2/(knob("B_NH",100)*1e-9));
    double vol1=0.,vol2=0.,i1=0.,i2=0.,i1sq=0.,i2sq=0.,ipk=0.;
    double vr124sq=0.,vr124=0.,v125=0.,v126=0.,pr137=0.;
    double fb_lo=1e3""")
retrofit(source,"        if (extra_cap > 0) {","""        if (c1>0 && c2>0){
            i1+=k1*((out-vol1)/r1-i1);
            i2+=k2*((out-vol2)/r2-i2);
            extra_current=i1+i2;
            vol1+=dt*i1/c1;vol2+=dt*i2/c2;
            ipk=std::max(ipk,std::max(std::abs(i1),std::abs(i2)));
            if(t>=.007 && t<.008){i1sq+=i1*i1*dt;i2sq+=i2*i2*dt;}
        } else if (extra_cap > 0) {""")
retrofit(source,"        double ia_plate=", """        double dra=sw-out-vca;
        vr124=std::max(vr124,std::abs(dra));
        if(t>=.007 && t<.008) vr124sq+=dra*dra*dt;
        v125=std::max(v125,std::abs(vca));v126=std::max(v126,std::abs(vcb));
        pr137=std::max(pr137,(out-shunt_v)*(out-shunt_v)/rz);
        double ia_plate=""")
retrofit(source,"<<cut_load<<","""<<cut_load<<' '<<std::sqrt(i1sq/.001)<<' '<<std::sqrt(i2sq/.001)<<' '<<ipk
         <<' '<<vr124<<' '<<vr124sq/ra/.001<<' '<<v125<<' '<<v126<<' '<<pr137<<""")
subprocess.run(["g++","-O3","-std=c++17",source,"-o",exe],check=True)
# Only the separate capacitor kernel adds these terminal measurements.
terminal_fields="loP hiP loA hiA loB hiB loO hiO loX hiX loG hiG loS hiS loT hiT loY hiY loZ hiZ loW hiW rms127 rms128 pk127 pk128 residual rms1401 pk1401 cold_at_ns cold_P cold_C127 cold_T dcXmin dcXmax dcYmin dcYmax avgI_X rms151 rms152 rms162 rmsR128 pkR128 rmsR151 pkR151 rmsC161 pkC161".split()
custom=power/"leaks.py"
custom.write_bytes((power/"model.py").read_bytes())
retrofit(custom,"sign*.005200","sign*float(c.get('fb_drift',.0052))",2)
retrofit(custom,".15 if load==.99 else .60,load,","float(c.get('startup_load',.15 if load==.99 else .60)),float(c.get('demand',load)),")
retrofit(custom,"loaded_rms_A=metrics[-1][2]","""loaded_rms_A=metrics[-1][2],
                  periods=metrics[-1][3],all_mV=metrics[-1][4],max_pp_A=metrics[-1][5],cut_load=metrics[-1][6],
                  C131_rms_A=metrics[-1][7],C136_rms_A=metrics[-1][8],CAN_peak_A=metrics[-1][9],
                  R124_peak_V=metrics[-1][10],R124_avg_W=metrics[-1][11],C125_peak_V=metrics[-1][12],
                  C126_peak_V=metrics[-1][13],R137_peak_W=metrics[-1][14])
    if len(metrics[-1])>15:
        record.update(zip("""+repr(terminal_fields)+""",metrics[-1][15:],strict=True)""")
from leaks import simulate,arguments


def dc():
    out=[]
    for m,n,g,b,ib,ref,vz in product((-1,1),(-1,1),(-1,1),(-1,1),(-100,-25,-10,0,10,25,100),
                                    (1.181,1.218),(4.079,4.113)):
        a=parts["R122"]*(1+m*.0052)
        t=parts["R123"]*(1+n*.0052)
        r=parts["R137"]*(1+g*.010)
        z=parts["R129"]*(1+b*.0092)
        req=a*t/(a+t)
        # VFB=Vo-Vz+Vz*a/(a+t)-Ileak*(a||t). DC values exclude the ramp offset.
        vo=ref+vz*t/(a+t)+ib*1e-9*req
        va=vo-vz
        iz=va/r-vz/z+(va-ref)/a
        require(abs((vo-ref)/t+(va-ref)/a-ib*1.e-9)<1.e-14,"feedback KCL")
        require(130e-6<=iz<=30e-3,"bias")
        out.append(dict(R122=a,R123=t,R129=z,R137=r,Vref=ref,Vz=vz,fb_nA=ib,parallel_ohm=req,
                        offset_mV=ib*1e-6*req,base_V=vo,Ish_mA=iz*1e3,R122_uW=(va-ref)**2/a*1e6,
                        R123_uW=(vo-ref)**2/t*1e6,R129_mW=vz*vz/z*1000,R137_mW=va*va/r*1000,
                        U122_mW=iz*vz*1000,total_mA=1000*(va/r+ib*1e-9)))
    table(dest/"bias.csv",out)
    print("DC",len(out),min(r["Ish_mA"] for r in out),max(r["Ish_mA"] for r in out))
    return out


def run(trial,paths=None):
    name,s,i,k,cf,dt,shift,bias,pol,loss,fb,clip,amp,*signs=trial
    target=sets[s][i-2]
    c,env=conditions(target,k)
    c.update(dt_ns=dt,output_fraction=cf,fb_drift=fb)
    if amp:c.update(demand=amp,startup_load=.15)
    split=name in ("asymmetric","endurance","film","matched")
    if signs and not split:
        c.update(resistor_sign=signs[0],RA_sign=signs[1],poly_ESR=signs[2])
    sign=-1 if float(c["reference_V"])<1.2 else 1
    env={**clean_env(),**{key:env[key] for key in ("I_PEAK","I_VALLEY","LS_R")}}
    env.update(LEGS="2",LOAD_DELAY_NS=str(shift),IBIAS_NA=str(sign*bias),CA_PLATE=str(pol),
               TWO_CANS_MA=str(loss),BLANK_NS=str(clip),PROP_NS=str(clip))
    if isinstance(paths,dict):env.update(paths)
    elif paths:
        env.update(GPS_PATH=str(paths[0]),OIL_PATH=str(paths[1]))
    if split:
        env.update(zip(("CAN_A_UF","CAN_B_UF","CAN_A_R","CAN_B_R","A_NH","B_NH"),map(str,signs),strict=True))
    a=arguments(parts,c)
    m=simulate(exe,parts,c,env=env)
    lo=min(m["min_V"],m["pre_min_V"])
    hi=max(m["max_V"],m["pre_max_V"])
    return dict(family=name,suite=s,line=i,corner=k,cf=cf,dt_ns=dt,shift_ns=shift,fb_nA=bias*sign,plate=pol,
        leakage_mA=loss,fb_error=fb,limit_delay_ns=clip,load_A=a[18],R121=a[11],R124=a[6],branch_ohm=a[20],
        C131_uF=signs[0] if split else a[19]*5e5,C136_uF=signs[1] if split else a[19]*5e5,
        ohm_A=signs[2] if split else a[20],ohm_B=signs[3] if split else a[20],
        loop_A_nH=signs[4] if split else a[35],loop_B_nH=signs[5] if split else a[35],
        low_V=lo,high_V=hi,floor_guard_mV=1000*(lo-4.9005),high_guard_mV=1000*(5.0995-hi),
        expected=target["bank_start"]!="hard_connected",
        **{j:m[j] for j in ("cycles","periods","all_mV","max_pp_A","cut_load","loaded_zero_current_starts",
                             "loaded_period_min_ns","loaded_Hz","whole_peak_A","loaded_rms_A","cold_peak_V","current_limit_cutoffs","ripple_mV",
                             "min_shunt_mA","max_shunt_mA","short_ns","regulated_off_slack_ns","pass","reason","sw_min_ns","sw_max_ns",
                             "regulated_ton_min_ns","regulated_ton_max_ns","original","delayed_peak_ceiling_A","enables","resets","settled_max_Hz",
                             "C131_rms_A","C136_rms_A","CAN_peak_A","R124_peak_V","R124_avg_W","C125_peak_V","C126_peak_V","R137_peak_W")},
        **({key:m[key] for key in terminal_fields} if name=="split" else {}))


def exercise():
    keys=(("timing",254,"fast"),("timing",230,"fast"),("timing",231,"fast"),("main",1331,"fast"),
          ("main",2488,"hot"),("main",2500,"hot"),("uvlo",1124,"hot"),("main",3056,"hot"))
    for s,i,k in keys:
        for cf,b,f,loss in product((.2,.25,1.56),(-25,0,10,25,100),(.0052,.0062,.0072,.0092),(0,.96)):
            yield "leak",s,i,k,cf,2.5,0,b,1,loss,f,100,0.
        for shift,sg,ra,leg in product(range(0,2001,250),(-1,1),(-1,1),(.03237,.12)):
            yield "coupled",s,i,k,.20,2.5,shift,25,1,.96,.0052,100,0.,sg,ra,leg
        for amp,delay,cf in product((.40,.60,.83,.91,.93,.99),(0,50,100,150),(.2,.25,1.56)):
            yield "delay",s,i,k,cf,2.5,0,25,1,.96,.0052,delay,amp


def aging():
    for s,i,k in (("timing",254,"fast"),("timing",230,"fast"),("timing",231,"fast"),("main",1331,"fast"),
            ("main",2488,"hot"),("main",2500,"hot"),("uvlo",1124,"hot"),("main",3056,"hot"),
            ("uvlo",1226,"hot"),("main",734,"fast"),("main",1866,"hot"),("main",2592,"hot")):
        trial=sets[s][i-2]
        args=s,i,k,.20,2.5,0,25,1,.96,.0052,100,0.
        yield "collapsed",*args
        c=float(trial["poly_uF"])*100/220
        yield "matched",*args,c,c,*([float(trial["poly_ESR"])]*2),*([float(trial["loop_nH"])]*2)
        # Cold end, hot end, new or aged. Total R includes the factory 33 mOhm resistor.
        for (x,y),rs,ls,cf,loss in product(((.64,.64),(1.44,1.44),(.64,1.44)),
                ((.03237,.03237),(.12,.12),(.03237,.12),(.12,.03237)),
                ((15,15),(100,100),(15,100),(100,15)),(.20,1.56),(0,.96)):
            name="endurance" if x==y and rs[0]==rs[1] and ls[0]==ls[1] else "asymmetric"
            yield name,s,i,k,cf,2.5,0,25,1,loss,.0052,100,0.,100*x,100*y,*rs,*ls
        # Stacking a separate reflow change on top of endurance is an additional stress.
        for x,r,h,cf in product((.512,1.728),(.03237,.12),(15,100),(.20,1.56)):
            yield "film",s,i,k,cf,2.5,0,25,1,.96,.0052,100,0.,100*x,100*x,r,r,h,h

def full(test):
    for s,rows in sets.items():
        for i,c in enumerate(rows,2):
            for k in ("hot","fast"):
                cf=float(c["C_fraction"])
                cf=.2 if cf<=.35 else 1.56 if cf>=1.1 else .60
                yield test,s,i,k,cf,float(c["dt_ns"]),0,25,1,.96,.0052,100,0.


if __name__=="__main__":
    dc()
    family=sys.argv[2] if len(sys.argv)>2 else "pilot"
    require(family in ("pilot","full","aging"),family)
    with ThreadPoolExecutor(int(os.environ.get("JOBS",4))) as pool:
        samples=compute(work,pool,run,exercise() if family=="pilot" else aging() if family=="aging" else full(family))
    f=work/"results"/("coupled-"+family+".csv")
    table(f,samples)
    pack(f,dest/(f.name+".gz"))
    for name in sorted({r['family'] for r in samples}):
        data=[r for r in samples if r["family"]==name]
        fails=[r for r in data if not r["pass"]]
        print(name,len(data),len(fails),min(r["low_V"] for r in data),max(r["high_V"] for r in data))
        if fails:print(fails[0])
