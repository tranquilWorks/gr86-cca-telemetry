"""Couple the J701 three-wire measurement to other port loads, estimated wire and post-trim errors."""
from pathlib import Path
from itertools import product
import sys
from extract import load,rails
from results import HOME,fitted,read,table,pack,require

folder=HOME/"checks/sensors"
thermal=[r for r in read(folder/"thermal-ratio.csv") if r["network"]=="E912" and
         r["case"]=="drift" and r["endurance_stress"]=="False"]
parts,pins=fitted()
require(pins["J701"]["3"]=="OIL_SIG" and pins["J701"]["2"]=="GND","J701")
require(all(pins[f"J70{i}"]["1"]==pins["TP505"]["1"]==pins["R521"]["1"]=="OIL_5V" for i in range(1,5)),"excitation")
work=Path(sys.argv[1]).resolve()
g,_=load(work)
stacks={"design":{},"thin":dict(inner_scale=30/35,z=[0,.253,.433,1.087,1.267,1.520])}
copper=[]
for stack,(t,thin) in product(stacks,((25,False),(100,False),(125,True))):
    # Derive a voltage-transfer matrix. Each column drives one connector at
    # one ampere solely to extract mOhm. Superpose for arbitrary loads.
    for j in (1,2,3,4):
        loads={f"J70{i}.1":float(i==j) for i in range(1,5)}
        rails.LOADS={"OIL_5V":("R507.2",dict(loads,**{"TP505.1":0.,"R521.1":0.}))}
        v={s[2]:s[5] for s in rails.solve(g,t,thin,**stacks[stack])[0]}
        copper.append(dict(stack=stack,temp=t,one_amp=f"J70{j}",tp_mOhm=v["TP505.1"],exc_mOhm=v["R521.1"],
                port_mOhm=v["J701.1"],residual_mOhm=v["J701.1"]-v["R521.1"],fixture_mOhm=v["TP505.1"]-v["R521.1"]))
table(folder/"transfer.csv",copper)
worst=[max(abs(r["residual_mOhm"]) for r in copper if r["one_amp"]==f"J70{i}") for i in (1,2,3,4)]
print("R521.1 to J701.1 differential transfer",worst)
budget=[]
for r,span in product(thermal,(.76,.8)):
    available=.006*(span/.8)-float(r["allocated_ratio"])
    budget.append(dict(delta_K=r["delta_K"],span=span,after_electronics=available,
                     unbalanced_mV=available*4900/.94,balanced_loop_mV=available*4900/.44,
                     qualification="measure hot transducer and harness" if available>0 else "no remaining allowance"))
table(folder/"wiring-limits.csv",budget)
# One-way 15 ft (4.572 m). Include terminations separately. Resistivity and
# TC use the same exploratory copper values as the board. A separate return
# shift is imposed since the track-only graph cannot solve plane resistance.
rows=[]
for area,t,end,sensor,aux,shift in product((.326,.518,.823,1.31),(20,85,125),(.02,.05),(.0075,.01,.015,.025,.075),
                                          (0,1),(-.001,0.,.001)):
    if sensor>=.075 and aux:continue
    current=(.075-sensor)*aux
    port=(worst[0]*sensor+max(worst[1:])*current)*1e-3
    leg=.01724*(1+.00393*(t-20))*4.572/area+end
    # Include opposing signs and imbalance. An open/short is an invalid-input
    # test. 5.1 V / (13.7k at -0.2%) < 374 uA including the input divider.
    for p,gain in product((.90,1.1),repeat=2):
        ds=sensor*p*leg+port
        dg=sensor*gain*leg+shift
        error=max(abs((1-r)*dg-r*ds) for r in (.06,.94))
        for b in budget:
            if b["span"]!=.76:continue
            ratio=(error+1.1*leg*380e-6)/4.9
            total=.0057-b['after_electronics']+ratio
            rows.append(dict(delta_K=b["delta_K"],area_mm2=area,wire_C=t,contacts_per_leg_ohm=end,oil_A=sensor,
                     other_A=current,extra_ground_V=shift,plus_factor=p,return_factor=gain,leg_ohm=leg,board_V=port,
                     plus_V=ds,ground_V=dg,loom_only_ratio=ratio,remote_floor_V=4.9-ds-dg,combined_bound=total,
                     psi_at_span076=total*150/.76,meets_supply=ds+abs(dg)<=.095 and 4.9-ds-dg>=4.75,
                     meets_006=total<=.006,meets_0057=total<=.0057))
f=work/"oil-wiring.csv"
table(f,rows)
pack(f,folder/"oil-wiring.csv.gz")
summary=[]
for area,temp,amp in product((.326,.518,.823,1.31),(20,35,45,50,60),(.0075,.01,.015,.025,.075)):
    group=[r for r in rows if r['area_mm2']==area and int(r['delta_K'])==temp and r['oil_A']==amp]
    summary.append(dict(area_mm2=area,board_delta_K=temp,oil_A=amp,n=len(group),
                        peak_drop_mV=max(r["plus_V"]+abs(r["ground_V"]) for r in group)*1e3,
                        peak_ratio=max(r["combined_bound"] for r in group),
                        fails_supply=sum(not r["meets_supply"] for r in group),
                        fails_ratio=sum(not r["meets_0057"] for r in group)))
table(folder/"wiring.csv",summary)
print("loom cases",len(rows),"supported and adverse combinations",
      sum(not r["fails_ratio"] for r in summary),sum(bool(r["fails_ratio"]) for r in summary))
require(any(not r["fails_ratio"] for r in summary) and any(r["fails_ratio"] and not r["fails_supply"] for r in summary),"harness bounds")
