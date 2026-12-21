"""Oppose fitted clock divider and bias, including lossy, open and unpowered pins."""
from itertools import product
from argparse import ArgumentParser
from collections import defaultdict
from math import log
from report import table,require

HOT=(3.5,4.55,5.1,5.5)
NODES=(25.e3,100.e3,1.e6,1.e12)

def row(rpull,rt,rb,rin,rclk,y,c,dg1,dg2,ig,drv):
    vp=max(0.,y-.363-.020)
    ia=.00001*ig
    # dg1 and dg2 are U156 GND and R180.2 relative to U151 AGND.
    # Pull and OUT tracking includes U156 ground. Aggregate a separately
    # adverse 10 µA at SYNC in both drive states, plus another 10 µA at OUT
    # while the buffer floats before POR. No credit for the internal pull.
    def threshold(plus,level):
        conduct=1./rpull+1./(rt+drv)+1./rb+1./rin
        return ((plus+dg1)/rpull+(level+dg1)/(rt+drv)+dg2/rb+ia)/conduct
    low_min=threshold(vp,0.)
    low_max=threshold(y,.1)
    hi_min=threshold(vp,vp-.10)
    hi_max=threshold(y,y)
    hz=1./rpull+1./rb+1./rin
    highz=((y+dg1)/rpull+2.*ia+dg2/rb)/hz
    lowz=((vp+dg1)/rpull+2.*ia+dg2/rb)/hz
    rthev=1./(hz+1./(rt+drv))
    duration=1.e6*.47/700.
    rise=30.+rthev*c*.001*log(max(.00001,hi_min-low_min)/max(.00001,hi_min-1.8))
    fall=30.+rthev*c*.001*log((hi_max-low_max)/(.80-low_max))
    if hi_min<=1.8:rise=1.e5
    if low_max>=.8:fall=1.e5
    nominal=.000283+1.03/(80600.*.94)+.000000020
    # All high-state current can come through either U156.6 or R182.
    # At low level include sink current in both element and source budgets.
    load=max(0.,(hi_max-dg2)/rb+hi_max/rin-ia)
    pull_low=(y+dg1-low_min)/rpull
    cap=(c+5.)*1.e-12*y*700.e3
    active=nominal+.53*load+.47*pull_low+cap
    stuck=nominal+max(pull_low,load)
    pk=(y+.04)/rt+abs(pull_low)
    # Hi-Z OUT can also be forced 10 uA * R179 beyond the divider.
    off=highz+ia*rt-dg1
    off_min=lowz+ia*rt-dg1
    return dict(Y=y,R179=rt,R180=rb,R182=rpull,internal=rin,R181=rclk,load_pF=c,
           ground_U156=dg1,ground_R180=dg2,leak_A=ia,rout=drv,
           low_min_mV=low_min*1000.,VIL_mV=1000*(.8-low_max),
           VIH_mV=1000*(hi_min-1.8),five_V_mV=1000*(5.-hi_max),
           off_VIL_mV=1000*(.8-highz),off_min_mV=1000*lowz,
           off_absolute_mV=1000*min(lowz+.30,6.-highz,off_min+.30,y+.30-off),
           pulse_ns=duration-100.-max(rise,fall),active_uA=1.e6*active,
           stuck_high_uA=1.e6*stuck,headroom_uA=1.e6*(.001-max(active,stuck)),
           R181_uW=1.e6*rclk*max(active,stuck)**2,peak_buffer_mA=1000.*pk)


def screen(write):
    groups=[]
    extrema=[]
    keys=("low_min_mV","VIL_mV","VIH_mV","five_V_mV","off_VIL_mV","off_min_mV",
           "off_absolute_mV","pulse_ns","headroom_uA")
    for label,nominal,offset,pf in (("none",1.e12,.020,25.),("alternate68",68.e3,.020,25.),
                        ("alternate82",82.e3,.020,25.),("100k",1.e5,.020,25.),
                        ("opposed",1.e5,.050,25.),("probe",1.e5,.020,150.),
                        ("bench",1.e5,.020,35.)):
        active=[]
        for y,rp,rt,rb,rin,d1,d2,ig,drv in product(HOT,(.965,1.035),(1980.,2420.),
                      (9000.,11000.),NODES,(-offset,offset),(-offset,offset),(-1,1),(0.,90.)):
            active.append(row(nominal*rp,rt,rb,rin,363.,y,pf,d1,d2,ig,drv))
        info=dict(test=label,count=len(active),bias_kOhm=nominal/1000.,ground_mV=1000.*offset,pF=pf)
        for k in keys:
            w=min(active,key=lambda d:d[k])
            info[k]=w[k]
            extrema.append(dict(trial=label,metric=k,**w))
        info.update(max_peak_mA=max(r["peak_buffer_mA"] for r in active),
                     max_active_uA=max(r["active_uA"] for r in active))
        groups.append(info)
        print(label,*(round(info[k],3) for k in keys))
    table("sync-bias",groups,write)
    table("sync-bias-edges",extrema,write)
    fit=next(r for r in groups if r["test"]=="100k")
    require(min(fit[k] for k in keys)>0 and fit["max_peak_mA"]<20 and
          groups[0]["low_min_mV"]<0 and groups[4]["low_min_mV"]<0 and
          groups[1]["off_VIL_mV"]<0,"bias and negative controls")



def inactive(write):
    data=[]
    for fraction in (.020,.050):
        for y in (0.,.15,.30,.60,1.95,2.25,2.50,3.137,4.55,5.5):
            lows=[]
            highs=[]
            parts=[]
            # Independent output and receiver leakage while OE and the
            # power-up state are unknown. At zero potential a sustained
            # negative leakage is a forced injection, never operating data.
            for rt,rb,rp,rs,dg1,dg2,il,ip in product((1980.,2420.),(9000.,11000.),
                   (96500.,103500.),NODES,(-fraction,fraction),(-fraction,fraction),
                   (-10.e-6,10.e-6),(-10.e-6,10.e-6)):
                pin=((y+dg1)/rp+dg2/rb+il+ip)/(1./rp+1./rb+1./rs)
                drv=pin+rt*ip-dg1
                lows.append(pin)
                highs.append(drv)
                parts.append(min(.30+pin,6.-pin,.30+drv,y+.30-drv))
            data.append(dict(ground_mV=fraction*1000.,Vplus=y,cases=len(parts),
                sync_min_V=min(lows),sync_max_V=max(lows),driver_min_V=min(highs),driver_max_V=max(highs),
                low_spare_mV=1000.*(.8-max(lows)),both_absolute_mV=1000.*min(parts)))
    table("sync-bias-power",data,write)
    fit=[d for d in data if d["ground_mV"]==20.]
    require(min(d["both_absolute_mV"] for d in fit)>0 and
            min(d["low_spare_mV"] for d in fit)>0,"Hi-Z ramp")
    print("Hi-Z absolute mV at zero to 5.5V",min(d["both_absolute_mV"] for d in fit))


if __name__=="__main__":
    cli=ArgumentParser(description=__doc__)
    cli.add_argument("--write",action="store_true")
    opts=cli.parse_args()
    screen(opts.write)
    inactive(opts.write)
