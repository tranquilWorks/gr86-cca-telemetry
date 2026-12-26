"""Read four extra cell potentials by reciprocity without perturbing the foil graph."""
import meshing as h
import subprocess
import numpy as np
from time import monotonic
from tempfile import TemporaryDirectory
from pathlib import Path

POINT=('C810.2','C811.2','U201.40','U201.41')


def label_points(b,point,dx):
    from shapely.geometry import box
    from foil import shape
    key='GND'
    # Label one existing interior lattice cell per pad. The native pad
    # outline is never replaced. Each label is entirely inside it. A
    # singleton electrode cannot short neighboring cells together.
    inspectors=[]
    for name in point:
        pad,=[p for p in b['p'] if p['ref']+'.'+p['num']==name]
        x,y=(round(v,1) for v in pad['xy'])
        d=dx*.5
        rect=box(x-d,y-d,x+d,y+d)
        h.check(pad['n']==key and not max(pad['drill']) and len(pad['l'])==1 and
                shape(pad['poly']).buffer(-.015).contains(rect),'interior target')
        inspectors.append(dict(pad,size=[dx,dx],xy=[x,y],poly=[[[float(u),float(v)] for u,v in rect.exterior.coords]]))
    # Distinct labels are assigned only to their new point electrodes.
    # The source export and the actual conductor polygons stay intact.
    virtual=[dict(p,ref='_observe_'+p['ref']) for p in inspectors]
    q=['_observe_'+x for x in point]
    return dict(b,p=b['p']+virtual),q,inspectors


def extended(b,spec):
    import rail_mesh as rm
    from shapely.geometry import box
    key,src,nodes,dx,_,clip=spec
    k=len(nodes)
    h.check(key=='GND' and dx==.1 and not set(POINT)&set(nodes),'overlay')
    def solve_graph(ledger,extra):
        return rm.mesh(ledger,key,src,nodes+list(extra),h=dx,track_width=.8,clip=box(*clip))
    n,plain=solve_graph(b,())
    labeled,q,inspectors=label_points(b,POINT,dx)
    n2,measured=solve_graph(labeled,q)
    h.check(n2==n and len(measured)==len(plain) and np.array_equal(plain['g'],measured['g']),
            'graph counts or conductances changed')
    lookup=np.empty(n+1,dtype=np.int32)
    lookup[:k]=np.arange(k)
    lookup[-1]=-1
    remaining=np.ones(n,dtype=bool)
    remaining[:k]=False
    for j in range(k,k+len(POINT)):
        eg=plain[(measured['a']==j)|(measured['b']==j)]
        orig,=set.intersection(*[{int(u),int(v)} for u,v in zip(eg['a'],eg['b'])])
        h.check(len(eg)==4 and orig>k and remaining[orig],'point is not one free cell')
        lookup[j]=orig
        remaining[orig]=False
    lookup[k+len(POINT):n]=np.nonzero(remaining)[0]
    for i in range(0,len(measured),250000):
        a=measured[i:i+250000]
        old=plain[i:i+250000]
        u,v=lookup[a['a']],lookup[a['b']]
        h.check(np.array_equal(np.maximum(u,v),old['a']) and
                np.array_equal(np.minimum(u,v),old['b']),'point changed incidence')
    manifest=h.sha256(plain.tobytes()).hexdigest()
    return n,measured,inspectors,list(map(int,lookup[k:k+len(POINT)])),manifest


def extra(board,checkpoint=None):
    import rail_mesh as rm
    began=monotonic()
    spec=h.groups()['ground']
    _,src,nodes,dx,_,_=spec
    n,edges,probes,original,proof=extended(board,spec)
    count=len(nodes)+len(POINT)
    with TemporaryDirectory() as work:
        solver=Path(work)/'foil'
        subprocess.run(['g++','-O3','-std=c++17','-ffp-contract=off',str(h.E/'design/foil.cpp'),
                         '-o',str(solver)],check=True)
        inputs=h.sha256(edges.tobytes()).hexdigest()+h.sha256(solver.read_bytes()).hexdigest()
        stamps=[]
        metadata=[]
        for ix,name in enumerate(POINT):
            k=ix+len(nodes)
            stamp=None if checkpoint is None else checkpoint/f'probe-{k}-{inputs}.json'
            if stamp and stamp.is_file():
                solution,info=h.json.loads(stamp.read_bytes())
            else:
                A,C=rm.solve(solver,n,edges,count,runs=[k])
                solution=A[0].tolist()
                info=C[0].tolist()
                if stamp:
                    stamp.with_suffix('.tmp').write_text(h.canonical((solution,info)))
                    stamp.with_suffix('.tmp').replace(stamp)
            print('point',name,n,len(edges),round(monotonic()-began,2),solution[k],flush=True)
            stamps.append(solution)
            metadata.append(info)
    for j,name in enumerate(POINT):
        for i,port in enumerate(nodes+list(POINT)):
            a=stamps[j][i]
            if i>=len(nodes):
                other=stamps[i-len(nodes)][j+len(nodes)]
                h.check(abs(a-other)<5.e-6,'point reciprocity')
                a=(a+other)/2.
            x,y=probes[j]['xy']
            yield dict(source=src,port1=name,port2=port,mesh_mm=dx,read_x=x,read_y=y,
                       nodes=n,edges=len(edges),original_cell=original[j],mOhm=a,
                       iterations=int(metadata[j][0]),original_graph=proof)


def merge(base):
    names,a,_=base
    k=len(a)-1
    q=np.zeros((k+len(POINT)+1,)*2)
    q[:k,:k]=a[:k,:k]
    ids=dict(names)
    ids['U151.5']=len(q)-1
    ids.update({t:k+j for j,t in enumerate(POINT)})
    seen=set()
    with (h.HERE/'points-HOLD.csv').open() as f:
        for row in h.csv.DictReader(f):
            u,v=ids[row['port1']],ids[row['port2']]
            h.check(u>=k and (u,v) not in seen and row['status']=='HOLD','extra port')
            seen.add((u,v))
            q[u,v]=q[v,u]=float(row['mOhm'])
    h.check(len(seen)==(k+len(POINT))*len(POINT) and np.linalg.eigvalsh(q[:-1,:-1]).min()>0.,
            'extended GND matrix')
    return ids,q,np.zeros_like(q)

