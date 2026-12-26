"""U1404 supply supervisor handoff with a timed aggressor.

Start from the issued RUN buffer release and collapse. Reconstruct selected
late cases and retain the original supply/return signs and leakage corners.
Couple the measured footprint capacitance matrix parametrically. Do not
substitute nominal propagation numbers for the required loaded guard.
"""
from pathlib import Path
from hashlib import sha256
from itertools import product
import argparse
import io
from functools import lru_cache
import csv
import json
import math
import os
import re
import subprocess
import tempfile

E=Path(__file__).resolve().parents[1]
DECK=E/'auxiliary/RUN-buffer.cir'
ORIGINAL=E/'design/controls/244-RUN-buffer.cir'
FIELDS=E/'checks/si/reset-field-HOLD.csv'
TABLE=E/'checks/si/reset-edges-HOLD.csv'
SUMMARY=E/'checks/si/reset-edges-HOLD.json'
def seal(p):
    return sha256(p.read_bytes()).hexdigest()

def coupling(ver):
    if ver=='247':ver='issued'
    with FIELDS.open(newline='') as f:
        d={r['stack']:r for r in csv.DictReader(f) if r['revision']==ver}
    for model in ('fine','wall','flood wall'):
        row=d[model]
        ct=float(row['RUN_DIV_fF'])*.001
        mutual=sum(float(row[n+'_fF']) for n in ('ESP_EN','UART0_RX'))*.001
        assert 1.<ct<2.5 and .002<mutual<.06 and mutual<.04*ct
        yield model,ct,mutual

@lru_cache(maxsize=None)
def template(issued,case):
    # Branch from the published weak 50 uA sink or +50 uA into a lost
    # driver. Include *one* combined mutual capacitor inside total C.
    # The local 80 mV offset remains in the original .cir, hence -80 mV
    # on U1404.4 trip thresholds. Source jumps are displaced by neither.
    assert case in (27,59)
    lines=[]
    for line in (DECK if issued else ORIGINAL).read_text().splitlines():
        if line.startswith(('E920 ','.options ','Vbias ')):
            lines.append(line)
        elif re.search(r'\D'+str(case)+r'$',line.split()[0]) and not line.startswith('.'):
            lines.append(line)
    s='\n'.join(lines)
    for token in ('Cgs# far# r# 2800p','Cgd# far# ds# 100p','Vpu# pu# 0 -0.08',
                  'Cextra# input# 0 50.0p','R164x# hold ds# 4475.25',
                  'R159x# raw# far# 1144.125','R166x# far# en# 626.7375','R167x# en# 0 2349',
                  'Vref# ref# pu# 3.49','Ibias# 0 input# 1.0u'):
        assert s.count(token.replace('#',str(case)))==1,(case,token)
    assert bool('Iraw' in s)==(case==59)
    for token in (('Rmr# input# pu# 19845.0','R829x# path# input# 67248.75','R831x# ref# input# 458250.0')
                  if issued else
                    ('Rmr# input# pu# 31995.0','R829x# path# input# 108625.0','R831x# ref# input# 731250.0')):
        assert s.count(token.replace('#',str(case)))==1,(case,token)
    return s

def circuit(issued,case,rg,cgd,total,cc,edge,dt):
    assert case in (27,59) and rg in (1,-1) and 0.<cc<total
    s=template(issued,case)
    s=s.replace('4475.25',str(4420.*(1+.0125*rg)))
    s=s.replace('ds%d 100p'%case,'ds%d %gp'%(case,cgd))
    s=s.replace(f'input{case} 0 50.0p',f'input{case} 0 {total-cc:.11g}p')
    assert str(4420.*(1+.0125*rg)) in s and f'ds{case} {cgd:g}p' in s
    # Reference time is the original 70% crossing of 3.49 V plus 80 mV.
    # Test a full programming step even in states where the programming
    # probe must already be isolated. The rising edge opposes shutdown.
    stimulus='0' if edge is None else f'PWL(0 0 {edge:.9f}u 0 {edge+.002:.9f}u 3.49)'
    return s+f"""
Vaggressor step 0 {stimulus}
Cpickup step input{case} {cc:.11g}p
.meas tran anchor WHEN v(raw{case})=2.523 FALL=1
.meas tran trip WHEN v(input{case})=.3904 FALL=LAST
.meas tran firstod WHEN v(input{case})=.2904 FALL=1
.meas tran lastod WHEN v(input{case})=.2904 FALL=LAST
.meas tran secure WHEN v(input{case})={.2904-cc*3.49/total:.11g} FALL=LAST
.meas tran ended FIND v(input{case}) AT=149u
.meas tran runzero WHEN v(raw{case})=.30 FALL=LAST
.tran {dt:g}n 150u 0 {dt:g}n
.end
"""

