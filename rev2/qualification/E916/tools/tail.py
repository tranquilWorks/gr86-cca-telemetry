"""Independent U153 on-state reverse-feed and R165 duration sensitivity on the held rails."""
import math
from itertools import product
import sys
from reduce import E,P,records,write,csvdata,require


def decay(local,bulk,series,r165,other,threshold,delay):
    # Continuous two-node RC while the switch still conducts. Ignore both
    # bleeders and consumer current, but credit no uncontrolled buck drive.
    # Energy conservation provides an independent check on the integrals.
    v=3.46
    c=local*1e-6
    b=bulk*1e-6
    r=r165+other
    j=1/(series*b)
    k=1/(series*c)
    h=1/(r*c)
    s=h+j+k
    gap=math.sqrt(s*s-4*j*h)
    slow=2*j*h/(s+gap)
    fast=(s+gap)/2
    wa=v*(fast-h)/gap
    wb=v-wa
    def pair(t):
        p,q=math.exp(-slow*t),math.exp(-fast*t)
        return wa*p+wb*q,v*(fast*p-slow*q)/gap
    lo,hi=0.,.1
    for _ in range(52):
        mid=(lo+hi)/2
        if pair(mid)[0]<threshold:
            hi=mid
        else:
            lo=mid
    off=hi+delay*1e-6
    x,y=pair(off)
    stop=off+r*c*math.log(x/.3)
    peak_t=min(off,math.log(fast/slow)/gap)
    u,w=pair(peak_t)
    def energy(a,b):
        return (a*a*(-math.expm1(-2*slow*off))/(2*slow)+b*b*(-math.expm1(-2*fast*off))/(2*fast)
                +2*a*b*(-math.expm1(-s*off))/s)
    dissipated=energy(wa,wb)/r+.5*c*x*x
    inpass=energy(v*fast/gap-wa,-v*slow/gap-wb)/series
    resid=.5*((b+c)*v*v-b*y*y)-dissipated-inpass
    require(abs(resid)<1e-12 and .3<x<=threshold+.00001 and y>=x,"energy or transition")
    onset=.0781 # inherited conditional freewheel + 0.1 us overlap, from full 3.46 V
    return dict(local_uF=local,bulk_uF=bulk,series_ohm=series,R165_ohm=r165,other_ohm=other,
                threshold_V=threshold,delay_us=delay,off_ms=off*1e3,rail_off_V=x,bank_off_V=y,
                reverse_A=(u-w)/series,R165_mJ=1000*dissipated*r165/r,series_mJ=1000*inpass,
                residual_J=resid,total_ms=onset+stop*1e3,spare_ms=4.2-onset-stop*1e3,
                held_if_forced_off_ms=onset+r*c*math.log(v/.3)*1e3,status="SENSITIVITY HOLD")


def main(save):
    data=E.with_name("E912")/"checks/power"
    parts=records((data/"U151-capacitors.csv").read_bytes())
    require(abs(sum(float(p["maximum_uF"]) for p in parts)-149.292)<1e-6,"local bank")
    en=[p for p in records((data/"switch.csv").read_bytes()) if p["pin"]=="U153.EN"]
    cap=sorted({float(p["bulk_uF"]) for p in records((data/"charge.csv").read_bytes()) if p["chip"]=="U153"})
    require(max(cap)==1432.08 and 680 in cap,"C206 stresses")
    trips=(min(float(p["min_fall_V"]) for p in en),max(float(p["max_fall_V"]) for p in en))
    rows=[decay(*a) for a in product((40.,95.7,150.),cap,(.30,.33,.40),(4.418,4.982),
                                    (0.,.75),trips,(0.,15.,50.))]
    write(P/"discharge-HOLD.csv",csvdata(rows),save)
    least=min(rows,key=lambda x:x["spare_ms"])
    require(max(r["held_if_forced_off_ms"] for r in rows)<4.2 and least["spare_ms"]<0,"missing hazard")
    for c in cap:
        selection=[r for r in rows if r["bulk_uF"]==c]
        print(c,len(selection),"over 4.2 ms",sum(r["spare_ms"]<0 for r in selection),
              "minimum ms spare",round(min(r["spare_ms"] for r in selection),6))
    print("Limiting row",least)
    print("Worst isolated ms",max(r["held_if_forced_off_ms"] for r in rows),
          "R165 mJ",max(r["R165_mJ"] for r in rows),"reverse A",min(r["reverse_A"] for r in rows))


if __name__=="__main__":
    main(sys.argv[1:]==["--write"])
