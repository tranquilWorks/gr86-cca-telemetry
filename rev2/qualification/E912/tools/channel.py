"""Cross-section tolerances at actual parallel USB runs. No copper edits or vendor process inference."""
import itertools
import csv
import io
import sys,os,subprocess
from collections import defaultdict
from pathlib import Path
from results import HOME,read,table,require,sha,output
work=Path(sys.argv[1]).resolve()
folder=HOME/"checks/lines"
# Use the same verified solver binary as extract.py. Keep all 280 adverse results.
require(sha(work/"readback/modes.cpp")==sha(HOME.parent/"modes.cpp"),"solver identity")
bylayer=defaultdict(list)
for r in read(folder/"parallel.csv"):
    if r["board"]=="E912" and r["trace"]=="USB_DP":
        require(r["neighbor"]=="USB_DM" and r["width1"]==r["width2"],r)
        bylayer[int(r["layer"])].append(r)
require({k:len(v) for k,v in bylayer.items()}=={0:2,3:2,5:3},"parallel coverage")
# Model copper etch as a width change with constant pitch. Include all four
# independent signs. The coupon is the nominal idealization. Actual runs
# use the measured pitches, including the narrow and wide breakouts.
def jobs():
    for label,l,h,t,d,back,w,nominal in (
            ("design",3,.160,.035,4.60,.574,.150,True),("7628B",3,.150,.030,4.60,.624,.150,True),
            ("203um-unchanged",3,.203,.030,4.40,.518,.150,True),
            ("203um-trial180",3,.203,.030,4.40,.518,.180,False),
            ("203um-trial175",3,.203,.030,4.40,.518,.175,False),
            ("bottom",5,.203,.070,4.40,1.2,.21,True),("top",0,.203,.070,4.40,1.2,.22,True)):
        pitch0={3:.380,5:.440,0:.450}[l]
        require(not nominal or all(abs(float(q["width1"])-w)<1.e-8 for q in bylayer[l]),label)
        positions=[("coupon",pitch0,0.)]
        for j,z in enumerate(bylayer[l]):
            positions.append(("parallel-"+str(j+1),float(z["width1"])+float(z["edge_gap_mm"]),float(z["overlap_mm"])))
        for (track,pitch,length),side,lid in itertools.product(positions,
                [.3505,1.] if l==3 else ([.1939,.3505,1.] if l==5 else [.2142,.3505,1.]),
                [back,1.2] if l==3 else [back]):
            for variant,etch,lam,weight,dk in (("nominal",0,0,0,0),("request",.005,.03,.05,.10),
                                             ("adverse",.012,.10,.10,.20),("precision",.002,.015,.025,.05)):
                corners=list(itertools.product((-1,1),repeat=4)) if variant in ("request","precision") else (
                        [(1,-1,1,1),(-1,1,-1,-1)] if variant=="adverse" else [(0,0,0,0)])
                for a,b,c,e in corners:
                    width=w+a*etch
                    gap=pitch-width
                    mesh=2
                    dims=(int(l==3),mesh,round(width,8),round(gap,8),h*(1+b*lam),t*(1+c*weight),d+e*dk,side,lid)
                    yield label,l,nominal,track,pitch,length,variant,dims

tasks=list(jobs())
groups={}
for *_,p in tasks:groups.setdefault(p,len(groups))
# Single parity plane is a symmetry boundary, the omitted reference case
# uses a remote open edge in the finite section. This omits via transitions.
def batch(decks):
    text="".join(" ".join(map(str,[i,*params]))+"\n" for params,i in decks.items())
    readings=subprocess.check_output([work/"readback/modes"],input=text,text=True,
                                      env=dict(os.environ,OMP_NUM_THREADS=os.getenv("JOBS","4")))
    vals={int(t["id"]):2*float(t["odd_ohm"]) for t in csv.DictReader(io.StringIO(readings))}
    require(sorted(vals)==list(range(len(decks))) and all(40<z<160 for z in vals.values()),"solver")
    return vals
values=batch(groups)
print("field cases",len(tasks),"unique",len(groups))
ret=[]
for label,l,same,track,pitch,length,variant,p in tasks:
    z=values[groups[p]]
    ret.append(dict(section=label,layer=l+1,as_routed=same,track=track,length_mm=length,pitch_mm=pitch,
                variant=variant,width=p[2],gap=p[3],core=p[4],t=p[5],Dk=p[6],side=p[7],opposite=p[8],
                Zdiff=z,within_81_99=81<=z<=99,spare_ohm=min(z-81,99-z)))
table(folder/"process.csv",ret)
summary=[]
extreme={}
for section in sorted({r["section"] for r in ret}):
    for variant in ("nominal","request","adverse","precision"):
        for kind in ("coupon","parallel"):
            ids=[i for i,r in enumerate(ret) if r["section"]==section and r["variant"]==variant and r['track'].startswith(kind)]
            values=[ret[i]["Zdiff"] for i in ids]
            summary.append(dict(section=section,test=variant,kind=kind,cases=len(ids),minimum=min(values),
                            maximum=max(values),misses=sum(not 81<=z<=99 for z in values),
                            within_with_1ohm=sum(82<=z<=98 for z in values)))
            if variant in ("request","precision"):
                for f in (min,max):
                    j=ids[values.index(f(values))]
                    extreme[j]=tasks[j][-1]
fine={(p[0],3,*p[2:]):0 for p in extreme.values()}
fine={k:i for i,k in enumerate(fine)}
sol=batch(fine)
retest=[]
for j,p in extreme.items():
    z=sol[fine[(p[0],3,*p[2:])]]
    retest.append(dict(index=j,**ret[j],mesh3=z,mesh_delta_ohm=z-ret[j]["Zdiff"]))
table(folder/"mesh.csv",retest)
table(folder/"steps-impedance.csv",summary)
for r in summary:
    if r["test"]=="precision":print(r["section"],r["kind"],round(r["minimum"],3),round(r["maximum"],3),r["misses"])
require(any(r["misses"] for r in summary if r["test"]=="adverse"),"control")

def verify():
    require(len(tasks)==2835 and len(groups)==2030 and len(summary)==56,"section coverage")
    # Confirm the current thin-core stack option and laminate requirements on both
    # meshes. Preserve the thick-core and relaxed outer tolerance counterexamples.
    tests=[]
    for section,variant in (("design","request"),("7628B","request"),("bottom","request"),
                            ("top","precision"),("203um-trial180","request"),("203um-trial175","request"),
                            ("203um-unchanged","precision"),("top","request")):
        current=[r["Zdiff"] for r in ret if r["section"]==section and r["variant"]==variant]
        second=[r["mesh3"] for r in retest if r["section"]==section and r["variant"]==variant]
        error=max(abs(r["mesh_delta_ohm"]) for r in retest if r["section"]==section and r["variant"]==variant)
        require(len(current)>=144 and len(second)==4 and error<.50,section)
        low=min(current+second)
        high=max(current+second)
        off=sum(not 81<=z<=99 for z in current+second)
        support=(section,variant) not in (("203um-unchanged","precision"),("top","request"))
        require((off==0)==support and (not support or (low>=81.5 and high<=98.5)),(section,low,high))
        tests.append(dict(section=section,width_held=not section.startswith("203um-trial"),tolerance=variant,
                     sections=len(current),mesh_checks=len(second),max_change_ohm=error,
                     minimum_ohm=low,maximum_ohm=high,rejections=off,within_model=support,
                     signed_process_required=True))
    table(folder/"process-gates.csv",tests)
verify()
