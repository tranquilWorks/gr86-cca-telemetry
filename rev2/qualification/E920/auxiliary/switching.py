"""TPS57112C-Q1 forced PWM candidate, differential regulator and eight-conductor model.

Current in microseconds, A, V, uF and uH. The proprietary inner ramp, gain,
COMP saturation and cycle timing are explicit hypotheses. Characterize on
hardware before accepting them. Both production lots remain on hold.
"""
from __future__ import annotations
from itertools import product
from math import pi
from pathlib import Path
from functools import lru_cache
from subprocess import run

import pickup
from experiment import trial
from limits import LINK_MAX,LINK_MIN
from report import require
from witness import solve,loop_ok
from frequency import linearize

SOURCE="R153.1 C155.1 C156.1 C157.1 C158.1 R155.1 C179.1 R157.1 C170.1".split()
REMOTE=pickup.REMOTE
PINS=("pre","source","c156","c157","c179","post")
from limits import FMIN as FLO,FMAX as FHI
GM,POWER=245.,14.
FITTED=(19100.,1800.,75.,220.)
MINL,MAXL=4.352,8.16
CSMIN,CSMAX=53.,137.436
CBMIN,CBMAX=38.,95.020
BRANCH=(-1,0,0,0,-1,2,3,6)
SIGN=(1,-1,-1,-1,0,-1,-1,-1)
# Conservative stress on signed DC ground contribution in addition to
# worst opposed feedback leakage and the independent 5 mV output reserve.
BIAS=.000350


def cpp():
    return Path(__file__).with_name("pcmc.cpp").read_text()


def build(work,source=None):
    exe=Path(work)/"u151b"
    code=exe.with_suffix(".cpp")
    code.write_text(cpp() if source is None else source)
    run(["g++","-O3","-Wall","-ffp-contract=off","-std=c++17",code,"-o",exe],check=True,timeout=80)
    return exe


def network(top_a,top_b,lower,trim,aged=.001,trim_error=.033):
    # Two independent RNCF top resistors, no statistical/divider tracking credit.
    def r(value,ppm,sign):
        return value*(1+sign*(.0001+125.*ppm*1e-6+aged))+.05*sign
    a,b=r(12700.,5.,top_a),r(12700.,5.,top_b)
    c,t=r(2000.,2.,lower),4.e5*(1+trim*trim_error)
    p=a*b/(a+b)
    return 1+p*(1/c+1/t),p,c,t,b/(a+b)


def divider(sign,age=.001,trim_error=.033,fb_nA=150.):
    d,p,*_=network(sign,sign,-sign,-sign,age,trim_error)
    return ({-1:.790,0:.800,1:.811}[sign]*d+sign*fb_nA*1e-9*p)


def centered(z,p,scale):
    def val(i,j):
        return z[i][j]*scale*.001 if i>=0 and j>=0 else 0.
    return [SIGN[k]*(val(p,b)-val(1,b)-val(p,1)+val(1,1)) for k,b in enumerate(BRANCH)]


def addmatrix(z,scale):
    return [[SIGN[j]*v for v in centered(z,branch,scale)] for j,branch in enumerate(BRANCH)]


@lru_cache(maxsize=512)
def matrices(link,mode,factor,copper,weight,grid=.04):
    # Transform the driving point from L151.2 to C155.1. The other three
    # ceramics retain independent path, ESR and ESL. C158 gives no charge credit.
    r=pickup.read("3V3_SOURCE",SOURCE,grid,"mOhm")
    if mode=="line":
        # Long path sensitivity independent of the sheet-power estimate.
        lengths=[21.25,5.46,10.56,15.66,18.2,20.15,2.5,22.5,20.15]
        h=[[min(a,b) for b in lengths] for a in lengths]
    else:
        require(mode=="sheet",mode)
        h=pickup.read("3V3_SOURCE",SOURCE,grid,"sheet_nH")
    R,H=addmatrix(r,copper),addmatrix(h,factor)
    def probes(z,k):
        a,b=[centered(z,i,k) for i in (5,7)]
        return [centered(z,-1,k),centered(z,0,k),
                [weight*u+(1.-weight)*v for u,v in zip(a,b)],centered(z,8,k)]
    rp,lp=probes(r,copper),probes(h,factor)
    rx=pickup.read("+3V3",REMOTE,.05,"mOhm")
    lx=pickup.read("+3V3",REMOTE,.05,"sheet_nH")
    bridge=pickup.read("3V3_SERIES",["R177.1"],.04,"sheet_nH")[0][0]
    for i,j in product(range(1,4),repeat=2):
        R[i][j]+=link+.001*rx[i-1][j-1]*copper
        H[i][j]+=.001*(lx[i-1][j-1]+bridge)*(factor if mode=="sheet" else 2.)
    return R,H,rp,lp


