"""Independent ngspice challenge of RUN, the enable divider and the discharge gate.

Use a bounded source and a continuous threshold surrogate for Q153. This is
a sequencing check, not a supplier transistor or converter model.
"""
from concurrent.futures import ThreadPoolExecutor
from itertools import product
from pathlib import Path
import os
import re
import subprocess
import tempfile
from results import HOME,require,fitted,table

p,n=fitted()
require(n["R159"]=={"1":"/Power_3V3/RUN","2":"3V3_ENABLE"} and
        n["U151"]["11"]==n["R166"]["2"]==n["R167"]["1"]=="3V3_BUCK_ENABLE" and
        n["Q152"]["1"]==n["Q153"]["3"]==n["R164"]["2"]=="3V3_DISCHARGE_GATE","gate nets")
require(p["R166"]["MPN"]=="CRCW06032K20FKEA" and p["R167"]["MPN"]=="CRCW06034K70FKEA" and
        p["R159"]["MPN"]=="CRCW06031K00FKEA" and p["R164"]["MPN"]=="CRCW06036K80FKEA" and p["U154"]["MPN"]=="MAX811MEUS+T","gate parts")

def case(args,*,independent=None,stop=650):
    nom,r164,ce,opened,slow,corner,leak,vg,ciss,tc,step,*spread=args
    mgrade=nom in (2200,3010)
    # Ground below logic reference raises Q153 Vgs. Simulate physical Q152
    # source at the same remote return as Q153. Keep the retained input at
    # 3.5 V through the test. Also screen complete loss separately in restart.
    low=.30
    high=(4.501-1.5 if mgrade else .8*4.65) if slow else 5.10
    gnd=-.050 if leak>0 else .050
    feed=4.65 if corner>0 else 3.5
    en_uA=-.1 if leak>0 else .3
    bleed_uA=10*leak
    if independent is not None:
        gnd,feed,en_uA,bleed_uA=independent
    source=(800 if mgrade else 500) if slow else 6000
    sink=50 if slow else 1200
    series,lower,up=spread[:3] or (corner,-corner,corner)
    resistance=1000*(1+.033*series)
    drift=.0025 if nom==4990 else .0092 if nom in (5110,3010) and len(spread)!=4 else .033
    top=nom*(1+drift*corner)
    bot=(4700 if nom==2200 else 5110 if nom==3010 else nom)*(1+(.0092 if nom==3010 else drift)*lower)
    gain=1.0e-6 if opened else 1.
    # The upper bound branch adds 100 pF for the long 3V3_ENABLE run.
    deck=f"""Gate handoff
Vrun raw 0 PWL(0 {low} 10u {low} 10.02u {high} 85u {high} 85.02u {low})
Vstrength control 0 PWL(0 1 85u 1 85.02u {gain})
Vreturn ret 0 {gnd}
Vbias hold 0 {feed}
Boutput 0 drv I=v(control)*max(-{sink}u,min({source}u,(v(raw)-v(drv))/40))
Cout drv 0 20p
R159 drv near {resistance}
Rtrace near far 1
Ctrace near 0 100p
R166 near en {top}
R167 en 0 {bot}
Cen en 0 {ce}p
Ien en 0 {en_uA}u
Igate ret far {leak}u
Cgs far ret {ciss}p
Cgd far discharge {34 if ciss<500 else 100}p
* Drain conductance spans 1/50 Mohm ... 1/0.5 ohm around VGS(th).
* At VGS=Vth this gives 250 uA at VDS=Vth by construction.
Bchannel discharge ret I=v(discharge,ret)*(2e-8+min(2,250u/{vg}*exp(min(12,(v(far,ret)-{vg})/.035))))
R164 hold discharge {r164*(1+.033*up)}
C152gate discharge ret {tc}p
I152 discharge ret {bleed_uA}u
Bremote vg 0 V=v(far,ret)
Bbleed vb 0 V=v(discharge,ret)
.option method=gear reltol=.0002
.tran {step}n {stop}u 0 {step}n
.meas tran emax FIND v(en) AT=84u
.meas tran entry WHEN v(en)=1.425 RISE=1
.meas tran cutoff WHEN v(en)=.9 FALL=1
.meas tran inhibit WHEN v(vb)=.30 FALL=1
.meas tran release WHEN v(vb)=.30 RISE=1
.meas tran strong WHEN v(vb)=2.5 RISE=1
.meas tran peak MAX v(vg) FROM=10u TO=85u
.meas tran endgate FIND v(vg) AT={stop}u
.meas tran enden FIND v(en) AT={stop}u
.meas tran bleed FIND v(vb) AT={stop}u
.end
"""
    with tempfile.TemporaryDirectory() as tmp:
        f=Path(tmp)/"gate.cir"
        f.write_text(deck)
        t=subprocess.run([os.environ["NGSPICE"],"-b",f],capture_output=True,text=True,timeout=20)
    require(t.returncode==0 and "aborted" not in t.stderr.lower(),(args,t.stderr[-240:]))
    m={k:float(v) for k,v in re.findall(r"^(emax|entry|cutoff|inhibit|release|strong|peak|endgate|enden|bleed)\s*=\s*([-0-9.eE+]+)",t.stdout,re.M)}
    ok=len(m)==10
    overlap=0
    if ok:
        overlap=max(0.,m["inhibit"]-m["entry"],m["cutoff"]-m["release"])*1e6
        ok=(m["emax"]>1.65 and m["endgate"]<.40 and m["enden"]<.9 and 2.5<m["peak"]<8 and
            m["bleed"]>=2.5 and overlap<.1 and m["strong"]-85.e-6<=500.e-6)
    return dict(divider_ohm=nom,upper_bound=drift,R164=r164,R159_actual=resistance,upper_actual=top,lower_actual=bot,pull_sign=up,grade="M" if mgrade else "T",Cen_pF=ce,high_Z=opened,limited=slow,corner=corner,leak_sign=leak,Q153_Vth=vg,Cgs_pF=ciss,
                Q152_pF=tc,step_ns=step,source_uA=source,sink_uA=sink,ground_V=gnd,**m,overlap_us=overlap,passes=ok)


