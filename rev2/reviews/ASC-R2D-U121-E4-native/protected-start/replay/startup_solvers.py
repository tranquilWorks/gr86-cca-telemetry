"""Compare integration and gate-load representations in a full unforced LM5146 restart."""
import argparse,csv,re,subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from vendor import generate

def run(case,a):
    d=a.work/case;generate(a.xml,a.contract,a.model,d)
    p=d/'vendor.cir';s=p.read_text()
    if case=='trap':s=s.replace('method=gear','method=trap maxord=2')
    if case=='smooth-gates':
        for name,dn,sn,ctrl in [('Shi','vin','sw','v(ho,sw)'),('Slo','sw','ls','v(lo,ls)')]:
            s=re.sub(r'(?m)^'+name+r' .*',f'B{name} {dn} {sn} I={{v({dn},{sn})*(1e-9+(.5+.5*tanh(({ctrl}-2.4)/.12))/.065)}}',s)
    if case=='slow-source':s=s.replace('12u 8','102u 8')
    p.write_text(s)
    init=['set ngbehavior=ps']
    if a.modules:init+=['codemodel '+str((a.modules/(k+'.cm')).resolve()) for k in ('analog','spice2poly','digital','xtradev','xtraevt','table')]
    (d/'.spiceinit').write_text('\n'.join(init)+'\n')
    try:r=subprocess.run([a.spice,'-b',p.name],cwd=d,capture_output=True,timeout=300);log=(r.stdout+r.stderr).decode(errors='replace');code=r.returncode
    except subprocess.TimeoutExpired as exc:
        log=((exc.stdout or b'')+(exc.stderr or b'')).decode(errors='replace');code=-1
    (d/'run.log').write_text(log)
    measured={k:re.search(r'^'+k+r'\s*=\s*([^\s]+)',log,re.I|re.M) for k in ['finalv','maxv','hiccup']}
    m=re.search(r'timestep too small; time = ([\d.e+\-]+).*?trouble with node "([^"]+)',log,re.I)
    result='complete' if code==0 and all(measured.values()) and not re.search(r'timestep too small|aborted|^Error:',log,re.I|re.M) else 'timeout' if code==-1 else 'incomplete'
    return [case,result,*([m[1],m[2]] if m else ['','']),*(v[1] if result=='complete' else '' for v in measured.values())]

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for k in ['xml','contract','model','work']:p.add_argument(k,type=Path)
    p.add_argument('--spice',default='ngspice');p.add_argument('--modules',type=Path);a=p.parse_args();a.work.mkdir(parents=True,exist_ok=True)
    with ThreadPoolExecutor(4) as pool:rows=list(pool.map(lambda c:run(c,a),['gear','trap','smooth-gates','slow-source']))
    with (a.work/'startup.csv').open('w') as f:
        w=csv.writer(f,lineterminator='\n');w.writerow('variant result abort_time_s reported_node final_V peak_V hiccup_indicator'.split());w.writerows(rows)
