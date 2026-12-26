"""Regulator step pressure over the actual 256 port transfer matrix.
No hardware access. Requires a local C++17 compiler for the optional dynamic replay.
"""
import argparse
import csv
from collections import defaultdict
import hashlib
from itertools import product
import math
import os
from pathlib import Path
import subprocess
import tempfile

import channels as c
import review

HERE=Path(__file__).resolve().parent
FILE='3c87c3b4a2ce0b6c212ade3b10c9ae991a5ba583ed4d8fbf9d04f14ce6302791'


def read(root):
    review.inputs(root)
    def table(tag):
        p=root/'buck'/(tag+'-HOLD.csv')
        if tag=='sensor-term-matrix':
            assert not p.is_symlink() and hashlib.sha256(p.read_bytes()).hexdigest()==FILE
        with p.open(newline='',encoding='utf-8') as f:
            return list(csv.DictReader(f))
    path=defaultdict(dict)
    for row in table('sensor-term-matrix'):
        key=row['case'],row['stack'],float(row['manual_nH_mm'])
        path[key][row['drive'],row['read']]=[float(row['R_mOhm'])*.001,float(row['L_nH'])*.001]
    b=defaultdict(dict)
    for row in table('watch-oil-foil'):
        if row['pin']==row['other']:b[row['case']][row['pin']]=float(row['transfer_mOhm'])*.001
    cases=[]
    for row,r in enumerate(table('sensor-term-steps'),start=2):
        if r['design']!='True':continue
        g,h,nt=r['geometry'],r['stack'],float(r['override_nH_mm'])
        wire=max(nt,.20)*.001
        j=b[g]
        orders=['C503','C507','C534','C535','C536','C537',r['port']]
        matrix=[a for u,v in product(orders,repeat=2) for a in path[g,h,nt][u,v]]
        assert len(matrix)==98
        # Native deck conventions differ by connection and by edge polarity.
        assert r['C507_ESR_ohm']=='0.096' and r['port_factor']=='0.2' and r['poly_factor']=='0.64'
        tail=[j['U501.1'],98*wire,.020*1.035+j['R507.1'],22*wire,
              r['U501_ohm'],r['C502_uF'],10.01*.2,float(r['extra_nH'])*.001,
              r['local_uF'],r['ESR'],*matrix,max(1e-7,float(r['external_uF'])),
              *(j[f'C140{a}.1']+j[f'C140{a}.2'] for a in (4,5,6,7))]
        cases.append((row,r,' '.join(str(v) for v in tail)))
    assert len(cases)==216
    return cases


def hypotheses():
    # Model, frequency [Hz], damping, local C [uF], ESR, load and limit.
    yield 0,2500,.50,0.,0.,0.
    for model,fast in product((1,2,3),(False,True)):
        cap=(4.70 if model!=2 else 12.) if not fast else (15.60 if model!=2 else 31.2)
        resistance=.040 if not fast else .003
        drive=(125000*.85/(750 if model!=2 else 1150)/1.0125)*.001
        for hz in (2500,10000,25000,100000):
            yield model,hz,.5,cap,resistance,drive


def conditions(cases,raw):
    # Issued endpoints are the reference. Use the 4500 ppm and ±5 mV
    # reference pressure for both converted stages, no extra loop credit.
    plane=list(c.regulator(4500,5))
    lo,hi=min(plane)[0],max(plane)[0]
    adr=list(c.charge(raw))
    bleed=next(x for x in adr if x['ohm']==619 and x['drift_ppm']==4500)
    for model,hz,z,cap,esr,mx in hypotheses():
        for i,r,tail in cases:
            sign=int(r['sign'])
            supply=float(r['other_reg_A'])
            v=float(r['DC_V'])
            if model:
                v=lo if sign<0 else hi
                supply=(1.99555+bleed['max_regulated_mA'] if sign<0 else
                        bleed['min_regulated_mA'])*.001
            yield dict(row=i,port=r['port'],arm=model,Hz=hz,damping=z,effective_uF=cap,
                  ESR_ohm=esr,direction=sign,rise_us=float(r['edge_us']),regulated_V=v,
                  local_mA=supply*1.e3), (model,sign,v,hz,z,mx or 5.,r['edge_us'],
                  r['fixed_A'],supply,r['C507_ESR_ohm'],cap,esr),tail,r


