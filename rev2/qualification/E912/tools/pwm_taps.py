"""Propagate converter switching to other taps of 3V3_VIN.

Two pins on one named net can see different edge excursions. Start
with the series path to the switch output instead of applying the
converter's own pin voltage to every device. This test is additional
to the coupled switching study and to independent DC startup checks.
"""
from itertools import product
import numpy as np

import split_pair as sp
import switch_ripple as ac
from results import HOME, table, read, require

OUT=HOME/"checks/power"
# Preserve X in channel 4 in order to compare its integral and extrema.
NODES={0:"U403.3",1:"U152.10",2:"R160.1",3:"R164.1",4:"U151.12",5:"U151.13"}
LOADS={7:"C151.1",8:"C152.1",9:"C162.1",13:"U151.12"}
Y=8

def taps(args):
    tag=args[0]
    _,temp,stack,_,_,_,_,rate,_=sp.catalog[tag]
    circuit=ac.circuit(*args)
    for c in (*NODES.values(),*LOADS.values(),"U152.9"):
        ref,p=c.split(".")
        require(sp.nets[ref][p]=="3V3_VIN",c)
    ends=list(dict.fromkeys((*NODES.values(),*LOADS.values())))
    routes=dict(zip(ends,sp.tree(sp.geo,"3V3_VIN","U152.9",ends,temp,temp>=100,stack),strict=True))
    # P,Q have the common winding already. Stamp only transfer impedance
    # downstream of Y, from each of the three capacitors and U151.
    P,Q=circuit[-2:]
    actual_R,actual_L=P[4].copy(),Q[4].copy()
    rows=[]
    for k,node in NODES.items():
        P[k]=P[Y]
        Q[k]=Q[Y]
        for col,pin in LOADS.items():
            branch=[b for b in routes[node] if b in routes[pin]]
            require(branch==routes[pin][:len(branch)]==routes[node][:len(branch)],"one branch")
            mOhm=sum(b[2] for b in branch)
            mm=sum(b[3] for b in branch)
            P[k,col]+=mOhm*.001
            Q[k,col]+=rate*mm*.001
            rows.append(dict(key=tag,profile=args[3],pin=node,load=pin,common_mm=mm,
                open_tail_mm=sum(b[3] for b in routes[node])-mm,mOhm=mOhm,nH=rate*mm))
    require(max(abs(actual_R-P[4]).max(),abs(actual_L-Q[4]).max())<1.e-9,"recreate X from Y")
    return circuit,rows