def sample(tag,temp,sg,*,setting=FITTED,f=FLO,L=MINL,v=5.1,phase=.55,bank=8.,
           link=None,esr=.001,esl=.00025,shape="sheet",k=2.,slope=.35,
           copper=None,gm=1.,age=.001,cs=CSMIN,cb=CBMIN,step=.010,
           bias=BIAS,trim_error=.033,gm_uS=GM,grid=.04,delta=.0,
           extra=0.,fb_nA=150.,vref=None,profile=None,transfer=False,
           cap_split=(.25,.25,.25,.25),**kw):
    rc,cz,cp,cf=setting
    d,a,b,t,w=network(sg,sg,-sg,-sg,age,trim_error)
    ref=divider(sg,age,trim_error,fb_nA)
    if vref is not None:
        ref+=d*(vref-{-1:.790,0:.800,1:.811}[sg])
    # gm_error * gm_power * [Z_COMP / (1+Rtop/Rbottom)] with Z_COMP
    # including both C178 and the R183/C177 branch. Hz-to-us conversion
    # is explicit in the pole and zero. Vref endpoints already include
    # initial IC accuracy over temperature.
    gain=1e-6*gm_uS*POWER*gm*rc/d*cz/(cz+cp)
    zero=1e9/(2*pi*rc*cz)
    pole=zero*(cz+cp)/cp
    link=link if link is not None else (LINK_MIN if temp<0 else LINK_MAX)
    opt=pickup.command(temp,sg,v=v,f=f,coil=L,bank=bank,r=link,cf=cf,
        gain=gain,zero=zero,pole=pole,ramp=slope,vref=ref,esr=esr,esl=esl,
        cb=cb,cs=cs,dt=step,p=phase,extra=extra)
    if profile:
        opt["kind"]=profile
    opt.update(kw,age=age,trim_error=trim_error)
    copper=copper if copper is not None else (.542 if temp<0 else 1.1)
    hs,ls=(.012,.013) if temp<0 else (.030,.030)
    inf,line=trial(tag,shaped=True,fitted=True,**opt)
    R,H,rp,lp=matrices(link,shape,k,copper,w,grid)
    vals=line.split()
    require(len(vals)==120 and inf["old"]==0 and abs(sum(cap_split)-1)<1e-10,"signature")
    out=vals[:28]
    for block in range(3):
        n=28+6*block
        arr=[float(x) for x in vals[n:n+5]]+[0.,0.,0.]
        if block==0:
            for pin,part in zip((0,5,6,7),cap_split):
                arr[pin]=cs*part
        elif transfer:
            # Relocate the complete mux budget to the card side when
            # powered. Preserve the original high-side load step exactly.
            require(bank>0 and inf["profile"]=="simultaneous","mux placement")
            if block==1:
                arr[4]+=.00007
                inf["low_A"]+=.00007
            else:
                arr[2]-=.00007
        out.extend(arr)
    for z in (R,H):
        for row in z:
            out.extend(row)
    out.extend((d,a))
    for i in range(4):
        out.extend(rp[i])
        out.extend(lp[i])
    out.extend((sg*bias,hs,ls,20./gm_uS*d,2.90))
    inf.update(model="TPS57112C-Q1",feedback_scale=d,R155_ohm=a,R156_ohm=b,R174_ohm=t,
        parallel_top_ohm=a,topA_weight=w,HS_ohm=hs,LS_ohm=ls,R183_ohm=rc,
        C177_pF=cz,C178_pF=cp,gm_fraction=gm,gm_uS=gm_uS,shape=shape,
        sheet_scale_or_line_nH_mm=k,copper_scale=copper,FB_error_V=sg*bias,
        source_mesh_mm=grid,transfer=transfer,split=" ".join(map(str,cap_split)))
    return inf," ".join(map(str,out))