def process(binary,specs,factor):
    ticket=''.join(' '.join(map(str,(k,args[0],args[1],factor,*args[2:],tail)))+'\n'
                   for k,(_,args,tail,_) in enumerate(specs))
    p=subprocess.run([binary],input=ticket,text=True,capture_output=True,timeout=900)
    if p.returncode:raise ValueError(p.stderr)
    rows=[]
    for i,line in enumerate(p.stdout.splitlines()):
        k,low,high,final,slow,fast,maxfet,back,hi,lo,tlim=map(float,line.split())
        assert k==i and min(low,high,final,slow,fast)>0 and lo<=hi
        x,a,t,r=specs[i]
        rows.append(dict(**x,voltage_floor_V=low,voltage_ceiling_V=high,
            low_spare_mV=1e3*(low-c.LO),high_spare_mV=1e3*(c.HI-high),
            late_V=final,min_source_V=slow,max_source_V=fast,
            maximum_U501_mA=maxfet*1000,max_reverse_U501_mA=back*1000,
            U501_79_spare_mA=79.-maxfet*1000,U501_80_spare_mA=80.-maxfet*1000,
            max_drive_mA=hi*1000,min_drive_mA=lo*1000,current_clipping_us=tlim,
            V256_delta_uV=1e6*max(abs(float(r['low_V'])-low),abs(float(r['high_V'])-high)) if x['arm']==0 else '',
            V256_driven_delta_uV=1e6*abs(float(r['low_V'] if x['direction']<0 else r['high_V'])-
                (low if x['direction']<0 else high)) if x['arm']==0 else '',
            I256_delta_uA=1e6*abs(float(r['u501_peak'])-maxfet) if x['arm']==0 else ''))
    assert len(rows)==len(specs)
    return rows


def tests(root):
    with (root/'buck/sensor-oil-charge-HOLD.csv').open(newline='') as f:_charge_raw=list(csv.DictReader(f))
    return list(conditions(read(root),_charge_raw))


def summarize(x):
    first=x[0]
    assert len(x)==216 and len({d['row'] for d in x})==216
    assert len({d['direction'] for d in x})==2
    def lo(key):return min(x,key=lambda d:d[key])
    def hi(key):return max(d[key] for d in x)
    low=lo('low_spare_mV')
    high=lo('high_spare_mV')
    fet=lo('U501_79_spare_mA')
    guard=lambda d:min(d['low_spare_mV'],d['high_spare_mV'],d['U501_79_spare_mA'])
    def witness(d):return str(d['row'])+' '+d['port']
    return dict(source=['256','5168','5165','5168 less C1405'][first['arm']],Hz=first['Hz'],
       Cceramic_uF=first['effective_uF'],ESR_ohm=first['ESR_ohm'],cases=len(x),
       misses=sum(guard(d)<0 for d in x),under=sum(d['low_spare_mV']<0 for d in x),
       over=sum(d['high_spare_mV']<0 for d in x),
       over79=sum(d['U501_79_spare_mA']<0 for d in x),
       over80=sum(d['U501_80_spare_mA']<0 for d in x),
       low_spare_mV=low['low_spare_mV'],low_witness=witness(low),
       high_spare_mV=high['high_spare_mV'],high_witness=witness(high),
       at79_mA=fet['U501_79_spare_mA'],current_witness=witness(fet),
       at80_mA=fet['U501_80_spare_mA'],source_high_mA=hi('max_drive_mA'),
       source_low_mA=lo('min_drive_mA')['min_drive_mA'],
       max_backwards_mA=hi('max_reverse_U501_mA'),max_limiting_us=hi('current_clipping_us'),
       both_extrema_error_uV=hi('V256_delta_uV'),active_extreme_error_uV=hi('V256_driven_delta_uV'),
       current_error_uA=hi('I256_delta_uA'),status='HOLD')


