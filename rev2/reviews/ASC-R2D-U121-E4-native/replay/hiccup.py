"""Sensitivity to TI's 128-clock entry and 8192-clock restart rule, with an averaged limit detector."""
import argparse,csv,itertools,json,re,subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from averaged import deck
from native import read,verify

FCLK=847500
def run(case,parts,args):
    source,load,bank,profile,coil,ilim=case
    dest=args.work/('-'.join(map(str,case)));dest.mkdir(parents=True,exist_ok=True)
    cfg=dict(parts)
    for ref,v in [('L121',str(coil)+'u'),('R130',str(ilim)+'R')]:cfg[ref]=(v,*cfg[ref][1:])
    src=deck(cfg,source,6,load,.15,bank,profile)
    if coil==33:src=src.replace('Rdcr wind rail 0.02775','Rdcr wind rail 0.033').replace('Rdcr wind rail 0.05518','Rdcr wind rail 0.0656')
    # EN hysteresis stays latched to VIN during a protection timeout.
    src=src.replace('Slogic logic enabled','Slogic logic enstate').replace('Rdlogic enabled','Rdlogic enstate').replace('Bhy 0 en I={v(enabled)','Bhy 0 en I={v(enstate)')
    src=src.replace('Bhy 0 en', 'Bdrive enabled 0 V={v(enstate)*v(allow)}\n@ALLOW@\nBhy 0 en')
    times=[]
    for attempt in range(10):
        points=['0 1']
        for t in times:
            end=t+8192/FCLK
            points.extend([f'{t:.12g} 1',f'{t+1e-9:.12g} 0',f'{end:.12g} 0',f'{end+1e-9:.12g} 1'])
        (dest/'board.cir').write_text(src.replace('@ALLOW@','Vallow allow 0 PWL('+' '.join(points)+')'))
        r=subprocess.run([args.spice,'-b','board.cir'],cwd=dest,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=120)
        log=r.stdout.decode(errors='replace');(dest/'sim.log').write_text(log)
        if r.returncode or 'Data Rows' not in log or re.search(r'aborted|timestep too small|^Error:',log,re.M|re.I):raise ValueError(dest)
        after=times[-1]+8192/FCLK+2e-9 if times else 0
        script='NR>1{if($1>after && $4>.5 && $9-$10>.001){if(!start)start=$1;if(($1-start)*847500>=128){print $1;exit}}else start=0}'
        t=subprocess.check_output(['awk','-v','after='+str(after),script,'wave.dat'],cwd=dest,text=True).strip()
        if not t:break
        times.append(float(t))
    else:raise ValueError('event loop did not converge')
    metrics=subprocess.check_output(['awk','-v','vz='+str({'cold':2.49,'nominal':2.5,'hot':2.51}[profile]),'-f',str(Path(__file__).with_name('metrics.awk').resolve()),'wave.dat'],cwd=dest,text=True)
    result=metrics.strip().split(',')
    return [*case,len(times),' '.join(f'{1000*t:.6f}' for t in times),*result[1:4],*result[9:13]]
def main(args):
    parts=read(args.xml);verify(parts,json.loads(args.contract.read_text()));args.work.mkdir(parents=True,exist_ok=True)
    cases=[(s,ld,b,p,l,r) for s,ld,b,p in [(8,.99,1,'cold'),(9.5,.99,1,'cold'),(16,.99,1,'cold'),(8,.99,0,'cold'),(16,.85,1,'nominal'),(16,.99,1,'hot')] for l,r in [(22,510),(33,620),(33,649)]]
    with ThreadPoolExecutor(args.jobs) as workers: rows=list(workers.map(lambda c:run(c,parts,args),cases))
    with (args.work/'hiccup.csv').open('w') as f:
        w=csv.writer(f,lineterminator='\n');w.writerow('source_V load_A bank profile study_L_uH study_ILIM_ohm trips trip_times_ms reg_min_V reg_max_V whole_peak_V recover_min_V recover_max_V starts stops'.split());w.writerows(rows)
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for k in ['xml','contract','work']:p.add_argument(k,type=Path)
    p.add_argument('--jobs',type=int,default=4);p.add_argument('--spice',default='ngspice');main(p.parse_args())