def main():
    records=[]
    lengths=[]
    checks=[]
    for args in ac.combinations():
        net,info=taps(args)
        if args[4]==13.2:lengths+=info
        model=ac.modes(net)
        cases=[]
        for freq,vin,ns,dc in product((360000,400000,440000),(4.55,5.10),(2,5,10,20,35,50,100),(3.29329,3.40690)):
            drive=ac.linear(vin,.655,dc,4.352,freq,ns)
            low,peak,rms,_,area=ac.evaluate(model,drive)
            t=dict(key=args[0],profile=args[3],C=args[4],freq=freq,V=vin,edge=ns,dc=dc,X_Vus=area)
            for i,name in NODES.items():
                t[name+"_lo"]=low[i]
                t[name+"_hi"]=peak[i]
                t[name+"_rms"]=rms[i]
            t["Y_lo"]=low[Y]
            t["Y_hi"]=peak[Y]
            cases.append(t)
        records+=cases
        test=[]
        for i,name in NODES.items():
            for k,fn in (("_lo",min),("_hi",max),("_rms",max)):
                t=fn(cases,key=lambda q:q[name+k])
                if t not in test:test.append(t)
        for t in test:
            drive=ac.linear(t["V"],.655,t["dc"],4.352,t["freq"],t["edge"])
            low,peak,rms,_,_=ac.evaluate(model,drive,.0003125)
            direct=ac.frequency(net,drive,8192)
            de=max(max(abs(low[i]-t[name+"_lo"]),abs(peak[i]-t[name+"_hi"])) for i,name in NODES.items())
            rmsdiff=max(abs(direct[i]-rms[i]) for i in NODES)
            checks.append(dict(key=args[0],profile=args[3],C=args[4],freq=t["freq"],V=t["V"],
                 edge=t["edge"],dc=t["dc"],peak_difference_mV=de*1e3,spectral_RMS_difference_mV=rmsdiff*1e3))
    require(len(records)==1764 and len(lengths)==168,"complete transfer sweep")
    original=read(HOME/"checks/regulator/PWM.csv")
    for x,y in zip(records,original,strict=True):
        require(x["key"]==y["key"] and x["profile"]==y["profile"] and
                all(abs(x[k]-float(y[v]))<1.e-8 for k,v in
                   [("freq","f"),("edge","edge"),("V","V"),("dc","dc"),("C","C"),("X_Vus","X_Vus"),
                    ("U151.12_lo","Xmin"),("U151.12_hi","Xmax"),("Y_lo","Ymin"),("Y_hi","Ymax")]),
                "independent common paths")
    sns=max(float(t["max_rise_V"]) for t in read(OUT/"switch.csv") if t["pin"]=="U152.SNS")
    # The 4.55 V value is the converter input criterion. Preserve it
    # as a counterexample if used indiscriminately at R160 during PWM.
    # Also require a tighter lower limit *at R160*. Bound the DC feed
    # using the long loaded path all the way to U151 plus return loss.
    # U152.9 is upstream of U151.12. R160's own tail draws at most
    # 5.7 V / (6311 + 922) ohm. Check its loss within the 5 mV reserve.
    snsrows=[t for t in read(OUT/"switch.csv") if t["pin"]=="U152.SNS"]
    fall=max(float(t["max_fall_V"]) for t in snsrows)
    require(len(snsrows)==8 and fall<sns and sp.nets["R160"]["2"]=="3V3_ISO_SNS","divider")
    loads=[t for t in read(OUT/"load.csv") if t["in_stress_profile"]=="True"]
    require(len(loads)==288,"DC cases")
    pickup=4.60
    highest=0.
    for temp,stack in product((-40,125),("E912","7628B","trial200","trial203")):
        spur,=sp.tree(sp.geo,"3V3_VIN","U152.9",["R160.1"],temp,temp>=100,stack)
        highest=max(highest,sum(t[2] for t in spur))
    # Charge of C162 is covered in the prior ramp. Include an extra
    # 10 mA across the entire R160 feed here, including its shared leg.
    path_loss=.010*highest*.001
    require(path_loss<.005 and min(float(t["U151_V"]) for t in loads)-path_loss>=pickup,
            ("loaded R160 floor",path_loss))
    startup=read(OUT/"restart.csv")
    require(min(float(t["reserve_ms"]) for t in startup)>0 and min(float(t["timeout_ms"])for t in startup)>=140,
            "isolated startup")
    bounds=[]
    early=min(t["R160.1_lo"] for t in records)
    for label,dc,dv,trip in [("initial ramp before PWM",4.55,0.,sns),
            ("extra stress, early PWM and new pickup at converter floor",4.55,early,sns),
            ("falling SNS while PWM runs at converter floor",4.55,early,fall),
            ("rising SNS during PWM at R160 requirement",pickup,early,sns),
            ("falling SNS during PWM at R160 requirement",pickup,early,fall)]:
        bounds.append(dict(stage=label,mean_V=dc,excursion=round(dv,12),offset_V=.036,
            wire_extra_mV=1000*path_loss,max_threshold_V=trip,reserve_mV=(dc+dv-.036-trip)*1000))
    require([r["reserve_mV"]>0 for r in bounds]==[True,False,True,True,True],"SNS stress")
    table(OUT/"PWM-pickup.csv",bounds)
    table(OUT/"PWM-floor.csv",[
        dict(stack=r["stack"],condition="operating" if r["permitted_sequence"]=="True" else "recharge overlap",
             applied_V=r["vin_V"],digital_A=r["digital_A"],U151_floor_V=r["U151_V"],
             spur_extra_mV=path_loss*1000,SNS_feed_floor_V=float(r["U151_V"])-path_loss,
             reserve_mV=(float(r["U151_V"])-path_loss-pickup)*1000)
        for r in loads])
    margin=[]
    # Full 4.55–5.10 V DC interval, plus the tighter R160 test. Add 30 mV for return, 5 mV for
    # loading of the sense branches and 1 mV for numerical differences.
    for tag,minimum,maximum in [("U403.3",.90,6.50),("U152.10",0.,5.70),("R160.1",sns,5.70),
                                ("R164.1",0.,5.70),("U151.12",3.50,36.),("U151.13",3.50,36.)]:
        low=min(t[tag+"_lo"] for t in records)
        high=max(t[tag+"_hi"]for t in records)
        a,b=(pickup if tag=="R160.1" else 4.55)+low-.036,5.10+high+.036
        margin.append(dict(contact=tag,min_AC=low,max_AC=high,low_V=a,high_V=b,
                lower_V=minimum,upper_V=maximum,reserve_V=min(a-minimum,maximum-b)))
    for n,r in (("PWM-spurs",records),("PWM-branches",lengths),("PWM-convergence",checks),("PWM-ports",margin)):
        table(OUT/(n+".csv"),r)
    print("Pin extrema",[(q["contact"],q["low_V"],q["high_V"],q["reserve_V"]) for q in margin])
    print("Checks",len(checks),max(q["peak_difference_mV"] for q in checks),max(q["spectral_RMS_difference_mV"] for q in checks))
    require(len(checks)>=42 and all(q["peak_difference_mV"]<.2 and q["spectral_RMS_difference_mV"]<.5 for q in checks),
            "edge or Fourier convergence")
    require(all(q["reserve_V"]>0 for q in margin),"pin guard")
    print("PASS 3V3_VIN taps",len(records))

if __name__=="__main__":main()
