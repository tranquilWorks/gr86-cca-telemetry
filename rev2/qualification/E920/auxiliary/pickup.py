"""Shared mesh reader and prior corner definitions for the fitted transfer tests."""
import csv
from functools import lru_cache
from itertools import product
from limits import LINK_MIN, LINK_MAX
from report import HERE,require

REMOTE="C201.1 C204.1 C801.1".split()

@lru_cache(maxsize=1)
def mesh():
    out={}
    with (HERE/'source-mesh-HOLD.csv').open() as f:
        for r in csv.DictReader(f):
            k=r["net"],r["port1"],r["port2"],float(r["mesh_mm"])
            require(k not in out,k)
            out[k]=r
    for (n,i,j,h),record in out.items():
        rev=out[n,j,i,h]
        for field in ("mOhm","sheet_nH"):
            require(record[field]==rev[field],"reciprocity")
    return out

def read(net,ports,h,field):
    rows=mesh()
    return [[float(rows[net,i,j,h][field]) for j in ports] for i in ports]

def settings():
    # Actual narrow and wide mesh. Extra L and the independent line
    # approximation stay visible even when a clock candidate fails.
    return (("sheet",1.),("sheet",2.),("sheet",4.),
            ("line",.05),("line",.2),("line",.4),("line",.75))

def command(t,sign,v=5.1,f=385.,coil=4.352,bank=8.,r=LINK_MIN,
            esr=.001,esl=.00025,p=.55,cf=323.4,dt=.010,**kwargs):
    return dict(temperature=t,vin=v,level=sign,freq=f,L=coil,card=bank,
                cff=cf,esr=esr,esl=esl,link=r,dt=dt,
                kind="simultaneous" if bank else "standby",source="C157.1",phase=p,
                pulses=1,hold=1000.,**kwargs)

def motions():
    # Worst low storage. R177 bypass retained as direct control. Cross
    # card load, copper, clock, temperature, ESL, ESR and step phasing.
    for (mode,k),link,clock,dc,esr,esl,phase,bank in product(
            settings(),(.092,LINK_MIN),(450.,490.,500.,550.,700.,775.),(-1,1),
            (.001,.01),(.00025,.002),(.10,.55),(8.,34.476)):
        label="bypass" if link<LINK_MIN else "cold"
        opts=command(-40,dc,f=clock,bank=bank,r=link,esr=esr,esl=esl,p=phase)
        yield label,opts,mode,k,.542
    for (mode,k),t,v,L,link,bank,dc,copper in product(
            (("sheet",1.),("sheet",2.),("line",.2),("line",.4)),
            (-40,125),(4.55,5.1),(4.352,8.16),(LINK_MIN,LINK_MAX),
            (0.,8.,12.,34.476),(-1,1),(.4,1.1)):
        opts=command(t,dc,v=v,coil=L,bank=bank,r=link,esr=.001 if dc<0 else .010,p=.55 if dc<0 else .1)
        yield "corners",opts,mode,k,copper
    for (mode,k),clock,dc,phase,esr in product(
            (("sheet",2.),("line",.2),("line",.4)),(450.,490.,500.,575.55,618.431372549,700.,775.),
            (-1,1),range(20),(.001,.010)):
        opts=command(-40,dc,f=clock,esr=esr,p=phase/20.)
        yield "phase",opts,mode,k,.542


    # Disturbances at U801 inrush and prior to an actual card insertion.
    # Entire 244 mA upstream current demand is applied in 100 ns. No
    # capacitor credit for the isolated side until power is established.
    for (mode,k),t,link,clock,dc,esr,phase,cb in product(
            (("sheet",2.),("line",.2),("line",.4)),(-40,125),(LINK_MIN,LINK_MAX),
            (450.,490.,500.,775.),(-1,1),(.001,.010),(.1,.5),(38.,94.848)):
        opts=command(t,dc,f=clock,r=link,esr=esr,p=phase,bank=0.,cb=cb)
        yield "inrush",dict(opts,kind="start-peak"),mode,k,.542 if t<0 else 1.

def curves():
    for (mode,k),t,link,bank,f,L,sign in product(
             settings(),(-40,125),(LINK_MIN,LINK_MAX),(0.,12.,34.476),
             (450.,490.,500.,700.,775.),(4.352,5.44,8.16),(-1,1)):
        opts=command(t,sign,v=4.55,f=f,coil=L,bank=bank,r=link,cf=336.6)
        yield "AC",opts,mode,k,1. if t>0 else .542
