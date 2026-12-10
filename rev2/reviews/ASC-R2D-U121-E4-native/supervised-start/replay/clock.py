"""Measure actual TI macro gate edges at operating points seeded from issued timing rows."""
import argparse,csv,gzip,hashlib,json,math,re,subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from issued import fixture,HASHES
from native import read,verify,value
from supervisor import elements
from edge import SHA

def simulate(d,name,source,output,args):
    deck = d / name
    report = d / (name+'.log')
    def completed(log):
        return b'Data Rows' in log and not re.search(rb'aborted|timestep too small|^Error:',log,re.I|re.M)
    if args.resume and deck.is_file() and deck.read_text()==source and report.is_file() and (d/output).is_file() and completed(report.read_bytes()):
        return True
    deck.write_text(source)
    try:
        r=subprocess.run([args.spice,'-b',name],cwd=d,capture_output=True,timeout=args.timeout)
    except subprocess.TimeoutExpired as error:
        report.write_bytes((error.stdout or b'')+(error.stderr or b'')+b'\nError: timeout\n')
        return False
    log=r.stdout+r.stderr
    report.write_bytes(log)
    return not r.returncode and completed(log)

def trial(i,row,args,parts,template):
    d=args.work/str(i);d.mkdir(parents=True,exist_ok=True)
    (d/'.spiceinit').write_text((args.work/'.spiceinit').read_text())
    seed,_,clk,_=fixture(parts,row)
    if not simulate(d,'seed.cir',seed,'wave.dat',args):return [i,'seed_incomplete']
    # Sample halfway through the constant load plateau. Take U121 VIN after D124.
    with (d/'wave.dat').open() as f:
        next(f)
        line=next(l for l in f if float(l.split(None,1)[0])>=.0075)
    _,rail,vin,en,ss,comp,fb,il,*_=map(float,line.split())
    if en<.999:return [i,'seed_disabled']
    src=template.replace('@SUPERVISOR@',elements(parts,'cold' if float(row['reference_V'])<1.2 else 'hot',sense='sense',supply='pull',running=True,line=float(row['source_V']))).replace('@MODEL@','../dropout.lib').replace('@CAP@','31').replace('@STEP@',f'{args.sample_ns:g}').replace('@TMAX@',f'{2*args.sample_ns:g}').replace('@OUT@','pulse.dat')
    for ref in set(re.findall(r'@([RLC]\d+)@',src)):src=src.replace('@'+ref+'@',str(value(parts,ref)))
    src=re.sub(r'(?m)^Vline .*','Vline line 0 '+row['source_V'],src)
    src=src.replace('Dblock sense vin blocker',f'Vlocal vin 0 {vin}')
    src=re.sub(r'(?m)^CIN .*','* Pinned local input for this pulse fixture.',src)
    src=src.replace('IC=6.7',f'IC={min(6.7,vin-1.0)}')
    src=src.replace('588n 1.17994u',f'{.5/clk-2e-9} {1/clk}')
    src=src.replace('Vcommand comp 0 0.63',f'Vcommand comp 0 {comp}')
    src=re.sub(r'(?m)^L121 .*',f'L121 sw coil {value(parts,"L121")*float(row["L_fraction"])} IC={il}',src)
    src=src.replace('Rdcr coil measure .037',f'Rdcr coil measure {.037*float(row["coil_DCR_ohm"])/.0165}')
    src=src.replace('Ron=0.065',f'Ron={dict([(0.15,.04),(.25,.07),(.4,.16)])[float(row["switch_ohm"])]}')
    ceramic=sum(value(parts,k) for k in ('C127','C128','C149','C150'))
    src=src.replace('.014\n',f' {row["poly_ESR"]}\n').replace(f'{value(parts,"C131")} IC=5',f'{float(row["poly_uF"])*value(parts,"C131")/220e-6}u IC={rail}').replace('@CER@ IC=5',f'{ceramic*float(row["C_fraction"])} IC={rail}')
    src=src.replace('Rload rail 0 8.33333',f'Iload rail 0 {row["step_A"]}').replace(f'.tran {args.sample_ns:g}n 12u',f'.tran {args.sample_ns:g}n 24u')
    if not simulate(d,'pulse.cir',src,'pulse.dat',args):return [i,'macro_incomplete',vin,comp,rail,il,clk]
    with (d/'pulse.dat').open() as f:
        next(f);data=[list(map(float,line.split())) for line in f]
    if data[-1][0]<23.997e-6:return [i,'truncated',vin,comp,rail,il,clk]
    edges=[];high=[];off=[];lastup=None;lastdown=None
    for a,b in zip(data,data[1:]):
        if (a[5]>=2.4)==(b[5]>=2.4):continue
        t=a[0]+(b[0]-a[0])*(2.4-a[5])/(b[5]-a[5])
        if b[5]>=2.4:
            if lastdown is not None and lastdown>=16e-6:off.append(t-lastdown)
            lastup=t
            if t>=16e-6:edges.append(t)
        else:
            if lastup is not None and lastup>=16e-6:high.append(t-lastup)
            lastdown=t
    selected=[r for r in data if r[0]>=16e-6]
    if len(edges)<2 or not off or not high:return [i,'no_periodic_sequence',vin,comp,rail,il,clk,len(edges)]
    periods=[b-a for a,b in zip(edges,edges[1:])]
    return [i,'measured',vin,comp,rail,il,clk,len(edges),(len(edges)-1)/(edges[-1]-edges[0]),min(periods)*1e9,min(high)*1e9,max(high)*1e9,min(off)*1e9,min(r[2] for r in selected),max(r[2] for r in selected),min(r[7] for r in selected)]
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for k in ['xml','contract','timing','model','work']:p.add_argument(k,type=Path)
    p.add_argument('--spice',default='ngspice');p.add_argument('--modules',type=Path);p.add_argument('--jobs',type=int,default=6);p.add_argument('--subset',type=int);p.add_argument('--sample-ns',type=float,default=2);p.add_argument('--rows',type=int,nargs='+')
    p.add_argument('--resume',action='store_true',help='Reuse complete identical decks in this same model and solver directory');p.add_argument('--timeout',type=int,default=180)
    a=p.parse_args();a.work.mkdir(exist_ok=True,parents=True)
    parts=read(a.xml);verify(parts,json.loads(a.contract.read_text()));raw=a.model.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=SHA or hashlib.sha256(a.timing.read_bytes()).hexdigest()!=HASHES['timing']:raise ValueError('input identity')
    old=b'IF(V(U3_N16802890)>0.5, 7.5,0)';assert raw.count(old)==1
    (a.work/'dropout.lib').write_bytes(raw.replace(old,b'IF(V(U3_N16802890)>0.5, MAX(0,MIN(7.5,V(VIN_INT)-0.72)),0)'))
    commands=['set ngbehavior=ps']
    if a.modules:commands+=['codemodel '+str((a.modules/(k+'.cm')).resolve()) for k in ('analog','spice2poly','digital','xtradev','xtraevt','table')]
    (a.work/'.spiceinit').write_text('\n'.join(commands)+'\n')
    rows=list(csv.DictReader(a.timing.open()));template=Path(__file__).with_name('edge-template.cir').read_text()
    if a.subset:rows=rows[:a.subset]
    with ThreadPoolExecutor(a.jobs) as pool:results=list(pool.map(lambda t:trial(*t,a,parts,template),[(i,row) for i,row in enumerate(rows,1) if a.rows is None or i in a.rows]))
    header='source_row result seed_local_V seed_COMP_V seed_rail_V seed_winding_A stimulus_clock_Hz rising_edges measured_Hz shortest_period_ns shortest_high_ns longest_high_ns shortest_low_ns rail_min_V rail_max_V min_bootstrap_V'.split()
    with (a.work/'clock.csv').open('w') as f:
        w=csv.writer(f,lineterminator='\n');w.writerow(header);w.writerows([row+['']*(len(header)-len(row)) for row in results])