def point(work,issued,mode,case,rg,cgd,total,cc,edge,dt):
    assert mode in ('fine','wall','flood wall')
    body=circuit(issued,case,rg,cgd,total,cc,edge,dt)
    (work/'step.cir').write_text(body)
    out=subprocess.run([os.environ.get('NGSPICE','ngspice'),'-n','-b','step.cir'],
          cwd=work,capture_output=True,text=True,timeout=45)
    data={k:float(v)for k,v in re.findall(r'^(\w+)\s*=\s*([-+0-9.eE]+)',out.stdout,re.M)}
    assert out.returncode==0 and all(k in data for k in ('anchor','firstod','lastod','trip','ended','runzero','secure')),(out.stderr,out.stdout[-770:])
    assert data['ended']+.08<.3704 and data['trip']>data['anchor'] and data['lastod']>=data['firstod']
    rel=(data['lastod']-data['anchor'])*1.e6
    return dict(constant_offset_spare_us=(13.9-(data['secure']-data['anchor'])*1.e6 if edge is None else ''),model=mode,case=case,R164_sign=rg,Cgd_pF=cgd,total_pF=total,coupled_pF=cc,
        edge_us='' if edge is None else edge,dt_ns=dt,anchor_us=data['anchor']*1.e6,
        last_trip_us=data['trip']*1.e6,first_OD_us=data['firstod']*1.e6,
        last_OD_us=data['lastod']*1.e6,raw300_to_origin_us=1.e6*data['runzero']-85.,
        OD_delay_us=rel,guard_us=20.-2.-4.1-rel,deck_sha256=sha256(body.encode()).hexdigest())

def scan(work):
    for ver in ('244','245','247','issued'):
        for (mode,ct,cc),case in product(coupling(ver),(27,59)):
            # The earlier variants have no added filter. The issued filter
            # is 26.46...27.54 pF. The original 25 pF separate allowance
            # includes input, foil, all couplings and measurement loading.
            loads=(ct,ct+2.,ct+10.,ct+27.,50.) if ver in ('244','245') else (
                ct+26.46,ct+27.54+2.,ct+27.54+10.,52.54,53.54,78.5)
            for rg,cgd,total in product((-1,1),(100.,157.),loads):
                args=(ver=='issued',mode,case,rg,cgd,total,cc)
                base=point(work,*args,None,10.)
                yield dict(revision=ver,offset_us='',**base)
                for lag in (-.10,.002,.04,.125,.25,.5,1.,1.5,2.,2.5,3.,4.):
                    if rg==1 and lag not in (.002,.25):continue
                    edge=base['last_OD_us']+lag
                    q=point(work,*args,edge,10.)
                    yield dict(revision=ver,offset_us=lag,**q)
                if case==59 and rg==-1 and total in (loads[0],loads[-1]):
                    for lag in ('',.04,4.):
                        edge=None if lag=='' else base['last_OD_us']+lag
                        q=point(work,*args,edge,2.5)
                        yield dict(revision=ver,offset_us=lag,**q)

def encode(rows):
    buf=io.StringIO()
    w=csv.DictWriter(buf,fieldnames=list(rows[0]),lineterminator='\n')
    w.writeheader()
    for r in rows:
        assert all(math.isfinite(v)for v in r.values()if isinstance(v,float))
        w.writerow({k:round(v,10)if isinstance(v,float)else v for k,v in r.items()})
    return buf.getvalue().encode()

