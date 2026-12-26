"""Cross-check the public temperature and voltage specific models for C408 and siblings.

No network access. The manufacturer's circuit files remain with the operator.
The CSV files contain reduced measurements and conditional engineering decisions.
"""
import argparse
import csv
from hashlib import sha256
from io import StringIO
from itertools import product
import json
import math
import os
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory
import numpy as np

HERE=Path(__file__).resolve().parent
E=HERE.parent
MPN='MCAST32MSB7226KPNA01'
T=(-55,-40,0,25,60,85,125)
RAIL=('0','0.6','1.2','1.8','2.4','2.7','3','3.46')
V=RAIL+('4.6','5','5.1')
ALT='MCASL32MSB7476KPNA01'
PARTS=((MPN,'260115','3.0',V),(ALT,'251203','1.0',RAIL))
F=(100,1000,10000,25000,50000,100000,385000,440000,560000,570000,775000,1000000,2000000)
REFS={'C201','C204','C151','C155','C156','C157','C803','C408','C411','C175','C179'}


def issue():
    parts=json.loads((E/'parts.json').read_bytes())
    assert {k for k,p in parts.items() if p.get('MPN')==MPN and not p['dnp']}==REFS
    for ref in REFS:
        assert parts[ref]['LCSC']=='C5372271' and '22u' in parts[ref]['Value']
    assert parts['C801']['MPN']=='C0805C106J8RACAUTO'


def render(rows):
    s=StringIO()
    for n,r in enumerate(rows):
        if n==0:
            out=csv.DictWriter(s,fieldnames=list(r),lineterminator='\n')
            out.writeheader()
        out.writerow({k:format(v,'.10g') if isinstance(v,float) else v for k,v in r.items()})
    return s.getvalue().encode()


def parse(buf,t,v,part,ref,rev):
    # Only the public user-specified passive netlist is supported.
    text=buf.decode('ascii')
    assert text.startswith('* '+part+' ') and f'TAIYO YUDEN Control No. {ref}' in text
    assert 'Version '+rev in text
    assert f'Temperature = {t} [degC] , DC Bias Voltage = {v} [V]' in text
    elements=[]
    units=dict(p=1.e-12,n=1.e-9,u=1.e-6,m=1.e-3,k=1.e3,meg=1.e6)
    for row in text.splitlines():
        if not row.strip() or row[0] in '*.':
            continue
        key,a,b,value=row.split()
        assert key[0] in 'CLR' and a.isdecimal() and b.isdecimal() and a!=b
        m=re.fullmatch(r'(\d+(?:\.\d+)?)(p|n|u|m|k|meg)?',value.lower())
        assert m is not None
        x=float(m[1])*units.get(m[2],1.)
        assert math.isfinite(x) and x>0
        elements.append((key[0],int(a),int(b),x))
    assert len(elements)==36
    return elements


def solve(parts,freq):
    # Independent complex nodal solution with a one ampere AC test, terminal
    # two grounded. Include each inductor current as a separate unknown to
    # avoid subtracting huge shunt admittances at 100 Hz.
    nodes=sorted({n for _,a,b,_ in parts for n in (a,b)}-{2})
    labels={n:i for i,n in enumerate(nodes)}
    size=len(nodes)+sum(k=='L' for k,*_ in parts)
    matrix=np.zeros((size,size),dtype=complex)
    rhs=np.zeros(size,dtype=complex)
    rhs[labels[1]]=1.
    j=2j*math.pi*freq
    branch=len(nodes)
    for key,a,b,value in parts:
        vec=np.zeros(size)
        if a!=2:
            vec[labels[a]]=1.
        if b!=2:
            vec[labels[b]]=-1.
        if key=='L':
            matrix[branch,:]=vec
            matrix[:,branch]=vec
            matrix[branch,branch]=-j*value
            branch+=1
        else:
            y=j*value if key=='C' else 1./value
            matrix+=y*np.outer(vec,vec)
    solution=np.linalg.solve(matrix,rhs)
    assert np.max(abs(matrix@solution-rhs))<1.e-7
    return complex(solution[labels[1]])


def spice(parts):
    with TemporaryDirectory() as tmp:
        content=['TY 226 terminal comparison','I0 0 1 DC 0 AC 1 0']
        for i,(key,a,b,x) in enumerate(parts):
            content.append(f'{key}{i+1} {0 if a==2 else a} {0 if b==2 else b} {x:.16g}')
        content+=['.control','set numdgt=15','set wr_singlescale','set appendwrite']
        for freq in F:
            content.extend([f'ac lin 1 {freq} {freq}','wrdata z.txt v(1)'])
        content.extend(['quit','.endc','.end',''])
        src=Path(tmp)/'run.cir'
        src.write_text('\n'.join(content))
        result=subprocess.run([os.environ['NGSPICE'],'-n','-b',src.name],cwd=tmp,
                stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=40)
        assert result.returncode==0 and not re.search('abort|failed|error:',result.stdout,re.I)
        data=np.loadtxt(Path(tmp)/'z.txt')
        assert data.shape==(len(F),3) and np.array_equal(data[:,0],F)
    return data[:,1]+1j*data[:,2]


