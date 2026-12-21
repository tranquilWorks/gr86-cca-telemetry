"""Stress remote capacitance partition and solve the bus a second way.

Use the same measured-node current envelope, ESR/ESL and controlled plant.
The KCL solve keeps the local source voltage as an unknown. Every branch
capacitor and switch remains at its own port.
"""
from argparse import ArgumentParser
from csv import DictReader
from tempfile import TemporaryDirectory
from parasitic import tracks,shifted,t,s,batches,digest
from report import HERE,require,table
from tracking import instrument


def profiles():
    # 2.91 uF rounds below 10u x 0.95 x 0.85 x 0.90215 x 0.40.
    # Put all five 100n capacitors at the socket for one upper charge test.
    # Other legs take the remaining charge, never changing the sum.
    return [
        ("proportional",None),
        ("nominal",tuple(38.*q/60.9 for q in (28.4,22.,10.5))),
        ("C801-low",(19.59,15.50,2.91)),
        ("C201-heavy",(25.00,10.09,2.91)),
        ("C204-heavy",(12.00,23.09,2.91)),
        ("C801-heavy",(12.00,9.62,16.38)),
        ("C801-dry",(26.,11.5,.5)),
        ("severe",(10.,8.,2.))]


def options():
    for name,allocation in profiles():
        yield name,allocation,None
    for major in (0,1,2,3):
        for extreme in (False,True):
            low=8.5 if extreme else 11.
            split=tuple((53.-3.*low if major==k else low)/53. for k in range(4))
            name=("coincident-" if extreme else "local-")+("155","156","157","179")[major]
            yield name,(19.59,15.50,2.91),split


def commands(active,allocation,split):
    profiles=[(k,v if allocation is None else v|dict(cb=sum(allocation))) for k,v in t.select(active)]
    if split:
        profiles=[(k,v|dict(cs=53.,cap_split=split)) for k,v in profiles]
    values=tuple(p+5. for p in tracks())
    for row,line in shifted(profiles,19100.,values):
        fields=line.split()
        before=tuple(map(float,fields[29:32]))
        require(abs(sum(before)-row["remote_uF"])<1.e-8,"remote branch sum")
        remote=before if allocation is None else allocation
        fields[29:32]=map(str,remote)
        row.update(C201_group=remote[0],C204_group=remote[1],C801_group=remote[2])
        yield row," ".join(fields)


def transfer(info,m):
    # Solve KCL at C155. Each capacitor current flows through a coupled
    # branch impedance to that node. The card branch is parallel at C801
    # after adding the switch path and its 5 nH hypothesis.
    r,l,p,q=map(np.asarray,m)
    subset=np.array([1,2,3,5,6,7])
    local=[float(x)*info["local_uF"] for x in info["split"].split()]
    caps=np.array([info["C201_group"],info["C204_group"],info["C801_group"],*local[1:]])
    factors=np.array([1.,1.,1.,1.2,1.2,1.2])
    def calculate(z):
        series=(info["ESR_mOhm"]+z*info["ESL_nH"])*.001
        Z=r+z*l
        zd=factors*series+1./(z*caps)
        if info["SD_uF"]:
            sd=info["series_SD_ohm"]+z*.005+series+1./(z*info["SD_uF"])
            zd[2]=sd*zd[2]/(sd+zd[2])
        A=np.ones((7,7),dtype=complex)
        A[0,0]=1./(1.2*series+1./(z*local[0]))
        A[1:,0]=-1.
        A[1:,1:]=Z[np.ix_(subset,subset)]+np.diag(zd)
        answer=np.linalg.solve(A,np.r_[1.,-Z[subset,0]])
        current=np.zeros(8,dtype=complex)
        current[0]=1.
        current[subset]=answer[1:]
        terminals=answer[0]+(p+z*q)@current
        ff=z*info["parallel_top_ohm"]*info["Cff_pF"]*1.e-6
        return complex(terminals[0]),complex((terminals[2]+ff*terminals[3])/(1.+ff))
    return calculate


def loop(row):
    mult=row["copper_scale"]
    duty=row["topA_weight"]
    h=row["source_mesh_mm"]
    m=s.matrices(row["series_mOhm"]*.001,row["shape"],row["sheet_scale_or_line_nH_mm"],mult,duty,h)
    z=s.pickup.read("3V3_SOURCE",s.SOURCE,h,"mOhm")
    load=row["high_A"]
    drop=(z[0][5]*duty+z[0][7]*(1-duty))*mult*.001*load+row["FB_error_V"]
    scale=.9 if row["T_path_C"]<0 else 2.
    v=row["ref_V"]+drop+load*(row["LS_ohm"]-.061*scale)
    y=row["vin_V"]+load*(row["LS_ohm"]-.061*scale-row["HS_ohm"]+.093*scale)
    r,_=s.linearize(dict(row,ref_V=v,vin_V=y),load,300,ports=transfer(row,m))
    r["Ton_margin_us"]-=.060
    return dict(row,**r,ac=s.loop_ok(r) and r["ILmax_A"]<2.9)