def summarize(rows):
    # Keep the time-aligned edge and a separate, unphysical continuous
    # positive offset equal to Q/C. The latter challenges even a very
    # late rise while the pin settles. It cannot qualify pulse rejection.
    assert len(rows)==4*(960+36)+384
    result={}
    for ver in ('244','245','247','issued'):
        selected=[r for r in rows if r['revision']==ver]
        def spare(mode,pressure):
            filt=[r for r in selected if (r['model']==mode or not mode) and (pressure or
                  (r['Cgd_pF']<=100. and r['total_pF']<=52.54))]
            dynamic=[r['guard_us'] for r in filt if r['offset_us']!='']
            fixed=[r['constant_offset_spare_us'] for r in filt if r['offset_us']=='']
            return dict(edge_count=len(dynamic),edge_misses=sum(t<0. for t in dynamic),
                        fixed_count=len(fixed),fixed_misses=sum(t<0. for t in fixed),
                        worst_edge_us=round(min(dynamic),7),worst_fixed_us=round(min(fixed),7))
        result[ver]=dict(rows=len(selected),air=spare('fine',False),all_stacks=spare(None,False),
                         extended=spare(None,True))
    assert result['244']['all_stacks']['edge_misses']>0
    assert result['245']['extended']['worst_fixed_us']<0.
    assert min(result['247']['extended'][k] for k in ('worst_edge_us','worst_fixed_us'))>0.
    assert min(result['issued']['extended'][k] for k in ('worst_edge_us','worst_fixed_us'))>0.
    assert all(result['issued']['extended'][k]>result['247']['extended'][k] for k in ('worst_edge_us','worst_fixed_us'))
    assert all(r['raw300_to_origin_us']<50. for r in rows if r['revision'] in ('247','issued') and r['Cgd_pF']==100.)
    diffs=[]
    prior={}
    for r in rows:
        k=tuple(r[t] for t in ('revision','model','case','R164_sign','Cgd_pF','total_pF','edge_us','offset_us'))
        if r['dt_ns']==10.:
            assert k not in prior
            prior[k]=r
        else:
            assert r['dt_ns']==2.5
            a=prior[k]
            keys=['guard_us','raw300_to_origin_us']
            if r['offset_us']=='':keys.append('constant_offset_spare_us')
            diffs.append(max(abs(r[z]-a[z]) for z in keys))
    assert len(diffs)==144 and max(diffs)<.05
    return dict(results=result,rows=len(rows),paired_steps=len(diffs),
                max_step_change_us=round(max(diffs),8),status='HOLD')

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--simulate',action='store_true')
    parser.add_argument('--write',action='store_true')
    a=parser.parse_args()
    if not __debug__ or (a.write and not a.simulate):
        parser.error('assertions required, no rewrite without simulation')
    assert seal(DECK)=='6c7ed59c254967d97a560371239ffceeb06ff5db8c7c95fa602b8814fd67a847'
    assert seal(ORIGINAL)=='9c8d03808eb7d2ec26ec0c708f489d6c5e089fb18d9b235542c335b25cb3cdca'
    if a.simulate:
        with tempfile.TemporaryDirectory() as d:
            raw=encode(list(scan(Path(d))))
        if a.write:TABLE.write_bytes(raw)
        assert TABLE.read_bytes()==raw,TABLE
    with TABLE.open(newline='') as f:
        rows=[{k:v if v=='' or k in ('revision','model','deck_sha256') else float(v)
               for k,v in r.items()} for r in csv.DictReader(f)]
    report=summarize(rows)
    for path in (Path(__file__),DECK,ORIGINAL,FIELDS,TABLE,E/'cad/GR86_Rev1.kicad_pcb',E/'checks/native.xml'):
        report[path.name]=seal(path)
    content=json.dumps(report,sort_keys=True,indent=2,allow_nan=False)+'\n'
    if a.write:SUMMARY.write_text(content)
    assert SUMMARY.read_text()==content,SUMMARY
    print(report['rows'],'RUN overdrive cases including controls',report['results']['issued'])

if __name__=='__main__':
    main()
