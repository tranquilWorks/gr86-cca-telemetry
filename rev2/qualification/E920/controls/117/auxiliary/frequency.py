"""Small-signal return estimate independent of the time integration in pcmc.cpp."""
from cmath import exp,phase
from math import pi,degrees,log10
from itertools import product
from experiment import network,trial
from report import require
from limits import PROTECTION_A,LINK_MIN,LINK_MAX


def total_y(cfg,s):
    r,l=network(cfg["T_path_C"],cfg["source"],cfg["series_mOhm"]*.001)
    old=cfg["old"]
    def yc(c,factor=1.):
        return 1/(factor*(cfg["ESR_mOhm"]*.001+s*cfg["ESL_nH"]*.001)+1/(s*c))
    c801=cfg.get("C801_weight",10.)
    remote=cfg["remote_uF"]/(49.5 if old else 50.4+c801)
    y=[yc(remote*28.4),yc(remote*(10. if old else 22.)),yc(remote*c801)+
            (1/(cfg["series_SD_ohm"]+s*.005+1/yc(cfg["SD_uF"])) if cfg["SD_uF"] else 0.)]
    ports=[1,2,3]
    if old:
        ports.append(5)
        y.append(yc(remote*1.1)+1/(4.75+1/(.001+1/(330.018+1/(680.*s)))))
    # One volt at source. Currents into the coupled branches solve Z i = 1.
    n=len(ports)
    z=[[r[i][j]+s*l[i][j]+(1/y[k] if i==j else 0.) for j in ports]+[1.]
       for k,i in enumerate(ports)]
    for k in range(n):
        pivot=z[k][k]
        require(abs(pivot)>1e-12,"singular route")
        z[k]=[v/pivot for v in z[k]]
        for j in range(n):
            if j!=k:
                scale=z[j][k]
                z[j]=[v-scale*u for v,u in zip(z[j],z[k])]
    return yc(cfg["local_uF"],.4)+sum(row[-1] for row in z)


def linearize(cfg,load,points=350,ports=None):
    # Step-up ramp m_on, step-down magnitude m_off. Linearize peak
    # comparison at the sampling boundary and average the triangular
    # waveform. Treat the feedback voltage as constant over one sample.
    T=1000./cfg["f_kHz"]
    coil=cfg["L_uH"]
    dcr,scale={-40:(.015,.9),25:(.023,1.),125:(.0410935,2.)}[cfg["T_path_C"]]
    up=(cfg["vin_V"]-cfg["ref_V"]-load*(.093*scale+dcr))/coil
    down=(cfg["ref_V"]+load*(.061*scale+dcr))/coil
    ratio=down/(up+down)
    g=(up+down)/(up+cfg["ramp_A_us"])
    inner=1.-g
    area=1-g*(1-ratio)
    def response(f):
        s=2j*pi*f*.001
        z=exp(s*T)
        hold=(1.-1./z)/(s*T)
        gcmd=area*g/(z-inner)+g*(1-ratio)
        gv=area*(g*ratio-1)*T/(coil*(z-inner))+((1.-ratio)*g*ratio-.5)*T/coil
        if ports is None:
            plant=gcmd*hold/(total_y(cfg,s)-gv*hold)
        else:
            # The inductor and the feedback divider see different locations.
            # Inject a unit small-signal current at the physical L151 port.
            zin,transfer=ports(s)
            plant=gcmd*hold*transfer/(1.-gv*hold*zin)
        outer=cfg["gain_A_V"]*(1+2*pi*.001*cfg["zero_kHz"]/s)/(1+s/(2*pi*.001*cfg["pole_kHz"]))
        w=s*cfg.get("R155_ohm",4700.)*cfg["Cff_pF"]*1e-6
        beta=(1+w)/(1+w/cfg.get("feedback_scale",3.3547))
        return plant*outer*beta
    samples=[]
    for i in range(points+1):
        f=.01*(.495*cfg["f_kHz"]/.01)**(i/points)
        h=response(f)
        angle=degrees(phase(h))
        if samples:
            angle+=360.*round((samples[-1][2]-angle)/360.)
        elif angle>0:
            angle-=360
        samples.append((f,20*log10(abs(h)),angle))
    def cross(axis,limit):
        for lo,hi in zip(samples,samples[1:]):
            if (lo[axis]-limit)*(hi[axis]-limit)<=0:
                k=(limit-lo[axis])/(hi[axis]-lo[axis])
                yield tuple(x+k*(y-x) for x,y in zip(lo,hi))
    unity=list(cross(1,0.))
    shift=list(cross(2,-180.))
    pm=min((a+180. for f,v,a in unity),default=None)
    gm=min((-v for f,v,a in shift),default=None)
    delta=ratio*T*up
    return dict(pole=inner,sample_reserve=1-abs(inner),minimum_ramp_A_us=(down-up)/2,
        duty=ratio,deltaI_A=delta,deltaI_10pct_A=delta-.25,ILmax_A=load+delta/2,
        Ton_margin_us=ratio*T-.075,Toff_margin_us=(1-ratio)*T-.100,
        unity_crossings=len(unity),first_unity_kHz=unity[0][0] if unity else "",
        phase_margin_deg=pm if pm is not None else "",phase_crossings=len(shift),
        gain_margin_dB=gm if gm is not None else "",phase_reserve_deg=pm-45. if pm is not None else "",
        gain_reserve_dB=gm-6. if gm is not None else "",screen=abs(inner)<1 and pm is not None
         and pm>=45. and gm is not None and gm>=6. and len(unity)==1),samples


