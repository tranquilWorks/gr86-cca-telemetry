"""Check the split-return copper on the proposed 20k/499/20k/625 circuit.

Consume one full eight-drive ground matrix in milliohms for each mesh.
For a directory, check full.csv against its oil-ground-<pitch>.csv too.
A path to a raw CSV alone is also accepted. Label with <pitch>=<path>
to specify the pitch in mm when the raw file has an arbitrary name.

Recompute the 1,260 current distributions before reducing the three
physical D returns. Evaluate opposing shifts of the 1k, 2k and 10k arms
and bound an additional 1.35 mA between arbitrary endpoints. CSV on stdout.
"""
import argparse
import re
from tempfile import TemporaryDirectory

import csv
from pathlib import Path
import math
from itertools import product
import sys

if not __debug__:
    raise SystemExit('Assertions must be enabled')
sys.dont_write_bytecode = True
E = Path(__file__).resolve().parents[1]
sys.path[:0]=[str(E/'oil_study'),str(E/'auxiliary')]
from gain import noise, TINY, choice
from ground import responses

SIGNS=tuple(product((-1.,1.),repeat=3))
W=tuple(1./d for d in (1000.,2000.,10000.))
WEIGHTS=tuple(g/sum(W) for g in W)
assert WEIGHTS==(.625,.3125,.0625)
INPUTS=[f'R{ref}.2' for ref in (512,514,522,524,516,517,526,527)]
SITES = INPUTS + (
    "C511.2 C521.2 U905.1 U905.2 U905.4 U905.5 U905.8 C901.2 C902.2 C905.2 "
    "C906.2 U903.4 U904.4 U904.5 C513.2 C523.2 U201.1 U201.40 C201.2 C202.2 "
    "C203.2 C204.2 U401.3 U401.8 U401.12 U401.19 U402.1 U404.4 U405.2 C404.2 "
    "J201.3 J202.2 J203.2 TP213.1 U801.2 U804.4 U806.5 J801.6 C801.2 C121.2 "
    "C122.2 C128.2 C127.2 U121.14 U1401.1 U1401.4 C1402.2 C1408.2 C155.2 C156.2 "
    "U1002.2 U1001.7 U1102.5 F1.1 F1.2 J701.2 J702.2 J703.2 J704.2 J705.2 "
    "U1201.2 J1201.A1 J1201.A12 C1201.2 C507.2 C503.2 C504.2 U501.9 U151.3 "
    "U151.4 U151.5 U151.17 C162.2 U1101.9 U1103.4 TP123.1 TP103.1 U502.4"
).split()
LEFT=(0,1,4,5)
RIGHT=(2,3,6,7)
SHIFT=.002
# Gain envelope for C/D at ±0.2 percent. The common coefficient bounds
# |1-G| by 0.21. The reference floor 3.912 V and ratio 0.9457 include
# the operating corners independently of the signed copper shifts.
MULT=32*(1+SHIFT)/(1-SHIFT)
COMMON=.21
SPARE=noise(choice,TINY,1000.)['spare_3sigma_ppm']
assert choice==(20000.,499.,20000.,625.) and TINY==(2,)*4
STATES=(
    ('acquire',.130,.120,0.),('mount',.240,.230,.244),
    ('mount-veto',.240,.2313,.244),('write',.240,.235,.1836),
    ('write-veto',.240,.236,.1836),('no-card',.240,.235,0.),('over',.400,.235,.244))


def prepare(name, sequence):
    match=re.match(r'^(0[.]\d+)=(.+)$',name)
    path=Path(match[2] if match else name)
    if path.is_dir():
        raw=path/'full.csv'
        reduced,=path.glob('oil-ground-*.csv')
        pitch=float(reduced.stem[len('oil-ground-'):])
        assert not match or pitch==float(match[1])
    else:
        raw=path
        reduced=None
        suffix=re.search(r'0[.]\d+$',raw.stem)
        pitch=float(match[1]) if match else (float(suffix[0]) if suffix else None)
    if pitch is not None:
        assert 0.<pitch<1.
    assert raw.is_file()
    return pitch if pitch else sequence+1,raw,reduced


