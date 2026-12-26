"""Positive and negative terminal transformations for the 17-capacitor trial."""
import meshing as h
import model as m
import numpy as np
from dataclasses import dataclass
from functools import lru_cache

CAP=('C155','C201','C204','C801','C803','C156','C157','C179',
     'C180','C181','C182','C183','C213','C214','C215','C216','C817')
UP=(0,5,6,7,8,9,10,11)
DOWN=(1,2,3,12,13,14,15)
SW=(4,16)
N=len(CAP)
PIN=dict(pre=('L151.2',None),post=('R153.1',None),R155=('R155.1','U151.5'),
         R157=('R157.1','U151.5'),C170=('C170.1','U151.5'),
         ground156=('L151.2','R156.2'),ground174=('L151.2','R174.1'),
         agnd=('L151.2','U151.5'),cpu=('U201.2','U201.1'),
         host=('U801.1','U801.2'),ref=('R814.1','U804.4'),
         mon=('R816.1','U804.4'),card=('J801.4','J801.6'),
         sense=('U1402.6','U1402.2'),sense202=('U202.1','U202.2'),
         ga=('L151.2','U804.4'),gr=('L151.2','R815.2'),gc=('L151.2','R817.2'),
         gv=('L151.2','R821.2'),comp=('U804.8','U804.4'),
         g810=('L151.2','C810.2'),g811=('L151.2','C811.2'))
TERMS=dict([(r,(r+'.1',r+'.2')) for r in CAP]+list(PIN.items()))
INDEX={p:i for i,p in enumerate(TERMS)}
READ=('cpu','host','ref','mon','card','sense','sense202','ga','gr','gc','gv','comp','g810','g811')
CARDS=('C803','C817','card','mon')
OBSERVER=('pre','post','pick','C170')+READ
I=np.eye(len(TERMS))
K=np.eye(N)
K[0,1:]=-1.
K[0,list(SW)]=0.
K[3,list(SW)]=-1.
h.check((K.sum(axis=0)==np.eye(N)[0]).all(),'conservation')

@dataclass(frozen=True)
class Assumptions:
    pgnd: str='U151.17'
    gscale: float=1.
    mount: bool=True
    # At high frequency pressure the switched branch has its own
    # switch/contact envelope plus the newly extracted SD wire.
    wired: bool=True
    cpu: bool=True
    grid: float=0.
    cpu_ret: str='U201.1'
    def text(self):
        return dict(pgnd=self.pgnd,G_factor=self.gscale,physical=self.mount,
                    SD_wire=self.wired,CPUload=self.cpu,forced_mesh_mm=self.grid,processor_return=self.cpu_ret)

STOCK=Assumptions()


@lru_cache(None)
def matrix(label):
    rows=m.read(h.HERE/f'matrix-{label}-HOLD.csv')
    net,p0,nodes,step,ac,clip=h.groups()[label]
    dims=len(nodes)
    a=np.zeros((dims+1,dims+1))
    b=np.zeros_like(a)
    names={v:i for i,v in enumerate([*nodes,p0])}
    seen=set()
    for r in rows:
        h.check(r['net']==net and r['source']==p0 and float(r['mesh_mm'])==step and
                r['status']=='HOLD',label+' identity')
        u,v=(names[r[k]] for k in ('port1','port2'))
        h.check(max(u,v)<dims and (u,v) not in seen,label+' pair')
        seen.add((u,v))
        a[u,v]=float(r['mOhm'])
        if ac:
            b[u,v]=float(r['sheet_nH'])
        h.check(float(r['reciprocal_uOhm'])<.05 and (not ac or float(r['reciprocal_pH'])<.05),
                'reciprocity')
    h.check(len(seen)==dims**2,label+' ports')
    for z in ((a,b) if ac else (a,)):
        h.check(np.array_equal(z,z.T) and np.linalg.eigvalsh(z[:-1,:-1]).min()>0.,label+' SPD')
    if label=='ground':
        import monitors
        return monitors.merge((names,a,b))
    return names,a,b


def bare(label,u,v=None,kind=1):
    q=matrix(label)
    return float(q[kind][q[0][u],q[0][v or u]])


@lru_cache(None)
def select(label,sequence):
    mtx,a,b=matrix(label)
    idx=[mtx[t] for t in sequence]
    sl=np.ix_(idx,idx)
    return a[sl],b[sl]


