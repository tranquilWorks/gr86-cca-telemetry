"""Load the actual regulated 5 V rail with an auxiliary boost converter's reflected power in the clock-loss test."""
import argparse,csv,hashlib,json,re,shutil,subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from window_audit import audit
from native import value,read

def run(a):
    parts=read(a.xml)
    original=(a.fixture/'trial.cir').read_text()
    stage=(a.stage/'trial.cir').read_text()
    observed=[]
    def one(target):
        out=a.out/str(target);out.mkdir(parents=True,exist_ok=True)
        deck=original
        def change(before,after):
            nonlocal deck
            if deck.count(before)!=1:raise ValueError(before)
            deck=deck.replace(before,after)
        for part in ('Rrise','Clocal'):
            change(next(x for x in deck.splitlines() if x.startswith(part+' ')),next(x for x in stage.splitlines() if x.startswith(part+' ')))
        change('Csh rail za 1e-08 IC=2.5',f'Csh rail za {value(parts,"C130"):.12g} IC=2.5')
        change('(8.18-v(auxreg))',f'({target}-v(auxreg))')
        change('2.2u IC=8.18',f'2.2u IC={target}')
        change('.options method=trap',f'.options method={a.method}')
        change('.tran 1n 420u 380u 2n uic',f'.tran {a.step_ns/2:g}n 420u 380u {a.step_ns:g}n uic')
        feed='vin' if a.protected else 'rail'
        initial=7 if a.protected else 5
        change('Bconsume vin 0 I={max(0,i(Vconverter))*v(auxreg)/(.75*max(2,v(vin)))}',
               f'Vboostload {feed} boost_in 0\nBconsume boost_in 0 I={{max(0,i(Vconverter))*v(auxreg)/(.75*max(2,v(boost_in)))}}\nCboostinput boost_in 0 2.2u IC={initial}')
        if a.protected:
            change('2.2u IC='+str(target), '22u IC='+str(target))
        if a.bootstrap_schottky:
            change('Vsense_diode diode_k lo 0','Dexternal_boot vcc bst dout\nVsense_diode diode_k lo 0')
        deck='\n'.join(line+' i(Vboostload)' if line.startswith(('.save ','wrdata ')) else line for line in deck.splitlines())+'\n'
        (out/'trial.cir').write_text(deck)
        for nm in ('vendor.lib','.spiceinit'):shutil.copyfile(a.fixture/nm,out/nm)
        with (out/'log.txt').open('wb') as log:rc=subprocess.run([a.spice,'-b','trial.cir'],cwd=out,stdout=log,stderr=subprocess.STDOUT,timeout=1800).returncode
        result=dict(target_V=target,solve='incomplete',fixture_sha256=hashlib.sha256(original.encode()).hexdigest(),deck_sha256=hashlib.sha256(deck.encode()).hexdigest())
        if not rc and not re.search(rb'(?im)aborted|timestep too small|^error:',(out/'log.txt').read_bytes()):
            import numpy as np
            with (out/'closed.dat').open() as f:
                cols=next(f).split();w=np.loadtxt(f)
            assert w[-1,0]>=419.999e-6
            cycles=audit(out);first=cycles[0][0]*1e-6;end=cycles[-1][0]*1e-6+cycles[-1][1]*1e-9
            t=w[:,0];at=np.r_[first,t[(t>first)&(t<end)],end]
            def data(k):return np.interp(at,t,w[:,cols.index(k)])
            lo=min(c[3] for c in cycles);bst=data('v(bst,sw)').min();v=data('v(rail)')
            ib=data('i(Vboostload)');hz=1e9*len(cycles)/sum(c[1] for c in cycles)
            result.update(solve='measured',cycles=len(cycles),Hz=hz,off_min_ns=lo,on_max_ns=max(c[2] for c in cycles),on_min_ns=min(c[2] for c in cycles),bst_min_V=bst,TP122_min_V=v.min(),TP122_max_V=v.max(),fb_min_mVpp=min(c[7] for c in cycles),winding_abs_A=max(c[9] for c in cycles),average_boost_input_mA=1e3*np.trapezoid(ib,at)/(end-first),peak_boost_input_A=ib.max())
        (out/'result.json').write_text(json.dumps(result,indent=2)+'\n');return result
    with ThreadPoolExecutor(a.jobs) as pool:observed=list(pool.map(one,a.targets))
    with (a.out/'bias.csv').open('w') as f:
        writer=csv.DictWriter(f,list(dict.fromkeys(k for row in observed for k in row)),lineterminator='\n');writer.writeheader();writer.writerows(observed)
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('xml','fixture','stage','out'):p.add_argument(k,type=Path)
    p.add_argument('--method',choices=['gear','trap'],default='trap');p.add_argument('--step-ns',type=float,default=2);p.add_argument('--protected',action='store_true');p.add_argument('--bootstrap-schottky',action='store_true');p.add_argument('--spice',required=True);p.add_argument('--targets',nargs='+',type=float,default=[8.0,8.3,8.6]);p.add_argument('--jobs',type=int,default=3);run(p.parse_args())
