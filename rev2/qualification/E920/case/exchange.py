"""Challenge the selected plate by coupling individual patch cells directly."""
from pathlib import Path
import sys
import math
import struct
import tempfile
import subprocess

import numpy as np
from stand import require,read,write,inputs,name
import spread
from spread import grid,LIMITS,substrate,coupled,press,sinks


def mesh_links(board,plate,R):
    a,x=board
    b,y=plate
    G=np.outer(x,y).ravel()/R
    dd=np.empty(len(G),dtype=grid.foil.EDGE)
    dd['a']=np.repeat(a,len(b))
    dd['b']=np.tile(b,len(a))
    dd['g']=G
    require(min(G)>=0 and abs(G.sum()*R-1.)<1.e-10,'distributed contact conductance')
    return dd[G>0.]


def direct(solver,b,m,layout,spec,f,receiver,ru,rd,lands=spread.outside):
    ix,first,count,edges,package,layers,specific=spread.frame(m,layout,spec,lands)
    # Build both physical contact links explicitly using the full
    # bipartite conductance. The temperatures can vary across each
    # participating land. The transfer circuit in spread.py used the
    # weighted mean and rank updates, with no local equalization.
    heat=dict(spread.profiles())
    heat={key:heat[key]for key in ('fitted','screen')}
    nodes={key:grid.electrode(b,key,m,ix)
           for key in dict.fromkeys([*heat['fitted'],*LIMITS])if key!='distributed'}
    (a,x),(c,y)=[sinks.diode_pad(b,n,m,ix)for n in ('1','2')]
    diode=(np.r_[a,c],np.r_[f*x,(1.-f)*y])
    LU=mesh_links(nodes['U201'],package['U201'],ru)
    LD=mesh_links(diode,package['D1111'],rd)
    ext=(edges['a']==count-1)&(edges['b']==-1)
    require(ext.sum()==1,'external land')
    edges['g'][ext]=1./receiver
    edges=np.concatenate([edges,LU,LD])
    drive=np.zeros((2,count),dtype='<f8')
    for r,p in zip(drive,heat.values(),strict=True):
        for k,w in p.items():
            if k=='distributed':
                for j in (0,5):r[ix[j][m['active']]]+=w*.5/m['active'].sum()
                continue
            ids,ratio=diode if k=='D1111'else nodes[k]
            np.add.at(r,ids,w*ratio)
        require(abs(sum(p.values())-r.sum())<1.e-9,'heat injection')
    packet=struct.pack('<3i',count,len(edges),len(drive))+edges.tobytes()+drive.tobytes()
    proc=subprocess.run([solver],input=packet,capture_output=True)
    require(proc.returncode==0,proc.stderr.decode())
    raw=np.frombuffer(proc.stdout,dtype='<f8').reshape(len(drive),count+3)
    for z,(profile,p)in zip(raw[:,3:],heat.items(),strict=True):
        def contact_flux(parts):
            return float(((z[parts['a']]-z[parts['b']])*parts['g']).sum())
        U,D=contact_flux(LU),contact_flux(LD)
        require(0.<z[-1]/receiver<sum(p.values()) and 0.<U<p['U201']and 0.<D<.75*1.15,
            'thermal direction')
        margin={}
        for key,(limit,theta,_)in LIMITS.items():
            pad=float(z[nodes[key][0]].max())
            margin[key]=limit-60.-pad-theta*p.get(key,0.)
        margin['D1111_J']=25.+margin['D1111']-10.*p['D1111']
        worst=min(margin,key=margin.get)
        buck=43.4-(65.-margin['U121'])/p['U121']
        yield dict(model=spec[0],wall_K_W=receiver,U_K_W=ru,D_K_W=rd,fraction=f,
            profile=profile,direct_U_W=U,direct_D_W=D,wall_C=60.+z[-1],
            upper_plate_C=60.+float(max(z[first:-1])),D1111_lead_C=100.-margin['D1111'],
            U201_land_C=85.-margin['U201'],limiting=worst,spare_K=margin[worst],
            U121_spare_K_W=buck,within=min(margin[worst],buck)>0.,status='HOLD')


def compare_direct(rows):
    by={(r['model'],float(r['wall_K_W']),float(r['fraction']),r['profile']):r
        for r in read(name('plate-paths'))}
    for r in rows:
        q=by[(r['model'],r['wall_K_W'],r['fraction'],r['profile'])]
        if r['D_K_W']==50.:
            yield dict(model=r['model'],wall_K_W=r['wall_K_W'],fraction=r['fraction'],
                profile=r['profile'],**{'delta_'+k:r[k]-float(q[k])for k in
                ('spare_K','D1111_lead_C','U201_land_C','wall_C','U121_spare_K_W')},status='HOLD')


def run(source,directory,dest):
    inputs()
    b=substrate(source)
    m=grid.foil_map(b,.5)
    void=dict(coupled.solid(b,directory))
    layout=list(coupled.panels(m,void,'guaranteed',press.COLUMNS))
    results=[]
    with tempfile.TemporaryDirectory()as temp:
        solver=grid.compile_solver(Path(temp))
        for key,r,d,points in [('local_duct',.5,65.,(0.,.25,.30,.5,.70,.75,1.)),
                               ('local_duct',.5,50.,(0.,.5,1.)),
                               ('local',1.,50.,(0.,.5,1.))]:
            spec=next(s for s in spread.SURFACES if s[0]==key)
            for fraction in points:
                rows=list(direct(solver,b,m,layout,spec,fraction,r,35.,d))
                results.extend(rows)
                print(key,r,d,fraction,min(x['spare_K']for x in rows),flush=True)
    write(dest,'exchange',results)
    write(dest,'exchange-error',compare_direct(results))


if __name__=='__main__':run(*map(Path,sys.argv[1:]))
