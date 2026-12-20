"""Necessary AC gain and ripple window for the conditional LM76002 PWM proposal."""
import math
import json
import sys
import zipfile

from charge_report import TAGS,DEST
from reduce import P,records,write,require,path16,csvdata


def offsets():
    rows=[]
    for tag in TAGS:
        with zipfile.ZipFile(path16(tag,DEST)) as z:
            spec=records(z.read("case.csv"))[0]
            dt=float(spec["dt_ns"])
            lag=float(json.loads(z.read("solver.json"))["cases"][0]["env"]["LAG16"])*1e9
            data=[r for r in records(z.read("pairs.csv")) if 7e6<=int(r["tick"])*dt-lag<8e6]
        require(len(data)==int(float(spec["periods"]))+1,"write sampling")
        errors=[(1000*(float(r[k])-float(r["S_V"])),k,r["tick"]) for r in data for k in ("P_V","A_V","S_V","T_V")]
        lo,hi=min(errors),max(errors)
        rows.append(dict(case=tag,dt_ns=dt,edges=len(data),low_mV=lo[0],low_node=lo[1],low_tick=lo[2],
                         high_mV=hi[0],high_node=hi[1],high_tick=hi[2],status="OLD GEOMETRY ONLY"))
    return rows


def threshold(case,high,low):
    corners=records((P/"divider-HOLD.csv").read_bytes())
    require(len(corners)==16,"DC coverage")
    lower=min(float(r["DC_V"]) for r in corners)*1000-4900.5+low
    upper=5099.5-max(float(r["DC_V"]) for r in corners)*1000-high
    rail_pp=2*min(lower,upper)
    need=13/rail_pp
    require(0<need<1,"passive feed-forward cannot meet symmetric budget")
    for rt,rb in sorted({(float(r["top_ohm"]),float(r["bottom_ohm"])) for r in corners}):
        gain=rb/(rt+rb)
        rp=rt*gain
        # Eq. 11 and 12. Invert the ideal divider magnitude analytically,
        # at the low end of the PWM frequency range, not a selected capacitor.
        require(gain<need,"missing plain divider failure")
        w=2*math.pi*440000
        cap=math.sqrt((need**2-gain**2)/(1-need**2))/(w*rp)
        zero=1/(2*math.pi*rt*cap)
        pole=1/(2*math.pi*rp*cap)
        # Cross-check the inversion by directly solving the complex impedance.
        top=1/(1/rt+1j*w*cap)
        measured=abs(rb/(rb+top))
        require(abs(measured*rail_pp-13)<1e-9,"AC inversion")
        yield dict(screen=case,top_ohm=rt,bottom_ohm=rb,upper_mV=upper,lower_mV=lower,
                   symmetric_budget_mVpp=rail_pp,plain_gain=gain,plain_FB_mVpp=rail_pp*gain,
                   plain_required_mVpp=13/gain,plain_spare_mV=(rail_pp-13/gain)/2,
                   min_gain=need,min_ideal_CFF_pF=cap*1e12,zero_kHz=zero/1e3,pole_kHz=pole/1e3,
                   center_kHz=math.sqrt(zero*pole)/1e3,unity_best_spare_mV=(rail_pp-13)/2,
                   status="NECESSARY ONLY HOLD")


def main(save):
    rows=offsets()
    lo=min(r["low_mV"] for r in rows)
    hi=max(r["high_mV"] for r in rows)
    checks=[]
    for case,a,b in (("coincident nodes",0,0),("reuse sampled spread",hi,lo)):
        subset=list(threshold(case,a,b))
        require(len(subset)==4,"divider ratio coverage")
        checks+=subset
        print(case, "worst plain mV", min(r["plain_spare_mV"] for r in subset),
              "minimum gain",subset[0]["min_gain"],"ideal pF floor",max(r["min_ideal_CFF_pF"] for r in subset))
    write(P/"node-spread-HOLD.csv",csvdata(rows),save)
    write(P/"feedback-window-HOLD.csv",csvdata(checks),save)


if __name__=="__main__":
    main(sys.argv[1:]==["--write"])
