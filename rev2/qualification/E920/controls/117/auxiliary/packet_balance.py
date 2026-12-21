"""Retain burst controls, component margin, preload and startup cost side by side."""
from collections import defaultdict
from hashlib import sha256
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory
from subprocess import run
from concurrent.futures import ProcessPoolExecutor
from argparse import ArgumentParser
from packet import source,one,stimulus_packet,batches
from limits import C_MAX,PROTECTION_A
from report import require,table

# Ratio of the lower effective C to nominal in the existing local bank.
# A supplemental capacitor with the same differential and tolerance law
# incurs at least nominal x 1.265 of peak startup C. Keep an optimistic
# zero-bias-loss comparison in parallel.
ATTENUATION=40./66.1
VHI=3.46

def samples():
    number=0
    for peak,vin,c,load in product((.70,1.),(4.55,4.75,4.85,4.95),
            (40.,45.,50.,55.,60.,65.,70.,80.,100.,120.,150.),
            (.004,.014,.024,.044,.084,.124,.164,.204,.244,.304,.404,.504)):
        for f,t,e,h in product((490.,775.),(-40,125),(.001,.010),(.00025,.002)):
            yield stimulus_packet(number,t,vin,f,8.16,e,h,peak,load,cs=c)
            number+=1


def assess(exe,jobs,write):
    groups=defaultdict(list)
    cases=list(samples())
    with ProcessPoolExecutor(jobs) as pool:
        for result in pool.map(one,((exe,b) for b in batches(cases,64))):
            for d in result:
                groups[d["minimum_peak_A"],d["Vin"],d["source_uF"],d["load_A"]].append(d)
    out=[]
    for (p,v,cs,base),rows in groups.items():
        require(len(rows)==16,"missing burst vertex")
        local=min(rows,key=lambda r:r["local_guard_mV"])
        remote=min(r["remote_guard_mV"] for r in rows)
        plus=base-.004
        extra=(cs-40.)*1.265/ATTENUATION
        # Intended lower-current benefit from this added preload cannot be
        # charged against the original maximum load budget. Retain it all.
        def margin(c_high):
            i=.250+PROTECTION_A+plus+c_high*.001*VHI
            return (.930-.1005-.001-i*VHI/(.80*4.55))*1000.
        ideal=margin(C_MAX+cs-40.)
        physical=margin(C_MAX+extra)
        post=(.930-.1005-.022606-.001-(.250+PROTECTION_A+plus)*VHI/(.8*4.55))*1000.
        M=.69 if p==.70 else .42
        f=M*VHI*1000./4.352
        digest=sha256()
        for r in rows:
            digest.update((",".join(f"{x:.10g}" if isinstance(x,float) else str(x) for x in r.values())+"\n").encode())
        out.append(dict(minimum_peak_A=p,Y_v=v,source_uF=cs,extra_A=plus,nominal_extra_uF=extra/1.265,
            expected_upper_uF=C_MAX+extra,heat_mW=1000.*plus*VHI,extra_mJ_180ms=180.*plus*VHI,
            samples=len(rows),miss=sum(min(d["local_guard_mV"],d["remote_guard_mV"])<0 for d in rows),
            local_mV=local["local_guard_mV"],remote_mV=remote,worst_id=local["id"],
            ideal_extra_headroom_mA=ideal,high_capacitance_headroom_mA=physical,
            after_charge_budget_mA=post,minimum_4p352kHz=f,low_control_kHz=490.-f,
            qualified_locked_kHz=554.4-f,hash=digest.hexdigest()))
    table("sync-balance",out,write)
    summary=[]
    for p,v in product((.7,1.),(4.55,4.75,4.85,4.95)):
        fit=[r for r in out if r["minimum_peak_A"]==p and r["Y_v"]==v and not r["miss"]]
        winner=max(fit,key=lambda d:d["high_capacitance_headroom_mA"])
        summary.append(dict(preload_only_mA=min((r["extra_A"]*1000 for r in fit if r["source_uF"]==40.),default=""),
               storage_only_uF=min((r["source_uF"] for r in fit if r["extra_A"]<1e-6),default=""),**winner))
    table("sync-balance-limits",summary,write)
    for d in summary:
        print(d["minimum_peak_A"],d["Y_v"],d["preload_only_mA"],d["storage_only_uF"],
                       d["source_uF"],d["extra_A"],d["high_capacitance_headroom_mA"])
    require(not any(d["high_capacitance_headroom_mA"]>=0 and d["low_control_kHz"]>=0
                    for d in summary if d["Y_v"]==4.55),"new passive mitigation exists")


if __name__=="__main__":
    a=ArgumentParser(description=__doc__)
    a.add_argument("--jobs",type=int,choices=range(1,6),default=2)
    a.add_argument("--write",action="store_true")
    opts=a.parse_args()
    with TemporaryDirectory() as d:
        exe=Path(d)/"balance"
        src=exe.with_suffix(".cpp");src.write_text(source())
        run(["g++","-O3","-std=c++17","-ffp-contract=off",src,"-o",exe],check=True)
        assess(exe,opts.jobs,opts.write)
