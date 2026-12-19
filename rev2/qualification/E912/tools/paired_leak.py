"""Replay the complete elevated feedback drift matrix on both resistor choices."""
from isolation import parts,run,exercise,require,table,pack,work,read,ThreadPoolExecutor,os
from collections import Counter
from controls import switch_layout
base=parts["R121"],parts["R124"]
require(base==(23700,8450),"BOM revision")
trials=[t for t in exercise() if t[0]=="leak" and t[10]>.0052]
require(len(trials)==720,"stress coverage")
paired=[]
for tag,values in (("prior",(21500,7870)),("selected",base)):
    switch_layout(parts,tag=="prior")
    parts["R121"],parts["R124"]=values
    with ThreadPoolExecutor(int(os.environ.get("JOBS",4))) as pool:
        a=list(pool.map(run,trials))
    count=Counter((r["fb_error"],r["reason"]) for r in a if not r["pass"])
    print(tag,len(a),count,"min and max",min(r["low_V"] for r in a),max(r["high_V"] for r in a))
    if tag=="prior":
        require(count=={(.0092,"rail"):10,(.0072,"rail"):1},"earlier negative controls")
    else:
        require(not count and all(r["ripple_mV"]>=13 and r["low_V"]>=4.9005 and r["high_V"]<=5.0995 and
            r["short_ns"]>=1001+2*r["dt_ns"] for r in a),"elevated drift guard")
    paired.extend(dict(design=tag,**r) for r in a)
f=work/"results/paired-leak.csv"
table(f,paired)
pack(f,"checks/regulator/paired-leak.csv.gz")