def run(root):
    specs=tests(root)
    assert len(specs)==216*25
    here=Path(__file__).with_name('response.cpp')
    with tempfile.TemporaryDirectory(prefix='response-256-') as d:
        binary=Path(d)/'response'
        subprocess.run(['c++','-std=c++17','-O3','-ffp-contract=off','-Wall','-Wextra','-Werror',
                   '-o',str(binary),str(here)],check=True,timeout=300)
        rows=process(binary,specs,1)
        merged=[summarize(rows[i:i+216]) for i in range(0,len(rows),216)]
        def indices(p):
            return [min(range(p,p+216),key=lambda j:rows[j][k]) for k in
                     ('low_spare_mV','high_spare_mV','U501_79_spare_mA')]
        ids=sorted({q for i in range(0,len(rows),216) for q in indices(i)})
        test=[specs[k] for k in ids]
        ref=[process(binary,test,f) for f in (2,4)]
        changes=[]
        for idx,a,b in zip(ids,*ref):
            q=rows[idx]
            def dist(a,b,k):return max(abs(a[n]-b[n]) for n in k)
            volt=('low_spare_mV','high_spare_mV')
            current=('U501_79_spare_mA',)
            changes.append(dict(arm=q['arm'],Hz=q['Hz'],Cceramic_uF=q['effective_uF'],
                legacy_source_line=q['row'],port=q['port'],dir=q['direction'],
                V1_to_2_uV=1e3*dist(q,a,volt),V2_to_4_uV=1e3*dist(a,b,volt),
                I1_to_2_uA=1e3*dist(q,a,current),I2_to_4_uA=1e3*dist(a,b,current),
                low4_mV=b['low_spare_mV'],high4_mV=b['high_spare_mV'],
                spare79_4_mA=b['U501_79_spare_mA']))
    return merged,changes


def main():
    if not __debug__:raise RuntimeError('assertions required')
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root',type=Path,default=HERE.parents[1])
    p.add_argument('--write',action='store_true')
    a=p.parse_args()
    res,ref=run(a.root)
    first=res[0]
    print('limiting-direction 256 disagreement (uV)',first['active_extreme_error_uV'],
          'U501 peak disagreement (uA)',first['current_error_uA'])
    print('refinement 2x to 4x (uV,uA)',*[max(r[k] for r in ref) for k in ('V2_to_4_uV','I2_to_4_uA')])
    assert first['misses']==0 and first['low_spare_mV']>.68 and first['high_spare_mV']>4.60
    assert first['active_extreme_error_uV']<.60
    assert first['both_extrema_error_uV']<1500 and first['current_error_uA']<.02
    assert max(r['V2_to_4_uV'] for r in ref)<.2 and max(r['I2_to_4_uA'] for r in ref)<.02
    assert first['source_low_mA']<0<first['source_high_mA']
    for d in res[1:]:
        assert d['source_low_mA']>=0 and d['source_high_mA']>75.
        if d['Hz']==2500:assert d['misses']>0
        if d['Hz']>=25000:assert d['misses']==0
    assert sum(r['over79']>0 for r in res if r['source']=='5165' and r['Hz']==10000)==2
    for label,rows in [('response',res),('refinement',ref)]:
        for row in rows:
            for k,n in row.items():
                if isinstance(n,float):
                    assert math.isfinite(n)
                    row[k]=round(n,4)
        data=review.render(rows)
        q=HERE/(label+'-HOLD.csv')
        assert not q.is_symlink()
        if a.write:q.write_bytes(data)
        if data!=q.read_bytes():raise ValueError('Changed output '+q.name)
    print('256 step comparison HOLD.',sum(d['cases'] for d in res),'trials plus',len(ref),'edges refined twice.')


if __name__=='__main__':main()
