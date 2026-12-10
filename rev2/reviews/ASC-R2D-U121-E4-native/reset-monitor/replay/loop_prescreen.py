"""Rank candidate compensation networks against the measured limiting output-stage cases."""
import argparse,csv,itertools,json
from pathlib import Path
import numpy as np
from native import read,value
from stability import F,S,A

def run(a):
    stages=set()
    for f in a.stage:
        with f.open() as h: rows=list(csv.reader(h)); head=rows.pop(0)
        for metric in ('min_phase_deg','min_gain_dB'):
            idx=head.index(metric)
            stages.update(tuple(map(float,row[:18])) for row in sorted(rows,key=lambda row:float(row[idx]))[:16])
    data=read(a.xml);v=lambda n:value(data,n)
    s=np.array(S);amp=np.array(A);plant=[]
    for stage in sorted(stages):
        c1,e1,l1,r1,d1,c2,e2,l2,r2,d2,lf,dcr,sw,cf,bank,load,_,_=stage
        y=1/(e1+v('R174')*r1+s*(l1+d1)*1e-9+1/(s*c1))+1/(e2+v('R175')*r2+s*(l2+d2)*1e-9+1/(s*c2))
        y+=s*sum(v(k) for k in ('C127','C128','C149','C150'))*cf+1/(.1+1/(s*v('C401')*cf))+1/(.1+1/(s*sum(v(k) for k in ('C1401','C1402','C1408'))*cf))
        if bank:y+=1/(.15+1/(s*(v('C162')*.8+11e-6)))
        for rs in {sw,.340}:
            for gain in (.87,1.,1.13):
                plant.append(gain*15/(1+(s*v('L121')*lf+dcr+v('R142')+rs)*(y+load)))
    pmag=20*np.log10(abs(np.asarray(plant))); pp=np.unwrap(np.angle(plant),axis=-1)*180/np.pi
    gd=sum(1/v(k) for k in ('R123','R132','R136','R172','R173'))
    g=1/v('R184');yc=s*v('C183');gi=1/(v('R185')+1/(s*v('C184')));beta=gi*(g+yc)/(g+yc+gi)
    fixed=1/(v('R122')+1/(1/.275+1/v('R129')+s*v('C130')))+1/(v('R135')+v('R150'))+1/v('R171')
    mon=1/(v('R141')+1/(s*v('C140')));delay=np.exp(-s*(.5/830507.8+150e-9))
    def score(rc,cc,rf,ff):
        worstp=999;worstg=999;multiple=False
        for r,c,h,cf,rr in itertools.product((.9775,1.0225),(.65,1.25),(.95,1.25),(.945,1.055),(.9775,1.0225)):
            yi=fixed+1/(rf*rr+1/(s*ff*1e-9*cf));yf=1/(rc*r+1/(s*cc*1e-9*c))+s*v('C126')*h
            ea=(amp-5*yf)/(1+5*(yf+mon));ctrl=ea*yi/(yi+gd+(1+ea)*yf+beta)*delay
            m=pmag+20*np.log10(abs(ctrl));p=pp+np.unwrap(np.angle(ctrl))*180/np.pi
            changes=np.diff(m>=0,axis=-1);ind,t=np.nonzero(changes);multiple|=bool(np.any(changes.sum(axis=-1)!=1))
            if len(t):worstp=min(worstp,np.min(180+p[ind,t]-m[ind,t]*np.diff(p,axis=-1)[ind,t]/np.diff(m,axis=-1)[ind,t]))
            ind,t=np.nonzero(np.diff(p>=-180,axis=-1))
            if len(t):worstg=min(worstg,np.min(-m[ind,t]+(180+p[ind,t])*np.diff(m,axis=-1)[ind,t]/np.diff(p,axis=-1)[ind,t]))
        return [rc,cc,rf,ff,worstp,worstg,int(multiple)]
    with a.out.open('w') as f:
        w=csv.writer(f,lineterminator='\n');w.writerow('R124 C125_nF R133 C138_nF phase_deg gain_dB multiple_cross'.split())
        for cc in a.cap_nf:
            for rc,rf,ff in itertools.product(a.r_ohm,a.feed_ohm,a.feed_nf):
                w.writerow(score(rc,cc,rf,ff));f.flush()
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('xml',type=Path);p.add_argument('out',type=Path);p.add_argument('stage',nargs='+',type=Path);p.add_argument('--cap-nf',type=int,nargs='+',default=[180,150,220]);p.add_argument('--r-ohm',type=int,nargs='+',default=[1800,1500,1600,2000,2210,2490]);p.add_argument('--feed-ohm',type=int,nargs='+',default=[470,390,560]);p.add_argument('--feed-nf',type=int,nargs='+',default=[15,18]);run(p.parse_args())