def loop(emit):
    data=[]
    plots=[]
    def analyse(label,load,**kw):
        # Preserve the old loop witnesses at the strapped clock and original load.
        historical=label in {"E918 floor","hot-low-ESR"}
        cfg,_=trial(label,fitted=not historical,**kw)
        if not historical: load+=PROTECTION_A
        result,grid=linearize(cfg,load)
        key="F%04d"%len(data)
        data.append(dict(id=key,case=label,T_C=cfg["T_path_C"],current_A=load,
               takeoff=cfg["source"],link_mOhm=cfg["series_mOhm"],ESR_mOhm=cfg["ESR_mOhm"],
               ESL_nH=cfg["ESL_nH"],drift_ppm=cfg["drift_ppm"],
               ref_V=cfg["ref_V"],VIN_V=cfg["vin_V"],L_uH=cfg["L_uH"],f_kHz=cfg["f_kHz"],
               local_uF=cfg["local_uF"],remote_uF=cfg["remote_uF"],sd_uF=cfg["SD_uF"],
               Cff_pF=cfg["Cff_pF"],gain_A_V=cfg["gain_A_V"],slope_A_us=cfg["ramp_A_us"],**result))
        if label=="target" and cfg["T_path_C"]==125 and abs(load-(.6586+PROTECTION_A))<1e-9 and cfg["ref_V"]>3.4 and cfg["drift_ppm"]==1000.:
            for f,g,a in grid[::5]:
                plots.append(dict(id=key,frequency_kHz=f,gain_dB=g,phase_deg=a))
            refined,_=linearize(cfg,load,1400)
            for k in ("gain_margin_dB","phase_margin_deg"):
                if result[k]!="":
                    require(abs(refined[k]-result[k])<.08,"frequency interpolation")
    for temp,load,sign in product((-40,25,125),(.020,.6586),(-1,1)):
        cfg=dict(temperature=temp,level=sign)
        analyse("E918 floor",.655 if load>.1 else load,prior=True,age=.0005,cs=25.,cb=25.,**cfg)
        for label,cs,cb in (("minimum",25.,25.),("target",40.,38.),("nominal",66.1,60.4),
                            ("charge-stress",103.116,94.224)):
            for cap in (0.,330.,470.):
                analyse(label,load,cs=cs,cb=cb,cff=cap,**cfg)
        for age,cff,card in product((.0005,.001),(313.5,330.,346.5),(0.,8.,12.,34.476)):
            analyse("qualified-shape",load if card else min(.470,load),age=age,cff=cff,card=card,**cfg)
        for b22,b10,small in ((.95,.8,.95),(.9,.65,.80),(.85,.65,.80),(.75,.4,.60)):
            for cf in (310.2,349.8):
                analyse("bias-stack",load,cs=(59.4*b22+.08*small)*.85*.90,
                        cb=(39.6*b22+9.5*b10+5.12*small)*.85*.90,
                        card=(19.8*b22+.08*small)*.85*.90,cff=cf,**cfg)
        for rs,tap,card in product((LINK_MIN,LINK_MAX),("C155.1","C157.1","L151.2"),(0.,34.476)):
            analyse("shared-link",load if card else min(.470,load),link=rs,source=tap,card=card,cff=346.5,**cfg)
        for card,cf in product((0.,34.476),(310.2,349.8)):
            analyse("thermal-C170",load if card else min(.470,load),card=card,cff=cf,**cfg)
    for t,sgn,card,ff,res,esr,esl in product((-40,125),(-1,1),(0.,8.,12.,34.476),(323.4,336.6),
                                                (LINK_MIN,LINK_MAX),(.001,.010),(.00025,.002)):
        analyse("joint-impedance",.6586 if card else .470,temperature=t,level=sgn,card=card,
                cff=ff,link=res,esr=esr,esl=esl)
    for ff,takeoff in product((323.4,336.6,346.5,349.8),("L151.2","C155.1","C157.1")):
        analyse("hot-low-ESR",.6586,temperature=125,level=1,card=34.476,
                       cff=ff,source=takeoff,esr=.001,esl=.00025)
    for gain,slope,ff in product((6.,12.,20.),(.08,.15,.35,.65),(0.,330.,1000.)):
        analyse("controller",.6586,gain=gain,ramp=slope,cff=ff)
    for esr,esl,ff,card in product((.001,.01,.03,.05),(.00025,.002), (303.6,346.5,356.4), (0.,34.476)):
        analyse("impedance",.6586,esr=esr,esl=esl,cff=ff,card=card)
    selected=[r for r in data if r["case"] in ("qualified-shape","shared-link","thermal-C170","joint-impedance")]
    require(len(selected)==736 and all(r["screen"] and r["Ton_margin_us"]>0 and r["Toff_margin_us"]>0
                        for r in selected),"conditional loop margins")
    require(any(r["sample_reserve"]<0 for r in data) and any(r["screen"] for r in data),"loop control")
    require(abs(min(r["gain_margin_dB"] for r in data if r["case"]=="E918 floor")-4.0035)<.001,
            "prior low-cap instability witness")
    adverse=[r for r in data if r["case"]=="hot-low-ESR" and r["Cff_pF"]==349.8]
    require(min(r["gain_margin_dB"] for r in adverse)<6.,"historical 5% part plus drift")
    emit("stability",data)
    emit("return-ratio",plots)
    print("Loop",len(selected),"selected, minima",
          min(r["phase_margin_deg"] for r in selected),min(r["gain_margin_dB"] for r in selected))
    print("Sampled loop indicators",len(data),"cases, unconfirmed or outside estimates",sum(not r["screen"] for r in data))