def split(p,r):
    assert 0.<=r<3.912e6 and p>=0.
    return (p+.9457*r)/(3.912-r/1.e6)


def table(path, k):
    with path.open(newline='') as f:
        data=list(csv.reader(f,strict=True))
    assert data[0]==['pickup']+INPUTS[:k]
    assert [r[0] for r in data[1:]]==SITES
    result={r[0]:tuple(map(float,r[1:])) for r in data[1:]}
    assert len(result)==len(SITES)
    assert all(len(v)==k and all(math.isfinite(x) for x in v)
               for v in result.values())
    assert all(x==0. for x in result['U502.4'])
    return result


def review(pitch,raw,reduced,tmp):
    A=table(raw,8)
    assert all(A[p][i]>0. for i,p in enumerate(INPUTS))
    assert max(abs(A[INPUTS[i]][j]-A[INPUTS[j]][i])
               for i,j in product(range(8),repeat=2))<1.e-7

    def weighted(v,indices,signs=(0.,)*3):
        g=tuple(w/(1.+SHIFT*s) for w,s in zip(W,signs))
        return math.fsum(v[i]*r for i,r in zip(indices[1:],g))/sum(g)
    def project(v):
        return v[0],weighted(v,LEFT),v[2],weighted(v,RIGHT)
    if reduced is None:
        reduced=tmp/'projection.csv'
        with reduced.open('w',newline='') as f:
            c=csv.writer(f)
            c.writerow(['pickup']+INPUTS[:4])
            for k,row in A.items():
                c.writerow((k,row[0],sum(row[i]*w for i,w in zip(LEFT[1:],WEIGHTS)),
                              row[2],sum(row[i]*w for i,w in zip(RIGHT[1:],WEIGHTS))))
    D4=table(reduced,4)
    assert max(abs(t-d) for key,row in D4.items()
               for t,d in zip(project(A[key]),row))<1.e-10

    def solve(branches):
        return [1.e3*math.fsum(i*(A[h][j]-A[l][j]) for h,l,i in branches) for j in range(8)]
    def costs(v,side):
        b=v[side[0]]
        t=weighted(v,side)
        m=MULT
        pm=max(abs(b-weighted(v,side,sign)) for sign in SIGNS)
        return (m*abs(b-t)+COMMON*abs(b),
                m*pm+COMMON*abs(b),pm,abs(b))
    j=0
    primary={True:[],False:[]}
    merged=list(responses(reduced))
    for cpu_site,other in (('U201.1','C204.2'),('U201.40','C204.2'),('U201.40','U201.40'),
                           ('U201.1','U1001.7'),('U201.1','U1002.2')):
        for supply,vin in product(('U151.3','U151.4','U151.17'),(8.,12.,16.)):
            for phase,cpu,dig,sd in STATES:
                for target in ('local','system','display','display-peak'):
                    current=cpu+dig+.003+sd
                    legs=[(cpu_site,supply,cpu),(other,supply,dig),('J801.6',supply,sd),('U804.4',supply,.003)]
                    if target!='local':
                        base=current*3.46/(4.55*.8)
                        sense=.085*5.1/(4.65*.70)+.005
                        full=(base+sense+.024106)*5.1/(vin*.8)
                        legs.extend([(supply,'U121.14',base),('U401.8','U121.14',.024106),
                                     ('U1401.4','U121.14',sense),('U121.14','F1.1',full)])
                        legs.extend([(f'J70{n}.2','U1401.4',i) for n,i in enumerate((.010,.025,.020,.020),1)])
                    if target.startswith('display'):
                        legs.append(('J705.2','F1.1',.75 if target=='display' else .90))
                    v=solve(legs)
                    B,D,T,R=project(v)
                    x=merged[j]
                    j+=1
                    assert x['phase']==phase and x['source']==vin and x['return_pad']==supply
                    assert x['model']==target and x['cpu']==cpu_site and x['logic']==other
                    assert max(abs(x['signed_uV']-(B-D)),abs(x['exc_uV']-(T-R)),
                               abs(x['signal_B_uV']-B),abs(x['exc_B_uV']-T))<1.e-7
                    status=phase!='over' and target!='display-peak' and other!='U201.40'
                    assert x['primary']==status
                    primary[status].append(costs(v,LEFT)+costs(v,RIGHT))
    assert j==1260 and len(primary[True])==648 and len(merged)==j
    # Additional DC loading. Oppose each physical branch at its maximum.
    # First term allows up to 380uA on each input divider, .21 mA in
    # each feedback network, and .17 mA return for R1218 anywhere.
    # Conservative endpoint bounds from the symmetric positive Green's
    # matrix and the maximum principle. For transfer gB-gDi between
    # U502.4 and any pad the extrema occur at B and Di. Arbitrary
    # source/return pairs can differ by their sum (i.e. R(B,Di)).
    def self_bound(side):
        b=side[0]
        z=max(A[INPUTS[b]][b]+A[INPUTS[d]][d]-2*A[INPUTS[b]][d] for d in side[1:])
        y=A[INPUTS[b]][b]
        peak_mA=.38*2+.21*2+.17
        assert z>0. and y>0.
        return peak_mA*(MULT*z+COMMON*y)
    own=[self_bound(side) for side in (LEFT,RIGHT)]
    for ok,plate in primary.items():
        u,v,p,b,x,y,q,t=map(max,zip(*plate))
        yield record(pitch if pitch<1 else 'matrix-'+str(pitch), ok, len(plate),
                     split(u,x),v,y,p,b,q,t,*own)


