"""Read archived public Y-SIM responses. No network and no untrusted netlist execution."""
import argparse
import csv
import hashlib
import io
import json
import math
import os
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

HERE=Path(__file__).resolve().parent
PARTS={
    'C1210C106J3RACAUTO':'Y_SIM_public',
    'C0805C106J8RACAUTO':'Y_SIM_801',
    'C1206X106J3RACAUTO':'Y_SIM_1206',
    'C1210X106J3RACAUTO':'Y_SIM_FT',
}
FITTED,REMOTE,SHORT,FLEX=PARTS
T=(-55,-40,0,25,60,85,125)
V=(0.,.6,1.2,1.8,2.4,2.7,3.,3.4,3.5,5.1)
H=(1000,100000,560000)
MATCH=('TCC','Vbias','VCAC')
RANGE=sorted(set(range(-55,126,5))|{-54,-41,-39,124})
DENSE=sorted(set(RANGE)|set(range(-41,-28)))
ALIASES={'cap':'Cap,Ind','imp':'Imp,ESR','spice':'Spice',**{k:k for k in MATCH}}
OUT=HERE/'k-model-HOLD.csv'
BAD='INFORMATION ONLY / HOLD'


def dense(part):
    return DENSE if part in (FITTED,REMOTE) else RANGE


def manifest(part):
    for tolerance in ('J','K'):
        for mode in MATCH:
            yield tolerance,mode,25,0.,10000
        for t in (dense(part) if tolerance=='J' else [-55,25,125]):
            for v in (V if tolerance=='J' and t in T else [3.5]):
                yield tolerance,'cap',t,v,10000
            if t in T:
                yield tolerance,'imp',t,3.5,10000
                for f in (H if tolerance=='J' else (100000,)):
                    yield tolerance,'spice',t,3.5,f


def path(tol,mode,t,v,h):
    tag=tol+'_'+mode
    if mode not in MATCH:
        tag+=f'_{t}_{v}'
    return tag+(f'_{h}.ckt' if mode=='spice' else '.json')


def xy(series):
    pts=tuple((j['x'],j['y']) for j in series['points'])
    assert all(math.isfinite(a) and math.isfinite(b) for a,b in pts)
    assert all(a[0]<b[0] for a,b in zip(pts,pts[1:]))
    return pts


def chart(doc,part,tol,mode,t,v,h,*,nominal=1e7,rating=None):
    r=doc['request']
    assert r['plotType']==ALIASES[mode] and r['session']==''
    assert r['calculated']==r['combine']=='No' and r['ind']==r['res']==0
    assert (r['start'],r['stop'],r['line'],r['path'])==(100,10_000_000,'50','Shunt')
    assert r['freqList']==[1e4,5e4,1e5,5e5,1e6,5e6,1e7]
    assert r['spiceFileFormat']=='CKT' and r['spiceFreq']==h
    combo,p=r['parts']
    assert combo['kemetPn']=='Combined' and combo['instances']==0
    assert p['kemetPn']==part and p['basePn']==part.replace('106J','106K').replace('475J','475K')
    assert p['tolerance']['select']==tol and p['instances']==1 and not p['hidden']
    assert p['appDef']=='Automotive' and p['capValue']==nominal and p['dielectric']=='X7R'
    assert p['maxTemp']==125 and p['voltageRating']==(rating if rating is not None else 10 if part==REMOTE else 25)
    a=p['param']
    assert a['qty']['select']==1 and a['bias']['select']==v and a['tempAmbient']['select']==t
    assert a['bias']['step']==.1 and a['tempAmbient']['step']==1
    seq=[s for s in doc['seriesList'] if s['points']]
    assert all(s['kemetPn']==part for s in seq)
    kind=[(s['yLabel'],s['yUnit']) for s in seq]
    data=tuple(xy(s) for s in seq)
    if mode in MATCH:
        assert kind==[('Capacitance Change','%')]
        assert doc['xUnit']==('°C' if mode=='TCC' else 'V')
        points,=data
        assert (len(points),points[0][0],points[-1][0])=={
            'TCC':(228,-55,124.199821),'Vbias':(100,0,p['voltageRating']*.99),
            'VCAC':(200,0,2.5)}[mode]
        assert all(-100<y<100 for x,y in points)
    else:
        assert doc['xUnit']=='Hz' and all(y>0 for s in data for x,y in s)
        if mode=='cap':
            assert kind==[('Capacitance','F'),('Inductance','H')]
            large,small=data
            assert len(large)>200 and large[-1][0]<small[0][0]
            groups=(large+small,)
        else:
            assert kind==[('Impedance','Ω'),('ESR','Ω')] and len(data)==2
            groups=data
        for points in groups:
            assert len(points)==251
            # Bind the actual rounded frequency axis including 549540.5625 Hz.
            assert digest([x for x,_ in points])=='dbfec523366008b34369f99540a62773c3316bb2ceda98b253e7325dcf743517'
    return data