def guards(rows):
    for row in rows:
        for side,key,limit,sign in (("lo","low",3.25,1.),("hi","high",3.46,-1.)):
            val,tap=min((sign*(row[p+("_" if p=="source" else "")+side]-limit)*1e3-5.,p) for p in PINS)
            row[key+"_pad"]=tap
            row[key+"_mV"]=val
        row["peak_headroom_A"]=2.9-row["peak_A"]
        row["FB_high_reserve_pct"]=(1.07-row["fb_max_ratio"])*100.
        row["sensor_hold_mV"]=1000*(row["C801_lo"]-3.11605)-5.
        row["all_pads"]=bool(min(row["peak_headroom_A"],row["low_mV"],row["high_mV"],
                                row["sensor_hold_mV"],row["FB_high_reserve_pct"])>0 and row["admitted"])
    return rows


def motion(exe,samples):
    return guards(solve(exe,samples))


def transfers(info,matrices):
    # Independently solve all branch voltages using complex impedances.
    # C155 voltage is the current residual after charging each branch.
    # Solve v(k)=Zk*Ik by eliminating six currents at unit input drive.
    r,h,rp,lp=matrices
    cs=info["local_uF"]
    parts=[cs*float(v) for v in info["split"].split()]
    remote=info["remote_uF"]/60.4
    cap=[28.4*remote,22.*remote,10.*remote,*parts[1:]]
    ports=(1,2,3,5,6,7)
    def response(s):
        common=(info["ESR_mOhm"]+s*info["ESL_nH"])*.001
        local=1.2*common+1/(s*parts[0])
        z=[(1.2 if k>=5 else 1.)*common+1/(s*c) for k,c in zip(ports,cap)]
        if info["SD_uF"]:
            card=info["series_SD_ohm"]+s*.005+common+1/(s*info["SD_uF"])
            z[2]=1/(1/z[2]+1/card)
        # Matrix = line impedances plus differential local capacitor
        # currents K.T @ Zcaps @ K. Independent of the time solver.
        a=[[r[j][k]+s*h[j][k]+local+(z[i] if k==j else 0.) for k in ports]
            +[local-r[j][0]-s*h[j][0]] for i,j in enumerate(ports)]
        for i in range(len(ports)):
            pivot=a[i][i]
            require(abs(pivot)>1e-13,"AC pivot")
            a[i]=[v/pivot for v in a[i]]
            for j in range(len(ports)):
                if i!=j:
                    k=a[j][i]
                    a[j]=[u-k*v for u,v in zip(a[j],a[i])]
        x=[1.,a[0][-1],a[1][-1],a[2][-1],0.,a[3][-1],a[4][-1],a[5][-1]]
        v=local*(1.-sum(x[1:]))
        def readout(k):
            return v+sum(q*(a+s*b) for q,a,b in zip(x,rp[k],lp[k]))
        # The analytical beta factor accounts for the lead zero/pole.
        # Separate the voltage at C170 from the weighted resistor tap.
        lead=s*info["parallel_top_ohm"]*info["Cff_pF"]*1.e-6
        return readout(0),(readout(2)+lead*readout(3))/(1+lead)
    return response


def ac(info,resolution=300):
    link=info["series_mOhm"]*.001
    h=info["source_mesh_mm"]
    copper=info["copper_scale"]
    weight=info["topA_weight"]
    m=matrices(link,info["shape"],info["sheet_scale_or_line_nH_mm"],copper,weight,h)
    load=info["high_A"]
    z=pickup.read("3V3_SOURCE",SOURCE,h,"mOhm")
    delta=(z[0][5]*weight+z[0][7]*(1-weight))*copper*.001*load+info["FB_error_V"]
    # Preserve the sampled-current normalization. Shift the legacy FET
    # resistances in both current slopes, algebraically cancelling them.
    scale=.9 if info["T_path_C"]<0 else 2.
    v=info["ref_V"]+delta+load*(info["LS_ohm"]-.061*scale)
    y=info["vin_V"]+load*(info["LS_ohm"]-.061*scale-info["HS_ohm"]+.093*scale)
    r,_=linearize(dict(info,ref_V=v,vin_V=y),load,resolution,ports=transfers(info,m))
    r["Ton_margin_us"]-=.060
    return dict(info,**r,ac=loop_ok(r) and r["ILmax_A"]<2.9)


def compile_and_run(job):
    exe,items=job
    return motion(exe,[sample(t,**kwargs) for t,kwargs in items])


def characterize(item):
    name,kwargs=item
    return ac(sample(name,**kwargs)[0])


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
        double amplitude=name[0]=='W'?.05:(name[0]=='N'?.01:(name[0]=='J'?.02:0.));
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