def panel(folder,inventory=PARTS):
    for part,ref,rev,grid in inventory:
      for t,v in product(T,grid):
        name=f't{t}_v{v}.cir'
        buf=(folder/part/name).read_bytes()
        parts=parse(buf,t,v,part,ref,rev)
        expected=spice(parts)
        for f,check in zip(F,expected,strict=True):
            z=solve(parts,f)
            assert z.real>0 and abs(z-check)<max(1.e-10,abs(z)*1.e-7),(t,v,f,z,check)
            yield dict(MPN=part,degC=t,V=v,Hz=f,model=sha256(buf).hexdigest(),
                       R_mOhm=z.real*1000,X_mOhm=z.imag*1000,
                       series_uF=-1.e6/(2.*math.pi*f*z.imag) if z.imag<0 else '',
                       independent='within 0.1 ppm or 0.1 nOhm',status='HOLD')


def audit(source,inventory=PARTS):
    seq=[(part,t,v,f) for part,ref,revision,grid in inventory for t,v,f in product(T,grid,F)]
    hashes={}
    values={}
    for record,k in zip(source,seq,strict=True):
        part,t,v,f=k
        assert record['status']=='HOLD' and record['independent']=='within 0.1 ppm or 0.1 nOhm'
        assert (record['MPN'],int(record['degC']),record['V'],int(record['Hz']))==k
        ident=record['model']
        assert re.fullmatch('[a-f0-9]{64}',ident) and hashes.setdefault(k[:3],ident)==ident
        r,x=map(float,(record['R_mOhm'],record['X_mOhm']))
        assert 0.<r<2000. and abs(x)<1.e6
        if x<0.:
            c=float(record['series_uF'])
            assert math.isclose(2.*math.pi*f*c*(-x),1.e9,rel_tol=2.e-9)
            values[k]=c
        else:
            assert not record['series_uF'] and f>100000
    assert len(set(hashes.values()))==len(hashes)==sum(len(T)*len(k[3]) for k in inventory)
    return values


def capacity(vals):
    # No repeated thermal or DC penalty. The specified points include
    # both. Use 0.90 initial, joint bias and a separate stress for life.
    for t,f,age in product(T,F[:6],(.70,.85,.90,1.)):
        c=vals[MPN,t,'5.1',f]
        for channel in ('C408','C411','C151','C175'):
            yield dict(reference=channel,degC=t,Hz=f,age=age,bias_V=5.1,
                       typical_uF=c,low_uF=c*.9*age,spare_uF=c*.9*age-7.7,status='HOLD')


def life(vals):
    # Cross independent remaining life of small bypasses and C801 with
    # converter side count and remote count. Keep C803 on its actual code.
    # The insertion points are only a study. No change to the issue BOM.
    with (E/'auxiliary/bank-life-HOLD.csv').open() as f:
        bank=list(csv.DictReader(f))
    table=[r for r in bank if float(r['years'])==10. and
           float(r['reference_h'])==1. and float(r['bias22'])==1.]
    assert len(table)==24
    for t,f,n,m in product(T,F[:6],(0,1,2),(0,1)):
        per=vals[MPN,t,'3.46',f]
        alt=vals[ALT,t,'3.46',f]
        for r in table:
            age,small,k=map(float,(r['age_factor_others'],r['bias_small'],r['bias801']))
            extra=.8*.85*age*small
            c801=float(r['C801_uF'])
            local=((4-n)*per+n*alt)*.9*age+.1*extra
            remote=((2-m)*per+m*alt)*.9*age+6.4*extra+c801
            card=per*.9*age+.1*extra
            yield dict(degC=t,Hz=f,local47=n,remote47=m,age=age,small=small,
                       k801=k,adjacent_uF=c801,typical22_uF=per,typical47_uF=alt,
                       local_uF=local,remote_uF=remote,switched_uF=card,
                       low_local_uF=local-53.,low_remote_uF=remote-38.,
                       low_card_uF=card-12.,status='HOLD')


