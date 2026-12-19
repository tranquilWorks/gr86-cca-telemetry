"""Challenge both charging branches against independently extracted copper.

critical.csv fixes 147 challenging (suite, source CSV row, operating corner)
keys ranked across earlier populations by rail, ripple and period margin.
Do not re-rank to discard marginal historical cases after a redesign.
"""
from collections import Counter
import os
from isolation import sets,work,HOME,read,require,run,pack,table,ThreadPoolExecutor

jobs=read(HOME/"tools/critical.csv")
require(len(jobs)==147 and len({tuple(r.values()) for r in jobs})==147,"coverage")


def sample(job):
    (gp,op),row=job
    s,i,k=row["suite"],int(row["line"]),row["corner"]
    issue=sets[s][i-2]
    c=float(issue["C_fraction"])
    cf=.2 if c<=.35 else 1.56 if c>=1.1 else .60
    dt=float(issue["dt_ns"])
    x=run(("critical",s,i,k,cf,dt,0,25,1,.96,.0052,100,0.),(gp,op))
    ok=(x["pass"] and x["floor_guard_mV"]>=0 and x["high_guard_mV"]>=0 and
        x["ripple_mV"]>=13 and x["short_ns"]>=1001+2*dt)
    return dict(GPS_ohm=gp,oil_ohm=op,guard=ok,**x)


def conditions():
    for a in (.38,.57,1.1):yield (a,.10)
    for a in (.018,.03,.050,.06,.08,.10,.125,.155,.17,.195,.22):yield (a,.10)
    for a in (.025,.06,.125,.16):
        for b in (.035,.07,.155):yield (a,b)


def both():
    from controls import switch_layout
    from isolation import parts
    with ThreadPoolExecutor(int(os.environ.get("JOBS",4))) as pool:
        for old in (True,False):
            switch_layout(parts,old)
            # Preserve all five earlier misses, including the joint 160/155
            # milliohm test. Sweep every registered point on the new layout.
            for opt in conditions():
                if old and opt[0]<.3 and opt!=(.16,.155):continue
                yield from (dict(layout="remote" if old else "local",**r)
                            for r in pool.map(sample,((opt,r) for r in jobs)))


if __name__=="__main__":
    result=list(both())
    target=work/"results/charge-path.csv"
    table(target,result)
    pack(target,"checks/regulator/charge-path.csv.gz")
    require(len(result)==30*147,"resistance sweep")
    for name in ("remote","local"):
        group=[r for r in result if r["layout"]==name]
        misses=[r for r in group if not r["guard"]]
        print(name,len(group),len(misses),*[round(min(r[k] for r in group),5)
            for k in ("floor_guard_mV","high_guard_mV","ripple_mV","short_ns")])
        if name=="remote":
            require(len(misses)==5 and Counter(r["GPS_ohm"] for r in misses)==Counter({.16:1,.38:1,.57:2,1.1:1}),
                    "charge path controls")
        else:
            require(not misses,misses[:1])
