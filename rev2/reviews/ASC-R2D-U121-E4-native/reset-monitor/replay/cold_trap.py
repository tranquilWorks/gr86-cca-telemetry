"""Run the full unforced, 6 ms vendor cold-start transient using trapezoidal integration."""
import argparse,json,re,subprocess
from pathlib import Path
from vendor import generate


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for k in ['xml','contract','model','out']:p.add_argument(k,type=Path)
    p.add_argument('--spice',default='ngspice');p.add_argument('--modules',type=Path);a=p.parse_args()
    generate(a.xml,a.contract,a.model,a.out)
    deck=a.out/'vendor.cir';s=deck.read_text().replace('method=gear','method=trap maxord=2')
    (a.out/'trap.cir').write_text(s)
    if a.modules:
        with (a.out/'.spiceinit').open('a') as h:
            for k in ('analog','spice2poly','digital','xtradev','xtraevt','table'):print('codemodel',str((a.modules/(k+'.cm')).resolve()),file=h)
    with (a.out/'run.log').open('wb') as h:status=subprocess.run([a.spice,'-b','trap.cir'],cwd=a.out,stdout=h,stderr=subprocess.STDOUT).returncode
    log=(a.out/'run.log').read_text(errors='replace')
    measured={k:re.search(r'^'+k+r'\s*=\s*([\d.e+\-]+)',log,re.I|re.M) for k in ('finalv','maxv','hiccup')}
    completed=not status and all(measured.values()) and not re.search(r'aborted|timestep too small|^Error:',log,re.I|re.M)
    abort=re.search(r'timestep too small; time = ([\d.e+\-]+).*?trouble with node "([^"]+)',log,re.I)
    result={'status':'complete' if completed else 'incomplete','abort_time_s':float(abort[1]) if abort else None,'reported_node':abort[2] if abort else None,'measurements':{k:float(v[1]) for k,v in measured.items() if v and completed}}
    (a.out/'cold-result.json').write_text(json.dumps(result,indent=2)+'\n')
    print(result)