def charge(vals):
    with (E/'auxiliary/charge-integral-HOLD.csv').open() as fd:
        earlier=list(csv.DictReader(fd))
    slopes=[r for r in earlier if r['profile']=='flat']
    extra=float(slopes[0]['avg_C_uF'])-6*22*1.265-10.*1.265
    assert abs(extra-11.871834)<2.e-6
    high=10*1.56+extra
    volts=[float(v) for v in RAIL]
    top=volts[-1]
    def transfer(c,rise):
        # 10 mA current allowance already included in 100 mA.
        return .1005+(.253+c*top*.001/rise)*top/(.80*4.55)

    for r in slopes:
        assert abs(transfer(float(r['avg_C_uF']),float(r['t_rise_ms']))-float(r['average_5V_A']))<5.e-9
    assert len(slopes)==7 and len(earlier)==49
    for t,f,n in product(T,F[:6],range(4)):
        def trial(v):
            return 1.10*((6-n)*vals[MPN,t,v,f]+n*vals[ALT,t,v,f])+high
        series=[trial(v) for v in RAIL]
        for kind in ('reference','initial-and-temperature','upper-stress'):
            if kind=='reference':
                points=series
            elif kind=='initial-and-temperature':
                points=[((6-n)*22+n*47)*1.265+extra+12.65]*len(series)
            else:
                points=[((6-n)*22+n*47)*1.56+high]*len(series)
            # Voltage-dependent linear interpolants. Never infer a
            # bounded transient charge from a single high-bias sample.
            peak=max(points)
            mean=sum((x+y)*.5*(b-a) for x,y,a,b in
                     zip(points,points[1:],volts,volts[1:]))/top
            assert 0<mean<=peak+1.e-10
            for r in slopes:
                rise=float(r['t_rise_ms'])
                avg=transfer(mean,rise)
                draw=transfer(peak,rise)
                yield dict(degC=t,Hz=f,total47=n,scenario=kind,rise_ms=rise,
                           avg_uF=mean,peak_uF=peak,charge_uC=mean*top,
                           area_to_235_uF=235.-mean,slope_to_235_uF=235.-peak,
                           avg_A=avg,peak_A=draw,avg_spare_mA=930.-1000*avg,
                           peak_spare_mA=930.-1000*draw,status='HOLD')


def reports(raw):
    d=audit(raw)
    return {name:render(fn(d)) for name,fn in (
            ('reservoir',capacity),('floor',life),('ramp',charge))}


def checks(rows):
    def probe(data):
        try:
            audit(data)
        except (ValueError,AssertionError,KeyError):
            return
        raise ValueError('invalid TY evidence accepted')
    for k,v in dict(V=7,degC=125,model='bad',Hz=200.,R_mOhm=0.,
                    X_mOhm=2.,series_uF='nan',independent='only',status='PASS').items():
        probe([dict(rows[0],**{k:v}),*rows[1:]])
    probe(rows[:-1])
    probe([rows[1],rows[0],*rows[2:]])
    probe([dict(rows[0],model=rows[-1]['model']),*rows[1:]])
    d=audit(rows)
    assert 13.28<d[MPN,-40,'3.46',1000]<13.29
    assert 29.18<d[ALT,-40,'3.46',1000]<29.19
    assert 11.65<d[MPN,-40,'5.1',1000]<11.66
    a=[r for r in life(d) if r['degC']==-40 and r['Hz']==1000 and r['age']==.90
       and r['small']==.95 and r['k801']==1. and r['local47']==r['remote47']]
    assert len(a)==2
    assert a[0]['local_uF']<43.10 and a[0]['remote_uF']<32.12 and a[0]['switched_uF']<10.82
    assert a[1]['local_uF']>55.96 and a[1]['remote_uF']>44.99 and a[1]['low_card_uF']<0.
    assert any(r['local47']==1 and r['age']==.90 and r['low_local_uF']<0 for r in life(d))
    c=[r for r in charge(d) if r['total47']==2 and r['rise_ms']==1.5]
    assert all(r['peak_A']>.93 for r in c if r['scenario']=='upper-stress')
    assert all(r['peak_A']<.93 for r in c if r['scenario']=='reference')


def sources(inventory=PARTS):
    # Offline request list only. Do not upload a netlist or design.
    for part,ref,rev,grid in inventory:
        for t,v in product(T,grid):
            url=('https://spyce.yuden.co.jp/TYSPYCE/ap/C/download?productNo='+
                 f'{part}&temperature={t}&dcbias={v}&target=spice')
            yield dict(relative=f'{part}/t{t}_v{v}.cir',URL=url,revision=rev,control=ref)


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    mode=cli.add_mutually_exclusive_group()
    mode.add_argument('--simulate',action='store_true')
    mode.add_argument('--sources',action='store_true')
    opts=cli.parse_args()
    assert __debug__
    if opts.sources:
        print(render(sources()).decode(),end='')
    else:
        issue()
        path=HERE/'bias-HOLD.csv'
        with path.open() as f:
            rows=list(csv.DictReader(f))
        if opts.simulate:
            folder=Path(os.environ['TY_MLCC_MODELS'])
            assert render(panel(folder))==path.read_bytes()
        checks(rows)
        for key,raw in reports(rows).items():
            assert (HERE/('bias-'+key+'-HOLD.csv')).read_bytes()==raw,key
        print('133 model identities',len(rows),'AC points, 12 adverse controls. HOLD')
