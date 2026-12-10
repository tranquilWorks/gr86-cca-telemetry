"""Screen the native circuit across local input, load, bank and three correlated component profiles."""
from wave_header import header
import argparse,csv,gzip,hashlib,itertools,json,os,re,subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from averaged import deck
from native import read,verify
fields='start_peak_V reg_min_V reg_max_V whole_peak_V peak_ms avg_current_peak_A min_reg_shunt_mA hold_min_V hold_max_V recover_min_V recover_max_V starts stops hold_any_enabled hold_any_disabled estimated_consecutive_limited_cycles'.split()
def simulate(args,parts,case,fine=False):
    vin,floor,load0,load,bank,corner=case
    name=f'{vin}-{floor}-{load0}-{load}-{bank}-{corner}'+('-fine' if fine else '')
    d=args.work/name;d.mkdir(parents=True,exist_ok=True)
    src=deck(parts,vin,floor,load,load0,bank,corner)
    if fine:src=src.replace('.tran .25u 42m 0 .75u','.tran .0625u 42m 0 .1875u')
    (d/'board.cir').write_text(src)
    r=subprocess.run([args.spice,'-b','board.cir'],cwd=d,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=180)
    log=r.stdout.decode(errors='replace');(d/'sim.log').write_text(log)
    if r.returncode or 'Data Rows' not in log or re.search(r'aborted|timestep too small|^Error:',log,re.I|re.M):raise ValueError(name)
    data=subprocess.check_output(['awk','-v','vz='+str({'cold':2.49,'nominal':2.5,'hot':2.51}[corner]),'-f',str(Path(__file__).with_name('metrics.awk').resolve()),'wave.dat'],cwd=d,text=True)
    m=list(map(float,data.strip().split(',')))
    pk,lo,hi,wpk,_,ipk,sh,hlo,hhi,rlo,rhi,ns,st,any_on,any_off,limited=m
    hold_ok=(4.90<=hlo<=hhi<=5.10) if any_on and not any_off else bool(any_off and not any_on and floor<8)
    expected_restart=bool(any_off)
    passed=pk<=5.1 and lo>=4.9 and hi<=5.1 and wpk<=5.1 and ipk<3.7 and sh>=.120 and rlo>=4.9 and rhi<=5.1 and hold_ok and ns==1+expected_restart and st==expected_restart
    return [*case,*m,int(passed),int(limited<128)]
def main(args):
    parts=read(args.xml);verify(parts,json.loads(args.contract.read_text()));args.work.mkdir(parents=True,exist_ok=True)
    cases=[(vin,floor,i,j,b,c) for vin,floor in [(8,6),(9.5,6),(16,0),(16,6),(16,6.5),(16,7),(16,7.5),(16,7.9),(16,8),(16,9.5),(20.395,6)] for (i,j),b,c in itertools.product([(.15,.99),(.60,.85)],[0,1],['cold','nominal','hot'])]
    with ThreadPoolExecutor(args.jobs) as workers: rows=list(workers.map(lambda c:simulate(args,parts,c),cases))
    def write(name,records):
        with (args.work/name).open('w') as f:
            w=csv.writer(f,lineterminator='\n');w.writerow('source_V floor_V initial_A test_A bank profile'.split()+fields+['voltage_and_enable_screen','current_limit_duration_screen']);w.writerows(records)
    write('averaged.csv',rows)
    low=min(rows,key=lambda r:r[7]);limiting={tuple(low[:6]):low}
    for key in (lambda r:r[9],lambda r:-r[15],lambda r:r[11],lambda r:r[-3]):
        row=max(rows,key=key);limiting[tuple(row[:6])]=row
    refined=[]
    for row in limiting.values():
        case=row[:6];same=simulate(args,parts,case,True);refined.append(same)
        name='-'.join(map(str,case))+'-fine';f=args.work/name/'wave.dat'
        # Keep every sample near the voltage peak and minima, plus a 10 us overview.
        peaks=same[10]/1000
        with f.open() as source, (args.work/(name+'.csv.gz')).open('wb') as dest, gzip.GzipFile(fileobj=dest,mode='wb',mtime=0,filename='') as raw:
            raw.write((header(source.readline())).encode())
            for i,line in enumerate(source):
                t=float(line.split(None,1)[0])
                if i%160==0 or abs(t-peaks)<50e-6 or abs(t-.006)<30e-6:raw.write((','.join(line.split())+'\n').encode())
    write('fine.csv',refined)
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for a in ['xml','contract','work']:p.add_argument(a,type=Path)
    p.add_argument('--jobs',type=int,default=4);p.add_argument('--spice',default='ngspice');main(p.parse_args())