@lru_cache(None)
def geometry(grid,places):
    local='local40' if grid==.04 else 'local'
    sd='card40' if grid==.04 else 'card'
    h.check(grid in (.04,.05),'source grid')
    gp=places.pgnd
    src,load,switch,ground,branches,spans=[],[],[],[],[],[]
    ls,lf,lc=[matrix(x)[0] for x in (local,'load',sd)]
    for high,low in TERMS.values():
        h.check((high in ls)+(high in lf)+(high in lc)==1,high+' plane')
        src.append(high if high in ls else 'R153.1')
        load.append(high if high in lf else 'U801.1' if high in lc else 'R177.2')
        switch.append(high if high in lc else 'U801.6')
        ground.append(places.cpu_ret if low=='U201.1' else low or gp)
        branches.append(float(high not in ls))
        spans.append(float(high in lc))
    a=np.outer(branches,branches)
    b=np.outer(spans,spans)
    r,l=select(local,tuple(src))
    rf,lf=select('load',tuple(load))
    rs,ls=select(sd,tuple(switch))
    g,_=select('ground',tuple(ground+[gp]))
    n=g[:-1,:-1]-g[-1:,:-1]-g[:-1,-1:]+g[-1,-1]
    # Same exaggerated path ladder as the inherited eight electrical
    # ports. Include outward sites in the ladder, for a separate limit.
    dist=dict(zip(m.s.SOURCE,[21.25,5.46,10.56,15.66,18.2,20.15,2.5,22.5,20.15]))
    dist.update({'L151.2':0.,'C180.1':12.5,'C181.1':17.5,'C182.1':12.5,'C183.1':17.5})
    v=np.array([dist[x] for x in src])
    line=np.minimum.outer(v,v)
    h.check(np.max(np.abs(n-n.T))<1e-12,'return symmetry')
    return (r+rf+(rs if places.wired else 0)+n*places.gscale,l,line,
            lf+bare('bridge','R177.1',kind=2)*a+(ls if places.wired else 0),a,b)


@lru_cache(maxsize=512)
def combine(grid,mode,k,mult,link,card,places):
    # All mΩ / nH up to this point. The installed total link resistance
    # already contains the short inter-resistor bridge.
    r,loc,line,out,a,b=geometry(grid,places)
    h.check(mode in ('line','sheet'),'return model')
    l=k*line+2.*out if mode=='line' else k*(loc+out)
    resist=.001*mult*r+link*a+card*b
    induct=.001*l+.005*b
    for z in (resist,induct):
        h.check(np.linalg.eigvalsh(z[:N,:N]).min()>-1e-12,'passivity')
    return resist,induct


def selector(row):
    # Return impedance increasing lower-arm potentials raises the pin
    # voltage in addition to the measured top-pad voltage.
    w=row['topA_weight']
    top=row['parallel_top_ohm']
    ik=lambda key:I[INDEX[key]]
    pick=w*ik('R155')+(1.-w)*ik('R157')
    for lower in ('156','174'):
        pick-=top/row[f'R{lower}_ohm']*(ik('ground'+lower)-ik('agnd'))
    probes=np.stack([pick if p=='pick' else ik(p) for p in OBSERVER])
    h.check(np.allclose(probes.sum(axis=1),1.),'unit common mode at DC')
    return probes


def terminals(row,places=STOCK):
    return combine(places.grid or row['source_mesh_mm'],row['shape'],row['sheet_scale_or_line_nH_mm'],
                   row['copper_scale'],row['series_mOhm']*.001,row['series_SD_ohm'],places)


def move(load,places=STOCK):
    # The original capacitance shares a terminal with the laboratory
    # load. Move the commanded draw to the physical pad, conserving all
    # branch and switch currents and keeping the capacitor at its site.
    offset=np.zeros(len(TERMS))
    if places.mount:
        if places.cpu:
            offset+=load[1]*(I[INDEX['cpu']]-I[1])
        offset+=load[4]*(I[INDEX['card']]-I[4])
    h.check(abs(sum(offset))<1.e-12,'relocation KCL')
    return offset


def project(row,base,delta,places=STOCK):
    switch=bool(row['SD_uF'])
    obs=I[[0]]-selector(row)
    M=K.copy()
    if not switch:
        M[:,list(SW)]=0.
    Z,T=terminals(row,places)
    # Force load relocation with a constant, a ramp and its derivative,
    # simultaneously in the branch KVL and the voltage observations.
    y0=move(base,places)
    y1=move(delta,places)
    unit=move(np.eye(N)[4],places)
    y=np.stack((Z@y0,Z@y1,T@y1,Z@unit,T@unit),axis=1)
    force=M.T@y[:N]
    offset=obs@y
    matrices=[]
    probe=[]
    for z in (Z,T):
        a=M.T@z[:N,:N]@M
        if not switch:
            a[SW,SW]=1.
        h.check(np.linalg.eigvalsh(a).min()>-1e-12,'passive branch transform')
        matrices.append(a)
        probe.append(obs@z[:,:N]@M)
    return matrices,np.stack(probe,axis=1),force,offset

