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