# Accept the seven passive branches only. Generate our own deck with the
# validated positive scalar values. Do not pass supplier text to a simulator.
NETWORK=('R1 3 4','R2 2 5','R3 1 6','L1 1 2','L2 2 3','C1 4 6','C2 5 6')


def passive(data,part,t,v,h):
    text=data.decode('ascii').splitlines()
    assert text[:3]==[f'.SUBCKT {part} 1 6',f'*Temp = {t}?C, Bias = {v}VDC, Center Frequency = {h} Hz',
                      '*KEMET Model RLC Cerm']
    assert text[-1]=='.ENDS'
    result=[]
    for line,key in zip(text[3:-1],NETWORK,strict=True):
        name,value=line.rsplit(' ',1)
        assert name==key and re.fullmatch(r'[0-9.]+(?:E[-+]?[0-9]+)?',value)
        number=float(value)
        assert math.isfinite(number) and 0<number<=1.e10
        result.append(number)
    assert 1.e-6<result[5]<20.e-6 and result[2]>1.e6
    return tuple(result)


def circuit(values,h):
    r,u,g,l,m,c,p=values
    jw=2j*math.pi*h
    top=r+jw*m+1/(jw*c)
    aux=u+1/(jw*p)
    primary=jw*l+1/(1/top+1/aux)
    return 1/(1/g+1/primary)


def spice(values,h):
    deck=['Joint response cross-check','I0 0 1 AC 1']
    for key,n in zip(NETWORK,values,strict=True):
        deck.append(f"{key.replace(' 6',' 0')} {n:.17g}")
    deck+=['.control','set numdgt=15',f'ac lin 1 {h} {h}','wrdata z.txt v(1)','quit','.endc','.end','']
    with TemporaryDirectory() as folder:
        src=Path(folder)/'a.cir'
        src.write_text('\n'.join(deck))
        r=subprocess.run([os.environ['NGSPICE'],'-n','-b',str(src)],cwd=folder,check=True,
            stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=20)
        assert not re.search('abort|failed|error:',r.stdout,re.I)
        freq,real,imag=map(float,(Path(folder)/'z.txt').read_text().split())
        assert h==freq
        return complex(real,imag)


def lerp(series,target):
    for (a,x),(b,y) in zip(series,series[1:]):
        if a<=target<=b:
            return x+(y-x)*(target-a)/(b-a)
    raise ValueError('no extrapolation')


def digest(items):
    return hashlib.sha256(json.dumps(items,separators=(',',':'),allow_nan=False).encode()).hexdigest()


def inspect(root,part):
    models={}
    seen={}
    files=list(manifest(part))
    assert len(files)==len(set(files))==(155 if part in (FITTED,REMOTE) else 147)
    for keys in files:
        tol,mode,t,v,h=keys
        name=path(*keys)
        src=(root/PARTS[part]/name).read_bytes()
        model=passive(src,part,t,v,h) if mode=='spice' else chart(json.loads(src),part,*keys)
        k=(mode,t,v,h)
        if tol=='K':
            assert model==models[k]
        else:
            models[k]=model
        seen[name]=digest(model)
    assert len(seen)==len(files)
    return models,digest(sorted(seen.items()))

