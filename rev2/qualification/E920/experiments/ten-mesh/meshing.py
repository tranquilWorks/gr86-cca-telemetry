"""Native copper on mixed 1210 trial. Existing 256 code and pads remain separate."""
import argparse
import csv
import io
import json
from hashlib import sha256
import itertools as it
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import monotonic

HERE=Path(__file__).resolve().parent
E=HERE.parents[1]
AUX=E/'auxiliary'
BANK=HERE.parent/'banks'
for item in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS'):
    os.environ[item]='1'
sys.path[:0]=[str(HERE),str(BANK),str(AUX)]
FINGER='21bc922899fd204de7d38ca422f8283e97b5411ebb342e87817df407e5abfbb0'
PRIMARY='6336da91507fb06dad61b83387dd0f436b414441b2adaa2e6e4bb6bb765d7328'
LOCAL=('C155','C156','C157','C179','C180','C181','C182','C183')
REMOTE=('C201','C204','C213','C214','C215','C216','C801')
SOCKET=('C803','C817')


def check(ok,msg):
    if not ok:
        raise ValueError(msg)


def canonical(b):
    return json.dumps(b,sort_keys=True,separators=(',',':'))


def normalize(b):
    check(set(b)=={'fp','t','p','v','z','texts'},'export keys')
    return {k:v if k=='fp' else sorted(v,key=canonical) for k,v in b.items()}


def identity(b):
    return sha256(canonical(b).encode()).hexdigest()


def authority(path):
    d=normalize(json.loads(path.read_bytes()))
    check(identity(d)==FINGER,'mixed board changed')
    check(len(d['fp'])==513,'package count')
    check(sha256((E/'cad/GR86_Rev1.kicad_pcb').read_bytes()).hexdigest()==PRIMARY,'reference board')
    for net,refs in (('3V3_SOURCE',LOCAL),('+3V3',REMOTE),('SD_3V3',SOCKET)):
        for r in refs:
            pads={x['num']:x['n'] for x in d['p'] if x['ref']==r}
            check(pads=={'1':net,'2':'GND'},(r,pads))
            check(not d['fp'][r]['dnp'] and d['fp'][r]['value'].startswith('22u' if r=='C157' else '10u'),r)
    typed={(d['fp'][k]['part'],d['fp'][k]['value']) for k in LOCAL+REMOTE+SOCKET if k not in ('C157','C801')}
    check(typed=={('RevB:E920_TY_3225_TEN','10u /25V X7R 10%')},'mixed profile')
    check(d['fp']['C157']['part']=='RevB:C_1210_3225Metric' and
          d['fp']['C801']['part']=='RevB:E920_KEMET_0805','unchanged sites')
    return d


def groups():
    import rail_mesh as rm
    lc=rm.SOURCES+['C180.1','C181.1','C182.1','C183.1']
    far=rm.REMOTE+['C213.1','C214.1','C215.1','C216.1']
    sd=['J801.4','C803.1','R816.1','C817.1']
    ret='U151.3 U151.4 U151.17 R156.2 R174.1 C201.2 C204.2 C801.2 J801.6 U804.4 R821.2 R815.2 R817.2 U201.1 U202.2 U801.2 U803.2 U805.2 U1402.2 U1403.3 U807.2 U808.3 U809.3 U406.2 U1404.2 U802.7 R826.2 R808.2 R509.2 R1406.2'.split()
    ret+= [r+'.2' for r in LOCAL+REMOTE+SOCKET if r+'.2' not in ret]
    return dict(bridge=('3V3_SERIES','R153.2',['R177.1'],.04,True,None),
                card=('SD_3V3','U801.6',sd,.05,True,None),
                card40=('SD_3V3','U801.6',sd,.04,True,None),
                local=('3V3_SOURCE','L151.2',lc,.05,True,None),
                local40=('3V3_SOURCE','L151.2',lc,.04,True,None),
                load=('+3V3','R177.2',far,.05,True,None),
                diag=('+3V3','R177.2',['C201.1','C204.1','C801.1','U801.1','U201.2'],.08,True,None),
                localG=('GND','U151.5',ret[:5]+[k+'.2' for k in LOCAL],.08,False,(13,-3,58,30)),
                cardG=('GND','U804.4','R821.2 R815.2 R817.2 J801.6 U801.2 C801.2 C803.2 C817.2'.split(),
                       .075,False,(67,50,102,78)),
                cpuG=('GND','U201.1',['U201.40','U201.41']+[k+'.2' for k in REMOTE if k!='C801'],
                      .10,False,(60,-10,100,40)),
                ground=('GND','U151.5',ret,.10,False,(10,-8,100,79)))


