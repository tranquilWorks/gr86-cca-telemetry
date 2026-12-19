"""Bound USB validity on the actual divider. Preserve the unconstrained stress failures.

SBOS300C §6.9, and the ESP32-S3 USB device guide on self-powered peripherals.
These are design and measurement limits. Nothing here approves physical samples.
"""
from itertools import product
from math import isfinite
from results import fitted, read, require, table, output, HOME


def bounds():
    parts,nets=fitted()
    require((parts["U1201"]["MPN"],parts["R1205"]["MPN"],parts["R1206"]["MPN"])==
            ("TLV3012BIDBVR","RT0603BRD07267KL","TNPW0603100KBEEA"),"USB detector")
    require(nets["U1201"]["4"]==nets["U1201"]["5"]==nets["C1202"]["1"]=="USB_REF" and
            nets["R1205"]["1"]=="USB_HOST_VBUS" and
            nets["U1201"]["3"]==nets["C1201"]["1"]=="USB_VBUS_DIV","USB order")
    data=read(HOME/"checks/inputs/vbus.csv")
    require(len(data)==280 and sum(float(r["reserve_mV"])<0 for r in data)==145,"retain wide sweep")
    # Verify independently against every fitted row. Compose VBUS from the actual circuit KCL.
    for r in data:
        if r["R1206"]!="fitted":continue
        a,b,u,i,bus=[float(r[k]) for k in ("top","bottom","in_V","leak_A","VBUS_V")]
        require(abs((bus-u)/a-u/b-i)<1.e-18,r)
    # Guard on measured min/max reference over the entire installed temperature range.
    # Avoid treating the datasheet drift as a guaranteed local slope. Allocate the
    # full line shift in both directions. Extra 1 mV for reference movement after
    # characterization must be demonstrated with stress or a supplier guarantee.
    err=.009+.008+.0024+1.34*10**(-54/20)+2*(.000240+.000200+.000005)+.001
    rows=[]
    for dk,leak,lo,hi in product((0,20,40,65,100,125),(0,10,50,100),
            (1.210,1.225),(1.254,1.270)):
        a=.001+25e-6*dk+.005+.05/267000
        b=.001+25e-6*dk+.001+.02/100000
        def vs(top,bot,v,bias):return v+(v/bot+bias)*top
        corners=[vs(267000*(1+x*a),100000*(1+y*b),v,n*(leak+.010)*1e-9)
                 for x,y,v,n in product((-1,1),(-1,1),(lo-err,hi+err),(-1,1))]
        low=min(corners)
        high=max(corners)
        guard=min(low-4.35,4.75-high)*1e3
        planned=lo==1.225 and hi==1.254 and leak<=10 and dk<=100
        rows.append(dict(reference_floor_V=lo,reference_ceiling_V=hi,temp_delta_K=dk,board_nA=leak,
                   low_V=low,high_V=high,spare_mV=guard,corners=len(corners),qualified_box=planned))
        if planned:require(guard>=5 and lo-err>0 and hi+err<=1.34,"service gate")
    require(any(r["spare_mV"]<0 for r in rows if not r["qualified_box"]),"detector controls")
    table("checks/inputs/service.csv",rows)
    # A production check using only cable stimulus and both observed thresholds.
    # The reference-only gate above and this direct gate are both required.
    # At the same operating point after full independent end-of-life resistor drift,
    # keep both signs of the divider, a separate 5 mV bound on joint input movement
    # (including aging and interpolation) and leakage reversal. These are test
    # requirements. The 5 mV allowance is not a guaranteed comparator specification.
    moves=[]
    for x,y,da,db,dr,di in product((-1,1),repeat=6):
        a=267000*(1+x*.0035)
        b=100000*(1+y*.0035)
        af=a+da*(.005*267000+.05)
        bf=b+db*(.001*100000+.02)
        va=vs(a,b,1.34,-di*10.01e-9)
        vb=vs(af,bf,1.34+dr*.005,di*10.01e-9)
        moves.append(abs(va-vb))
    require(max(moves)<.050,"age and leakage reserve")
    output("checks/inputs/service.json",dict(min_guard_mV=min(r["spare_mV"]for r in rows if r["qualified_box"]),
           extreme_misses=sum(r["spare_mV"]<0 for r in rows),
           retained_drift_and_unplug_failures=True,
           change_mV=1000*max(moves),reserve_mV=50,direct_initial=[4.40,4.70],through_life=[4.35,4.75],
           over_temperature_reference=[1.225,1.254],max_board_leak_nA=10,max_unplug_ms=3,
           disposition="HOLD until serial limits, temperature coverage, leakage, removal and drift are verified"))
    return rows


def gate(rise,fall,uncertainty,unplug_upper,ref_low,ref_high):
    values=(rise,fall,uncertainty,unplug_upper,ref_low,ref_high)
    require(all(type(v) in (int,float) and isfinite(v) for v in values),"finite trip results")
    require(0<uncertainty<=.005 and 0<unplug_upper<=3.,"uncertainties or delay")
    require(4.40<=fall-uncertainty<fall+uncertainty<rise-uncertainty<rise+uncertainty<=4.70,"thresholds")
    require(1.225<=ref_low<=ref_high<=1.254,"reference")


def challenge():
    case=[4.57,4.53,.002,1.2,1.23,1.25]
    gate(*case)
    reject=0
    for j,v in enumerate((4.749,4.351,0,3.001,1.22499,1.25401)):
        for x in (v,float("nan"),True):
            test=case.copy()
            test[j]=x
            try:gate(*test)
            except ValueError:reject+=1
            else:raise ValueError("escaped service control")
    require(reject==18,"negative coverage")
    print("PASS USB service limits",len(bounds()),reject,"controls")


if __name__=="__main__":
    challenge()