SEALS={
    FITTED:'60e96cf35b2706373bd03205b426d05a4010be891620b76715d8213b9ba892f3',
    REMOTE:'c5bf70ff66ca67ae7699662bf611482f5773f884753f2c55e6b6deec4e172ca5',
    SHORT:'c74e3ef588afd98db2e0cf2c9332bac4ce842d430f1944304b2daa475d77f48b',
    FLEX:'a20c3f2be1381e23cb3eb9ab7323626de6f0326f83bd8c955031be01c9a4e86f',
}
F=(100,1000,10000,25000,50000,100000,385000,440000,560000,570000,775000,1000000)
SPICE=HERE/'k-spice-HOLD.csv'
E=HERE.parent


def render(data):
    buf=io.StringIO()
    rows=iter(data)
    head=next(rows)
    writer=csv.DictWriter(buf,fieldnames=list(head),lineterminator='\n')
    writer.writeheader()
    for row in [head,*rows]:
        writer.writerow({k:f'{v:.12g}' if isinstance(v,float) else v for k,v in row.items()})
    return buf.getvalue().encode()


def contrast(p,models):
    for t in T:
        c,l=models['cap',t,3.5,10000]
        z,r=models['imp',t,3.5,10000]
        pts=c+l
        assert len(pts)==len(r)==len(z)==251
        residual=0.
        for i,((f,val),(f1,mag),(f2,res)) in enumerate(zip(pts,z,r,strict=True)):
            assert f1==f==f2 and val>0 and mag>=res>0
            rad=f*2*math.pi
            x=-1/(rad*val) if i<len(c) else rad*val
            residual=max(residual,abs(math.hypot(res,x)/mag-1))
        assert residual<1.e-6
        for h in H:
            k=models['spice',t,3.5,h]
            a=circuit(k,h)
            b=spice(k,h)
            err=abs(a-b)/abs(b)
            assert err<1.e-10 and a.real>0>a.imag
            fc=lerp(c,h)*1.e6
            fr=lerp(r,h)*1.e3
            zc=-1.e6/(a.imag*2*math.pi*h)
            zr=a.real*1e3
            yield dict(MPN=p,degC=t,Hz=h,chart_uF=fc,ngspice_uF=zc,
                       C_difference_pct=100*(zc/fc-1),chart_mOhm=fr,ngspice_mOhm=zr,
                       R_difference_pct=100*(zr/fr-1),chart_Z_residual_ppm=residual*1e6,
                       independent_error_ppm=round(err*1.e6,7),status=BAD)


def sample(p,models,temperatures=None,seal=None):
    tc,dc,ac=[models[k,25,0.,10000][0] for k in MATCH]
    for t in dense(p) if temperatures is None else temperatures:
        for v in V if t in T else [3.5]:
            c,l=models['cap',t,v,10000]
            low,hz=min((y,x) for x,y in c if 100<=x<=1e6)
            for h in F:
                val=lerp(c,h)*1.e6
                esr=lerp(models['imp',t,3.5,10000][1],h)*1.e3 if v==3.5 and t in T else ''
                yield dict(MPN=p,degC=t,V=v,Hz=h,C_uF=val,ESR_mOhm=esr,
                    to_1MHz_floor_uF=low*1.e6,at_Hz=hz,
                    TCC_pct=lerp(tc,t) if t<=tc[-1][0] else '',
                    TCC_min_pct=min(y for x,y in tc),Vbias_pct=lerp(dc,v),
                    VCAC_min_pct=min(y for x,y in ac),VCAC_1V_pct=lerp(ac,1.),
                    model_digest=seal or SEALS[p],status=BAD)


