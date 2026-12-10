"""Start the unforced TI controller from a precharged, loaded operating point."""
import argparse,subprocess,re
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from vendor import generate
from native import read,value
import csv

def replay(line,a):
    d=a.out/str(line);generate(a.xml,a.contract,a.model,d)
    cfg=['set ngbehavior=ps']
    if a.modules:cfg+=['codemodel '+str((a.modules/(k+'.cm')).resolve()) for k in ('analog','spice2poly','digital','xtradev','xtraevt','table')]
    (d/'.spiceinit').write_text('\n'.join(cfg)+'\n')
    s=(d/'vendor.cir').read_text().replace('unforced closed-loop restart, discharged hard-connected reservoir','unforced precharged loaded run')
    parts=read(a.xml);en_ratio=value(parts,'R126')/(value(parts,'R125')+value(parts,'R126'))
    s=re.sub(r'(?m)^Vline .*',f'Vline in 0 {line}',s).replace('IC=5.5',f'IC={line-.65}').replace('IC=.97',f'IC={line*en_ratio+.04}')
    for el,v in [('Cpoly',5),('Cpoly2',5),('Co',5),('Caux',5),('Cbank',5),('Csh',2.5),('Css',.85),('Cbst',min(6.7,line-1.3)),('Ccc',min(7.5,line-1.3)),('Lcoil',.99),('Ccomp',-.16),('Chf',-.16)]:
        s,c=re.subn(r'(?m)^('+el+r' \S+ \S+ [^\n]+)$',lambda m:m[1]+' IC='+str(v),s);assert c==1
    s=s.replace('10n 6m 0 20n','2n 100u 0 4n').replace('AT=6m','AT=100u')
    (d/'warm.cir').write_text(s)
    try:r=subprocess.run([a.spice,'-b','warm.cir'],cwd=d,capture_output=True,timeout=a.timeout);log=(r.stdout+r.stderr).decode(errors='replace');code=r.returncode
    except subprocess.TimeoutExpired as e:log=((e.stdout or b'')+(e.stderr or b'')).decode(errors='replace');code=-1
    (d/'run.log').write_text(log)
    values=[re.search('^'+k+r'\s*=\s*([^\s]+)',log,re.I|re.M) for k in ('finalv','maxv','hiccup')]
    if code or not all(values) or re.search(r'aborted|^Error:|timestep too small',log,re.M|re.I):
        m=re.search(r'timestep too small; time = ([^,]+)',log,re.I);return [line,'timeout' if code==-1 else 'incomplete',m[1] if m else '','','','']
    return [line,'complete','',*[m[1] for m in values]]
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for k in ['xml','contract','model','out']:p.add_argument(k,type=Path)
    p.add_argument('--spice',default='ngspice');p.add_argument('--timeout',type=int,default=600);p.add_argument('--modules',type=Path);a=p.parse_args()
    with ThreadPoolExecutor(2) as pool:rows=list(pool.map(lambda v:replay(v,a),[8,16]))
    with (a.out/'warm.csv').open('w') as f:
        w=csv.writer(f,lineterminator='\n');w.writerow('source_V solve abort_s final_V peak_V hiccup'.split());w.writerows(rows)
