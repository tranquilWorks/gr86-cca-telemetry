"""Solve the connected triangular ground sheets and plated barrels for terminal impedances."""
import argparse
import csv
import json
from pathlib import Path
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.sparse.linalg import splu

DEPTH_MM=np.array([.035,.2905,1.3455,1.601])
RESISTIVITY=1.724e-5  # ohm mm at 20 C
PORTS='TP123.1 R132.2 R136.2 R172.2 R173.2 C123.2 C137.2 C401.2 C162.2 R126.2 R178.2 U130.2 U131.2 U121.6 U121.12 U121.15 U121.21 R123.2 R131.2 C121.2 C122.2 C129.2 C127.2 C128.2 C149.2 C150.2 C131.2 C148.2 C1401.2 C1402.2 C1408.2 C161.2 U151.10 U151.15 U151.16 U151.17 U1401.1 U1401.4 U1401.10 U1401.15 U401.3 U401.8 U401.12 U401.19'.split()

def triangle_terms(xy,tri):
    p=xy[tri];e=p[:,1]-p[:,0];f=p[:,2]-p[:,0]
    twice_area=np.abs(e[:,0]*f[:,1]-e[:,1]*f[:,0])
    if not np.all(twice_area>0):raise ValueError('degenerate triangle')
    opp=np.roll(p,1,axis=1)-np.roll(p,-1,axis=1)
    return np.einsum('nid,njd->nij',opp,opp)/(2*twice_area[:,None,None])

def strip_check():
    tri=np.array([[0,1,2],[1,3,2]])
    xy=np.array([[0.,0.],[10.,0.],[0.,2.],[10.,2.]])
    k=triangle_terms(xy,tri);known=xy[:,0]/10
    for m in k:
        if not np.allclose(m.sum(0),0,atol=1e-14):raise ValueError('local KCL')
    power=sum(known[t]@mat@known[t] for t,mat in zip(tri,k))
    if not np.isclose(1/power,5.):raise ValueError('strip sensitivity')