def fetch():
    root=Path(os.environ['KEMET_YSIM']).resolve(strict=True)
    raw,compared=[],[]
    for part in PARTS:
        a,fingerprint=inspect(root,part)
        assert fingerprint==SEALS[part],(part,fingerprint)
        raw.extend(sample(part,a))
        compared.extend(contrast(part,a))
    return {OUT:render(raw),SPICE:render(compared)}


def audit(archive,compared,*,parts=PARTS,schedule=dense,seals=SEALS,count=5184,low_band=None):
    result={}
    for p in parts:
        for t in schedule(p):
            for v in V if t in T else [3.5]:
                for h in F:
                    r=next(archive)
                    assert r['status']==BAD and r['MPN']==p and r['model_digest']==seals[p]
                    assert (int(r['degC']),float(r['V']),int(r['Hz']))==(t,v,h)
                    c=float(r['C_uF'])
                    assert 0<float(r['to_1MHz_floor_uF'])<=c<50
                    assert 100<=float(r['at_Hz'])<=1.e6
                    if t in T and v==3.5:
                        # Original 10 uF parser has a 20 ohm range guard.
                        # Preserve explicitly identified out-of-range observations
                        # for additional smaller values, not as service passes.
                        special=(low_band or {}).get((p,t,h))
                        if special is None:
                            assert 0<float(r['ESR_mOhm'])<2.e4
                        else:
                            assert h==100 and float(r['ESR_mOhm'])==special>=2.e4
                    else:
                        assert not r['ESR_mOhm']
                    assert bool(r['TCC_pct'])==(t!=125)
                    assert -15<float(r['TCC_min_pct'])<0
                    assert -100<float(r['Vbias_pct'])<=10 and -30<float(r['VCAC_min_pct'])<0
                    assert abs(float(r['VCAC_1V_pct']))<.1
                    result[p,t,v,h]=r
    assert next(archive,None) is None and len(result)==count
    for p in parts:
        for t in T:
            for h in H:
                r=next(compared)
                q=result[p,t,3.5,h]
                assert (r['MPN'],int(r['degC']),int(r['Hz']))==(p,t,h)
                assert r['status']==BAD and 0<=float(r['chart_Z_residual_ppm'])<1
                assert 0<=float(r['independent_error_ppm'])<1.e-4
                for col,unit,k in (('C','uF','C_uF'),('R','mOhm','ESR_mOhm')):
                    orig=float(q[k])
                    actual=float(r['ngspice_'+unit])
                    assert orig==float(r['chart_'+unit]) and actual>0
                    assert abs((actual/orig-1)*100-float(r[col+'_difference_pct']))<2.e-8
    assert next(compared,None) is None
    return result


def read(buf):
    return csv.DictReader(io.StringIO(buf.decode()))


def report(*,write=False,simulate=False):
    if not __debug__:
        raise ValueError('Assertions must be enabled')
    if simulate:
        raw=fetch()
    else:
        assert not write
        raw={q:q.read_bytes() for q in (OUT,SPICE)}
    values=audit(read(raw[OUT]),read(raw[SPICE]))
    for dest,data in raw.items():
        if write:
            dest.write_bytes(data)
        else:
            assert data==dest.read_bytes()
    return values


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--simulate',action='store_true')
    parser.add_argument('--requests',action='store_true')
    parser.add_argument('--write',action='store_true')
    args=parser.parse_args()
    if args.requests:
        print('MPN,path,tolerance,plotType,degC,V,spice_Hz')
        for p in PARTS:
            for key in manifest(p):
                print(f'{p},{PARTS[p]}/{path(*key)},{key[0]},"{ALIASES[key[1]]}",{key[2]},{key[3]},{key[4]}')
    else:
        values=report(write=args.write,simulate=args.simulate)
        print('Y-SIM response check',len(values),'points, 84 independent circuit comparisons,',
              'new replay' if args.simulate else 'archived comparisons','HOLD')
