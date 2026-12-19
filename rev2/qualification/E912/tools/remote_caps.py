"""Use native pad connectivity to calculate the series impedance shared by the four remote MLCCs."""
import math
from pathlib import Path
import sys
import heapq
import itertools
from itertools import product
import numpy as np
from results import HOME,fitted,table,require
from extract import rails,load

chips=("C401.1","C1401.1","C1402.1","C1408.1")
stacks={"E912":(1,rails.Z),"7628B":(30/35,[0,.253,.433,1.087,1.267,1.52]),
        "trial200":(30/35,[0,.253,.483,1.037,1.267,1.52]),"trial203":(30/35,[0,.253,.486,1.034,1.267,1.52])}


def tree(geo,net,source,loads,T,minimum,stack):
    f,z=stacks[stack]
    graph=rails.network(geo,net,T,minimum,inner_scale=f,z=z)
    # Shortest positive copper path as in rails.solve. Keep order for common branches.
    q=[(0,0,source,[])]; paths={}; index=itertools.count(1)
    while q:
        cost,_,i,branch=heapq.heappop(q)
        if i in paths:continue
        paths[i]=branch
        for j,(ohm,k) in graph[i].items():
            if isinstance(i,str) or isinstance(j,str):length=0.
            else:length=math.hypot(i[0]-j[0],i[1]-j[1],z[i[2]]-z[j[2]])
            if j not in paths:heapq.heappush(q,(cost+ohm,next(index),j,branch+[(i,j,ohm,length)]))
    return [paths[k] for k in loads]


def extract(work):
    geo,_=load(work)
    parts,pins=fitted()
    for c in chips:
        require(pins[c[:-2]]=={"1":"GPS_5V_IN" if c.startswith("C4") else "5V_SOURCE" if c=="C1401.1" else "+5V","2":"GND"},c)
    require(parts["R128"]["MPN"]=="WSL1206R0200FEA" and parts["R401"]["MPN"]=="CRCW06030000Z0EA","20 mOhm link and jumper")
    data=[]
    for stack,(T,corner) in product(stacks,((-40,False),(25,False),(100,True),(125,True))):
        prefix,local=tree(geo,"5V_SOURCE","L121.2",["R128.1",chips[1]],T,corner,stack)
        paths=tree(geo,"+5V","R128.2",["R401.1",*chips[2:]],T,corner,stack)
        last,=tree(geo,"GPS_5V_IN","R401.2",[chips[0]],T,corner,stack)
        paths[0]+=last
        paths=[prefix+p for p in paths]
        paths.insert(1,local)
        for i,j in product(range(4),repeat=2):
            common=[e for e in paths[i] if e in paths[j]]
            require((common or i==1 or j==1) and common==paths[i][:len(common)]==paths[j][:len(common)],"branched tree")
            data.append(dict(stack=stack,T=T,low_copper=corner,sink=chips[i],source=chips[j],
                             mOhm=round(sum(e[2] for e in common),6),mm=round(sum(e[3] for e in common),6)))
    require(len(data)==256,"path coverage")
    table(HOME/"checks/power/remote.csv",data)
    for k in chips:
        self=[r for r in data if r["sink"]==r["source"]==k]
        print(k,"mOhm",min(r["mOhm"] for r in self),max(r["mOhm"] for r in self),"max mm",max(r["mm"] for r in self))
    return data


def corners():
    # Shunt path screening values in milliohms and nH/mm. ESR and returns
    # are independent budgets to be confirmed by measured complex impedance.
    for label,T,st,link,iso,own,ground,k,ls in [
        ("cold0",-40,"E912",0.,0.,1.,0.,0.,0.),
        ("cold",-40,"E912",.5,2.,2.,1.,.15,.5),
        ("typ",25,"E912",1.,10.,4.,3.,.35,1.),
        ("hot",100,"7628B",2.,20.,8.,7.,.55,2.),
        ("warm0",125,"trial203",5.,40.,20.,10.,0.,0.),
        ("warm",125,"trial203",5.,40.,20.,10.,.20,2.),
        ("highL",125,"trial200",5.,40.,20.,10.,1.,4.),
        ("highQ",-40,"E912",0.,0.,1.,0.,1.,.5)]:
        yield label,T,st,link,iso,own,ground,k,ls


def matrices(data,row,legacy=False,zero=False,damping=None):
    label,T,st,link,iso,own,ground,k,ls=row
    selected=[t for t in data if t["stack"]==st and int(t["T"])==T]
    require(len(selected)==16,"network")
    def matrix(key):
        return np.array([float(r[key]) for r in selected]).reshape((4,4))
    require((not legacy or not zero) and (damping is None or not(legacy or zero)),"layout mode")
    # Select the previous 0..5 mOhm range only on the previous layouts.
    # On the new layout, span 18..23 mOhm including end-of-life joints.
    if not legacy and not zero:
        link=damping if damping is not None else 18.+link
        require(18.<=link<=23.,"R128")
    # R128 sees three currents. C1401 now returns directly to L121.2,
    # with a separate ground barrel. R401 sees only C401.
    R=(matrix("mOhm")+(link+ground)*np.outer([1,0,1,1],[1,0,1,1])+np.eye(4)*own+np.diag([iso,ground,0.,0.]))*.001
    if legacy:R=(matrix("mOhm")+link+ground+np.eye(4)*own+np.diag([iso,0.,0.,0.]))*.001
    L=matrix("mm")*k+np.eye(4)*ls
    for mat in (R,L):require(np.linalg.eigvalsh(mat)[0]>0. or not mat.any(),label)
    return R,L

if __name__=="__main__":
    rows=extract(Path(sys.argv[1]).resolve())
    for c in corners():matrices(rows,c)