def run(a):
    strip_check()
    m=np.load(a.mesh/'sheets.npz');j=json.loads((a.mesh/'contacts.json').read_text())
    nv=sum(len(m['xy'+str(l)]) for l in range(4));reps=np.arange(nv)
    electrodes={}
    for uid,l,ids in j['contacts']:
        ix=np.asarray(ids);root=ix.min()
        # The USB connector carries two pairs of coincident numbered ground lands.
        if np.any(reps[ix]!=ix) and not np.all(reps[ix]==root):raise ValueError(('partially overlapping contact perimeters',uid))
        reps[ix]=root;electrodes[uid,l]=root
    _,idx=np.unique(reps,return_inverse=True);offset=0;layers=[]
    for l in range(4):
        xy=m['xy'+str(l)].astype(float)/1e6;t=m['tri'+str(l)];h=idx[t+offset]
        layers.append((np.repeat(h,3,axis=1).ravel(),np.tile(h,(1,3)).ravel(),triangle_terms(xy,t).ravel()))
        offset+=len(xy)
    barrels=[]
    for uid,d in j['barrel_diameter_mm'].items():
        ls=sorted(l for u,l in electrodes if u==uid)
        for l,r in zip(ls,ls[1:]):
            ab=[idx[electrodes[uid,k]] for k in (l,r)];g=np.pi*d*.020/(RESISTIVITY*(DEPTH_MM[r]-DEPTH_MM[l]))
            barrels.append((ab[0],ab[1],g))
    u,v,g=np.array(barrels).T;u=u.astype(int);v=v.astype(int)
    byname={}
    for uid,name in j['pads'].items():
        l=min(k for key,k in electrodes if key==uid);q=idx[electrodes[uid,l]]
        if name in byname:name+='@'+uid
        byname[name]=q
    ports=sorted(set(a.ports)-{a.reference})
    if set(ports+[a.reference])-byname.keys():raise ValueError(('unrecognized ports',set(ports+[a.reference])-byname.keys()))
    it=np.concatenate([q[0] for q in layers]+[u,v,u,v]);jt=np.concatenate([q[1] for q in layers]+[u,v,v,u])
    shape=(idx.max()+1,)*2
    adj=coo_matrix((np.ones(len(it),dtype=bool),(it,jt)),shape=shape).tocsr()
    _,labels=connected_components(adj,directed=False);reference=byname[a.reference];component=labels[reference]
    floating=[ref for ref,q in byname.items() if labels[q]!=component]
    if floating:raise ValueError(('meshed pads outside the source network',floating))
    keep=np.flatnonzero((labels==component)&(np.arange(len(labels))!=reference));lookup=np.full(len(labels),-1);lookup[keep]=np.arange(len(keep))
    pidx=lookup[[byname[p] for p in ports]]
    results=[];checks=[]
    for corner,temp,thickness,etch,board_h in [('nominal',20,[.070,.035,.035,.070],1,1.60),('hot',125,[.060,.030,.030,.060],a.hot_width_fraction,1.67)]:
        rho=RESISTIVITY*(1+.00393*(temp-20));gb=g*(RESISTIVITY/rho)*1.6/board_h
        if corner=='hot':gb=gb*(a.hot_plating_mm/.020)
        vals=np.concatenate([q[2]*(t*etch/rho) for q,t in zip(layers,thickness)]+[gb,gb,-gb,-gb])
        whole=coo_matrix((vals,(it,jt)),shape=shape).tocsr()
        mat=whole[keep,:][:,keep].tocsc();lu=splu(mat,permc_spec='MMD_AT_PLUS_A')
        response=[];worst=0
        for label,k in zip(ports,pidx):
            rhs=np.zeros(len(keep));rhs[k]=1.;y=lu.solve(rhs)
            residual=rhs-mat@y
            if np.max(abs(residual))>1e-7:y+=lu.solve(residual)
            worst=max(worst,np.max(abs(rhs-mat@y)))
            if corner=='hot' and label in getattr(a,'fields',[]):
                a.out.mkdir(exist_ok=True,parents=True);volts=np.full(shape[0],np.nan);volts[reference]=0;volts[keep]=y;allv=volts[idx];lo=0;data={}
                for layer in range(4):
                    n=len(m['xy'+str(layer)]);data['v'+str(layer)]=allv[lo:lo+n];lo+=n
                np.savez_compressed(a.out/('potential-'+label+'.npz'),**data)
            response.append(y[pidx])
        z=np.array(response).T;rec=np.max(abs(z-z.T))
        if worst>1e-5 or rec>1e-7 or min(np.diag(z))<=0:raise ValueError(('sheet residual',corner,worst,rec))
        checks.append(dict(corner=corner,max_KCL_error_A=worst,max_reciprocity_error_ohm=rec))
        results.append(z)
        print(corner,'source',a.reference,'nodes',len(keep),'KCL',worst,'reciprocity',rec,flush=True)
    a.out.mkdir(exist_ok=True,parents=True)
    with (a.out/'ground-transfer.csv').open('w') as f:
        w=csv.writer(f,lineterminator='\n');w.writerow(['source','observation','load','nominal_mohm','hot_mohm'])
        for i,p in enumerate(ports):
            for k,q in enumerate(ports):w.writerow([a.reference,p,q,1000*results[0][i,k],1000*results[1][i,k]])
    (a.out/'ground-check.json').write_text(json.dumps(dict(hot_width_fraction=a.hot_width_fraction,hot_plating_mm=a.hot_plating_mm,pitch_mm=j['pitch_mm'],source=a.reference,verified_pad_contacts=len(j['pads']),via_and_through_pad_count=len(j['barrel_diameter_mm']),unknowns=len(keep),triangles=sum(len(m['tri'+str(l)]) for l in range(4)),checks=checks),indent=2)+'\n')
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('mesh',type=Path);p.add_argument('out',type=Path);p.add_argument('--reference',default='R131.2');p.add_argument('--ports',nargs='+',default=PORTS);p.add_argument('--fields',nargs='+',default=[],help='Save solved hot sheet voltages for these one-ampere injections');p.add_argument('--hot-width-fraction',type=float,default=.90);p.add_argument('--hot-plating-mm',type=float,default=.020);run(p.parse_args())
