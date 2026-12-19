"""Search the gate and cable variation independently of the late LDO peak."""
from concurrent.futures import ThreadPoolExecutor
from itertools import product
from activation import study,work
from results import require,output,table,pack
from checkpoint import compute
import os
def trials():
    for u,r,h,g,p,dt in product((10.85,11.25,11.5,16.),(.25,.40,.55),(1,2.5,5,7.5,10),(6.3,7.3),(20,35,60),(2.5,1.25)):
        yield (u,r,h,g,p,dt,1.56,1.56,1.2,-1,1.15,1.44,.15)
    for u,dt,gate,pull,r,h in product((10.85,11.25,11.28),(.3125,.625,1.25),(6.3,7.3),(20,60),(.55,),(10,)):
        yield (u,r,h,gate,pull,dt,1.56,1.56,1.2,-1,1.15,1.44,.15)
    for u,dt,li,sign,factor,ton,ff,cf in product((10.85,11.25),(1.25,2.5),(.8,1.2),(-1,1),(1.44,),(.85,1.15),(.20,1.56),(.20,1.56)):
        yield (u,.55,10,7.3,60,dt,cf,ff,li,sign,ton,factor,.15)
    # Keep the low corners in the search. Sample the interior of the box
    # deterministically including the harness and independent bank signs.
    def radical(i,b):
        x=0.
        den=1
        while i:
            den*=b
            i,k=divmod(i,b)
            x+=k/den
        return x
    for i in range(1,257):
        a,b,c,d,e,f,g,h,j,k,m=[radical(i,q)for q in (2,3,5,7,11,13,17,19,23,29,31)]
        for u in (10.85,11.25+a*4.75):
            yield (u,.25+.30*b,1+9*c,6.3+d,20+40*e,2.5,.2+1.36*f,.2+1.36*g,.8+.4*h,
                2*j-1,.85+.30*k,.64+.80*m,.15)
    # Resolve a second local maximum where a slow pass-element ramp
    # terminates near the highest switching current. Include 16 V even
    # though a conducting diode and the harness cause some DC loss.
    for u,gate,pull,dt in product((12.,13.,14.,14.5,15.,15.25,15.50,15.75,16.),(6.3,6.8,7.3),
                                 (20,21,22,23,24,25,26,27,28,29,30,35),(2.5,1.25)):
        yield (u,.55,10,gate,pull,dt,1.56,1.56,1.2,-1,1.15,1.44,.15)
    for u,g,p,dt in product((15.5,16.),(6.3,7.3),(20,22,24),(.625,.3125)):
        yield (u,.55,10,g,p,dt,1.56,1.56,1.2,-1,1.15,1.44,.15)
def run(t):
    u,r,h,g,p,dt,cf,ff,k,leg,ton,per,amp=t
    env=dict(MIC_LIMIT=.5,MIC_EN=.40,MIC_R=.25,RCUF=.44,LDOC=1.56,SLOW_UF=994,
        CTL_DELAY=0.,LDO_UF=4.9,GPS_PATH=.16,SEED=.25)
    row=study(("handoff",(u,g,p,cf,h,r,"fast",1.75,220*per,dt,amp),(ff,k,ton,leg),env))
    return row
if __name__=="__main__":
    with ThreadPoolExecutor(int(os.getenv("JOBS","5"))) as pool:
        rows=compute(work,pool,run,trials())
    table(work/"results/pickup.csv",rows)
    pack(work/"results/pickup.csv","checks/protection/pickup.csv.gz")
    # Disjoint indices refer to the declared generators above. Demand every
    # sampled point, including repeated anchors, and bound timestep sensitivity.
    blocks=(("cable",0,720,2),("fine",720,756,3),("signs",756,884,0),
            ("interior",884,1396,0),("high",1396,2044,2),("high-fine",2044,2068,2))
    result=[]
    require(len(rows)==2068 and all(r["all_ok"] and r["F101_peak_A"]+.010<=.80 and
        r["external_A"]+.010<=.93 for r in rows),"F101, U121 or output excursion")
    jobs=list(trials())
    for label,i,j,pair in blocks:
        q=rows[i:j]
        p=max(q,key=lambda r:r["F101_peak_A"])
        final=[r for r in q if r["post_diode_V"]>=11.25]
        delta=[]
        if pair or label=="signs":
            multiplicity=pair or 2
            pts={}
            for job,row in zip(jobs[i:j],q):
                key=job[:5]+job[6:]
                bucket=pts.setdefault(key,{})
                require(job[5] not in bucket and job[5]==row["dt_ns"],"duplicate timestep")
                bucket[job[5]]=row["F101_peak_A"]
            require(len(pts)*multiplicity==len(q) and all(len(v)==multiplicity for v in pts.values()),"pairs")
            delta=[max(v.values())-min(v.values()) for v in pts.values()]
        result.append(dict(group=label,count=j-i,peak_A=p["F101_peak_A"],incl_error_A=p["F101_peak_A"]+.01,
              guard_floor_max_A=max(r["F101_peak_A"]for r in final),paired_groups=len(delta),
              worst_pair_difference_mA=max(delta)*1e3 if delta else None,
              dt_ns=p["dt_ns"],peak_ms=p["peak_ms"],supply_V=p["post_diode_V"],
              margin_mA=1000*(.79-p["F101_peak_A"])))
    table("checks/protection/pickup-summary.csv",result)
    require(all(z["worst_pair_difference_mA"]<2 for z in result if z["paired_groups"]),"step sensitivity")
    guard=[r for r in rows if r["post_diode_V"]>=11.25]
    high=max(r["F101_peak_A"] for r in rows)
    proven=max(r["F101_peak_A"] for r in guard)
    # Require 10 mA reserve beyond the 10 mA measurement allocation within
    # the pickup drop rule. Retain the old 1.15 V challenge and all limits.
    require(.785<high<=.790 and proven<=.780,"pickup guard")
    output("checks/protection/pickup.json",dict(count=len(rows),n_fixed=len(guard),
           fixed_max_A=proven,stress_max_A=high,stress_headroom_mA=1e3*(.79-high),
           headroom_mA=1e3*(.79-proven)))
    print("Pickup",len(rows),len(guard),high,proven)