def challenges():
    for x in product(((330000,4700,60),(22000,4700,60),(10000,2200,100),
                      (4990,2200,100),(4990,2200,60),(4990,2200,25),(5110,2200,100),(5110,2200,60),(5110,2200,25),
                      (3010,10000,100),(3010,10000,60),(3010,10000,25),
                      (2200,6800,100),(2200,6800,60),(2200,6800,25)),(True,False),
                      (True,False),(-1,1),(-1,1),(.4,1.),(305,2700),(130,1500)):
        yield (*x[0],*x[1:],100)
        if x[0][0] in (22000,4990,5110,2200,3010):yield (*x[0],*x[1:],25)
        # Challenge the earlier 0.92% 3k01/5k11 attempt again with
        # a 3.3% upper leg, including the 25 ns integration.
        if x[0][0]==3010:
            for step in (100,25):yield (*x[0],*x[1:],step,x[3],-x[3],x[3],True)
        # Independently reverse all three passive signs at maximum EN loading.
        # The base run already includes one of these eight cells for each top sign.
        if x[0]==(2200,6800,100):
            for spread in product((-1,1),repeat=3):
                if spread!=(x[3],-x[3],x[3]):yield (*x[0],*x[1:],25,*spread)


if __name__=="__main__":
    with ThreadPoolExecutor(max_workers=int(os.environ.get("JOBS",4))) as pool:
        data=list(pool.map(case,challenges()))
    table(HOME/"checks/power/gates.csv",data,columns=list(dict.fromkeys(k for r in data for k in r)))
    for val in (330000,22000,10000,4990,5110,3010,2200):
        rows=[r for r in data if r["divider_ohm"]==val]
        bad=[r for r in rows if not r["passes"]]
        print(val,len(rows),len(bad),max(r["overlap_us"] for r in rows),bad[:1])
        if val==2200:
            require(len(rows)==1664 and not bad and max(r["overlap_us"] for r in rows)<.1,"M-grade timing")
        elif val==3010:
            for bound,miss in ((.0092,48),(.033,240)):
                sample=[r for r in rows if r["upper_bound"]==bound]
                require(len(sample)==768 and sum(not r["passes"] for r in sample)==miss,"3k01 control")
        elif val not in (4990,5110):
            require(len(bad)=={330000:96,22000:24,10000:4}[val],"timing controls")
        else:require(len(rows)==768 and not bad,"gate transient")