def tests():
    data=[]
    with TemporaryDirectory() as tmp:
        exe=s.build(tmp,instrument(s.pulsed()))
        for name,allocation,split in options():
            waves=[z for batch in batches(commands(False,allocation,split),5) for z in s.motion(exe,batch)]
            refs=[item for item in waves if item["SD_uF"]>0]
            require(refs,"connected card witnesses")
            ac=[row for row,_ in commands(True,allocation,split)]
            loops=[loop(row) for row in ac]
            if allocation is None:
                for row,probe in zip(ac,loops,strict=True):
                    ref=s.ac(row)
                    require(all(abs(ref[k]-probe[k])<1e-8 for k in t.LOOP),"KCL cross-check")
            op=allocation or ("mixed",)*3
            row=dict(trial=name,C201_uF=op[0],C204_uF=op[1],C801_uF=op[2],
                     local_uF=" ".join(f"{53.*v:.3f}" for v in split) if split else "mixed")
            for tag,sub,flag,metrics in (("step",waves,"all_pads",t.DYNAMIC),("ac",loops,"ac",t.LOOP),
                                        ("card",refs,None,("minimum7","minimum8","lat7","lat8","off7","off8"))):
                row[tag+"_sha256"]=digest(sub)
                row[tag+"_count"]=len(sub)
                row[tag+"_misses"]=sum(not z[flag] for z in sub) if flag else sum(
                    min(z[k]-(3.11605 if k.startswith("minimum") else 0.) for k in metrics)<=0 for z in sub)
                for k in metrics:
                    low=min(sub,key=lambda value:value[k])
                    row[k]=low[k]
                    row[k+"_id"]=low["id"]
            print(name,*(row[k] for k in ("step_misses","ac_misses","card_misses",
                  "low_mV","high_mV",*t.LOOP,"lat8","off8","minimum8")),flush=True)
            data.append(row)
    return data


def readback():
    with (HERE/"remote-partition-HOLD.csv").open() as f:
        rows=list(DictReader(f))
    with (HERE/"comp-pressure-HOLD.csv").open() as f:
        matches=[r for r in DictReader(f) if r["trial"]=="wire+5"]
    require(len(matches)==1 and rows[0]["trial"]=="proportional","reference")
    base=matches[0]
    require(all(abs(float(base[k])-float(rows[0][k]))<1e-6 for k in t.LOOP+t.DYNAMIC),
            "instrumented and independent AC base checks")
    ids={key:{name for name,cfg in t.select(ac)} for key,ac in (("step",False),("ac",True))}
    for r,(name,allocation,local) in zip(rows,options(),strict=True):
        require(r["trial"]==name,"partition")
        c=(r["C201_uF"],r["C204_uF"],r["C801_uF"])
        require(c==tuple(format(v,".9g") for v in allocation) if allocation else c==("mixed",)*3,"branch charge")
        require(r["local_uF"]==(" ".join(f"{53.*v:.3f}" for v in local) if local else "mixed"),"local bank")
        for tag in ("step","ac","card"):
            count=int(r[tag+"_count"])
            require(len(r[tag+"_sha256"])==64 and 0<=int(r[tag+"_misses"])<=count,"digest")
            require(0<count<=len(ids["step"]) if tag=="card" else count==len(ids[tag]),"extrema witnesses")
        for k in (*t.DYNAMIC,*t.LOOP,"lat7","lat8","minimum7","minimum8","off7","off8"):
            require(r[k+"_id"] in ids["ac" if k in t.LOOP else "step"],"extremum source")
    required=[r for r in rows if r["trial"]!="severe"]
    require(len(required)==15 and all(
            int(r["step_misses"])==int(r["ac_misses"])==int(r["card_misses"])==0 and
            min(float(r[k]) for k in (*t.DYNAMIC,*t.LOOP,"lat7","lat8","off7","off8"))>0. and
            min(float(r[k]) for k in ("minimum7","minimum8"))>3.11605 for r in required),"branch allocation")
    require(any(r["trial"]=="severe" and int(r["step_misses"])>0 for r in rows),"20uF remote control")
    print("Branch partition extrema, acceptance slacks in mV, deg, dB, V",
          *(min(float(r[k]) for r in required) for k in (*t.DYNAMIC,*t.LOOP,"lat7","lat8","off7","off8")))


if __name__=="__main__":
    parser=ArgumentParser(description=__doc__)
    parser.add_argument("--write",action="store_true")
    parser.add_argument("--readback",action="store_true")
    args=parser.parse_args()
    require(not(args.write and args.readback),"mode")
    if not args.readback:
        import numpy as np
        table("remote-partition",tests(),args.write)
    readback()
