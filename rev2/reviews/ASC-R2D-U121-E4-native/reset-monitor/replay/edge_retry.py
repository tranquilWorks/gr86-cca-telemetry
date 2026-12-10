"""Retry the TI gate-sag decks using trapezoidal integration. Preserve solver progress on timeout."""
import argparse,csv,gzip,re,shutil,subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from edge import metric

def one(f,a):
    name=f.stem
    _,profile,phase,variant,step=name.split('-')
    t0=8+int(phase)*1.17994/8
    d=a.out/name;d.mkdir(exist_ok=True,parents=True)
    src=f.read_text().replace('method=gear','method=trap maxord=2')
    src=src.replace('25u 6)',f'{a.end_us}u 6)').replace('n 25u 0',f'n {a.end_us}u 0')
    src=src.replace('.include bias.lib','.include ../bias.lib').replace('.include original.lib','.include ../original.lib')
    src=src.replace('wrdata '+name+'.txt','wrdata wave.txt')
    path=d/'retry.cir';path.write_text(src);shutil.copy(a.work/'.spiceinit',d/'.spiceinit')
    with (d/'run.log').open('wb') as h:
        try:completed=subprocess.run([a.spice,'-b','retry.cir'],cwd=d,stdout=h,stderr=subprocess.STDOUT,timeout=a.timeout).returncode==0
        except subprocess.TimeoutExpired:completed=False
    log=(d/'run.log').read_bytes();progress=re.findall(rb'Reference value\s*:\s*([+\d.eE-]+)',log)
    record=[profile,phase,variant,step,t0,a.end_us]
    if not completed or re.search(rb'aborted|timestep too small|^Error:',log,re.M|re.I):
        return record+['incomplete',float(progress[-1])*1e6 if progress else '',*['']*6]
    with (d/'wave.txt').open() as fp:
        next(fp);rows=[list(map(float,l.split())) for l in fp]
    if rows[-1][0]<(a.end_us-.01)*1e-6:return record+['truncated',rows[-1][0]*1e6,*['']*6]
    try:m=metric(rows,t0*1e-6)
    except ValueError:return record+['incomplete_pulse_history',rows[-1][0]*1e6,*['']*6]
    with (d/'wave.txt').open('rb') as inp:
        (a.out/(name+'.csv.gz')).write_bytes(gzip.compress(b'\n'.join(b','.join(l.split()) for l in inp)+b'\n',mtime=0))
    return record+['measured',rows[-1][0]*1e6,*m]
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('work',type=Path);p.add_argument('out',type=Path);p.add_argument('--spice',default='ngspice');p.add_argument('--end-us',type=float,default=13);p.add_argument('--timeout',type=int,default=180);p.add_argument('--jobs',type=int,default=4)
    a=p.parse_args();a.out.mkdir(exist_ok=True,parents=True)
    for name in ('bias.lib','original.lib'):shutil.copy(a.work/name,a.out/name)
    files=sorted(f for f in a.work.glob('edge-*.cir') if f.stem.endswith('-1-2'))
    if not files:raise ValueError('missing bias-corrected input decks')
    with ThreadPoolExecutor(a.jobs) as pool:rs=list(pool.map(lambda f:one(f,a),files))
    with (a.out/'retry.csv').open('w') as h:
        w=csv.writer(h,lineterminator='\n');w.writerow('profile phase bias_variant step_ns sag_us requested_end_us solve last_simulated_us new_pulses existing_pulses last_fall_after_sag_ns max_width_ns min_post_VCC min_post_BST_minus_SW'.split());w.writerows(rs)