def record(pitch,ok,cases,nominal,s,r,p,b,q,t,own_s,own_r):
    total=split(s+own_s,r+own_r)
    return dict(mesh_mm=pitch,scope='primary' if ok else 'overload',
                cases=cases,nominal_ppm=nominal,
                split_signal_uV=p,split_ref_uV=q,B_signal_uV=b,B_ref_uV=t,
                route_signal_uV=s,route_ref_uV=r,route_ppm=split(s,r),
                self_signal_uV=own_s,self_ref_uV=own_r,combined_ppm=total,
                remaining_ppm=SPARE-total)


def aggregate(rows,ok):
    group=[r for r in rows if r['scope']==('primary' if ok else 'overload')]
    def peak(k):
        return max(r[k] for r in group)
    # The nominal entry is the worst individual matrix. For all other
    # entries decouple even the worst common and differential terms.
    p,b=peak('split_signal_uV'),peak('B_signal_uV')
    q,t=peak('split_ref_uV'),peak('B_ref_uV')
    return record('envelope',ok,sum(r['cases'] for r in group),
                  peak('nominal_ppm'),MULT*p+COMMON*b,MULT*q+COMMON*t,
                  p,b,q,t,peak('self_signal_uV'),peak('self_ref_uV'))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('matrix',nargs='+',help='matrix directory, full CSV or <pitch>=<CSV>')
    args=parser.parse_args()
    items=[prepare(name,i) for i,name in enumerate(args.matrix)]
    assert len({p for p,_,_ in items})==len(items), 'duplicate pitch'
    assert len({f.resolve() for _,f,_ in items})==len(items), 'duplicate matrix'
    with TemporaryDirectory() as td:
        rows=[row for item in sorted(items) for row in review(*item,Path(td))]
    rows+=[aggregate(rows,ok) for ok in (True,False)]
    writer=csv.DictWriter(sys.stdout,fieldnames=list(rows[0]),lineterminator='\n')
    writer.writeheader()
    for row in rows:
        writer.writerow({k:format(v,'.12g') if isinstance(v,float) else v
                         for k,v in row.items()})


if __name__=='__main__':
    main()