def emit(name,rows,write):
    items=list(rows)
    check(items and 'status' not in items[0],name)
    buf=io.StringIO()
    writer=csv.writer(buf,lineterminator='\n')
    writer.writerow((*items[0],'status'))
    for row in items:
        check(tuple(row)==tuple(items[0]),name+' schema')
        writer.writerow([*(format(v,'.12g') if isinstance(v,float) else str(v) for v in row.values()),'HOLD'])
    value=buf.getvalue().encode()
    dest=HERE/(name+'-HOLD.csv')
    if write:
        temp=dest.with_suffix('.tmp')
        temp.write_bytes(value)
        temp.replace(dest)
    check(dest.read_bytes()==value,name+' replay')
    print(name,len(items),sha256(value).hexdigest()[:16],flush=True)


def run(solver,b,label,spec,backup=None):
    import rail_mesh as rm
    from shapely.geometry import box
    import numpy as np
    began=monotonic()
    net,src,nodes,h,ac,clip=spec
    contacts=nodes
    if label=='cpuG':
        # A large exposed pad covers ten plated barrels. Use the same
        # point locations as the global solve, keeping all barrels.
        import monitors
        b,point,_=monitors.label_points(b,nodes[:2],h)
        contacts=point+nodes[2:]
    n,edges=rm.mesh(b,net,src,contacts,h=h,track_width=.80,clip=box(*clip)if clip else None)
    print(label,n,len(edges),len(nodes),'graph',round(monotonic()-began,3),flush=True)
    def batch(seq,kind):
        raw=sha256()
        raw.update(seq.tobytes())
        raw.update(solver.read_bytes())
        raw.update(canonical((nodes,n,FINGER)).encode())
        key=raw.hexdigest()
        count=len(nodes)
        mats=[]
        proof=[]
        # Save only complete solver results in a disposable work directory.
        # The release replay runs without a cache. Each right hand side
        # starts from the same zero residual guess in the same foil graph.
        nrows=2 if n>800000 else 5
        for lo in range(0,count,nrows):
            hi=min(count,lo+nrows)
            out=None if backup is None else backup/f'{label}-{kind}-{lo}-{hi}-{key}.json'
            if out and out.is_file():
                a,c=json.loads(out.read_text())
                a,c=np.asarray(a),np.asarray(c)
            else:
                a,c=rm.solve(solver,n,seq,count,runs=range(lo,hi))
                if out:
                    out.with_suffix('.part').write_text(canonical((a.tolist(),c.tolist())))
                    out.with_suffix('.part').replace(out)
            print(label,kind,lo,hi,round(monotonic()-began,2),nodes[lo],
                  round(float(a[0,lo]),6),flush=True)
            mats.append(a)
            proof.append(c)
        a=np.vstack(mats)
        check(a.shape==(count,count) and np.allclose(a,a.T,atol=5e-6,rtol=1e-6),'mesh reciprocity')
        check(np.min(np.linalg.eigvalsh(a))>0.,'positive mesh')
        return a,np.vstack(proof)
    R,dc=batch(edges,'R')
    if ac:
        L,mag=batch(rm.plane(edges,b,net),'L')
    for i,j in it.product(range(len(nodes)),repeat=2):
        yield dict(net=net,source=src,port1=nodes[i],port2=nodes[j],mesh_mm=h,
            nodes=n,edges=len(edges),mOhm=.5*(R[i,j]+R[j,i]),
            sheet_nH=.5*(L[i,j]+L[j,i]) if ac else "",
            reciprocal_uOhm=1000*abs(R[i,j]-R[j,i]),
            reciprocal_pH=1000*abs(L[i,j]-L[j,i]) if ac else "",
            max_iterations=int(max(dc[:,0])),max_sheet_iterations=int(max(mag[:,0])) if ac else "",
            clip_mm=" ".join(str(v) for v in clip) if clip else "")


def lane(path,items,write=False,backup=None):
    b=authority(path)
    g=groups()
    with TemporaryDirectory() as work:
        solver=Path(work)/'foil'
        subprocess.run(['g++','-O3','-std=c++17','-ffp-contract=off',str(E/'design/foil.cpp'),
                         '-o',str(solver)],check=True)
        for label in items:
            emit('matrix-'+label,run(solver,b,label,g[label],backup),write)


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('board',type=Path)
    ap.add_argument('items',nargs='+')
    ap.add_argument('--write',action='store_true')
    ap.add_argument('--checkpoint',type=Path)
    args=ap.parse_args()
    if args.checkpoint:
        args.checkpoint.mkdir(exist_ok=True)
    lane(args.board,args.items,args.write,args.checkpoint)

