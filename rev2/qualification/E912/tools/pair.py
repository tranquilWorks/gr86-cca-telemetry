"""Paired reproduction of the frequency miss including plate displacement, leakage and post-trip delay."""
from itertools import product
from isolation import parts,run,table,require
from controls import switch_layout
base=parts["R121"],parts["R124"]
require(base==(23700,8450),"BOM revision")
pairs=[]
for tag,v in (("prior",(21500,7870)),("selected",base)):
    switch_layout(parts,tag=="prior")
    parts["R121"],parts["R124"]=v
    for line,dt in product((1866,1867),(5.,2.5,1.25,.625,.3125)):
        x=run((tag,"main",line,"hot",.6,dt,0,25,1,.96,.0052,100,0.))
        x.update(guard_ns=1000+1+2*dt,spare_ns=x["short_ns"]-(1000+1+2*dt))
        if tag=="selected":
            require(x["pass"] and x["spare_ns"]>=0 and x["ripple_mV"]>=13
                    and x["low_V"]>=4.9005 and x["high_V"]<=5.0995,x)
        pairs.append(x)
table("checks/regulator/frequency-pair.csv",pairs)
require(pairs[5]["reason"]=="frequency" and pairs[5]["spare_ns"]==-1 and
        pairs[10]["spare_ns"]==pairs[15]["spare_ns"]==34,"guard reproduction")
print("period before/after",[(r["family"],r["line"],r["dt_ns"],r["short_ns"]) for r in pairs])
