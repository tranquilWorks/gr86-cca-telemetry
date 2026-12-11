"""Repeat the limiting routed-board cases at smaller steps and retain the raw-voltage extrema."""
import argparse,csv,gzip,hashlib,json,re,subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np
from issued import AWK,FIELDS

def run(a):
    report=json.loads(a.summary.read_text())
    def one(item):
        key,step=item;case=report[key];deck=(a.decks/case['copper_deck']/'board.cir').read_bytes()
        assert hashlib.sha256(deck).hexdigest()==case['copper_deck']
        s=deck.decode()
        pattern=r'(?m)^\.tran \.25u ([.\d]+) 0 \.75u uic$'
        tran,=re.finditer(pattern,s);stop=float(tran[1])
        assert stop>=.009 and s.count('\nlinearize\n')<=1
        s=s[:tran.start()]+f'.tran .25u {tran[1]} 0 {step:g}u uic'+s[tran.end():]
        s=s.replace('\nlinearize\n','\n')
        p=a.out/key/str(step);p.mkdir(parents=True,exist_ok=True);(p/'board.cir').write_text(s)
        with (p/'solver.log').open('wb') as f:rc=subprocess.run([a.spice,'-b','board.cir'],cwd=p,stdout=f,stderr=subprocess.STDOUT).returncode
        assert not rc and not re.search(rb'(?im)aborted|timestep too small|^Error:',(p/'solver.log').read_bytes())
        clk=float(re.search(r'\*([\d.]+)\)\}',next(l for l in s.splitlines() if l.startswith('Bim ')))[1])
        vals=subprocess.check_output(['awk','-v',f'end={stop:g}','-v',f'clk={clk}',AWK,'wave.dat'],cwd=p,text=True).split()
        v=np.loadtxt(p/'wave.dat',skiprows=1);t=v[:,0];w=v[:,1];r=dict(zip(FIELDS,map(float,vals)))
        r.update(reg_min_V=w[t>=.006].min(),whole_peak_V=w.max(),source=case['source'],row=case['row'],case=key,max_step_us=step,
                 samples=len(t),minimum_time_s=t[np.where(t>=.006)[0][np.argmin(w[t>=.006])]],peak_time_s=t[np.argmax(w)],deck_sha256=hashlib.sha256(s.encode()).hexdigest())
        r['pass']=bool(r['reg_min_V']>=4.9 and r['whole_peak_V']<=5.1 and max(abs(r['winding_min_A']),abs(r['winding_max_A']))<3.7 and r['min_shunt_mA']>=.12 and r['starts']==1 and r['stops']==0 and r['limited_clock_equivalents']<128)
        assert t[-1]>=stop-1e-10
        shunt_t=t[np.flatnonzero(t>=.006)[np.argmin(v[t>=.006,11])]]
        section=(abs(t-r['minimum_time_s'])<40e-6)|(abs(t-r['peak_time_s'])<40e-6)|(abs(t-shunt_t)<5e-6)
        sel=set(np.where(section)[0]);idx=np.unique(np.floor(t*1e5).astype(int),return_index=True)[1]
        for i,j in zip(idx,[*idx[1:],len(t)]):
            s0=w[i:j];sel.update([i,j-1,i+np.argmin(s0),i+np.argmax(s0)])
        with (p/'samples.csv.gz').open('wb') as f,gzip.GzipFile(fileobj=f,mode='wb',filename='',mtime=0) as z:
            z.write(b'time_s,TP122_V,local_input_V,winding_A,shunt_A\n')
            for i in sorted(sel):z.write((','.join(f'{x:.12g}' for x in v[i,[0,1,2,7,11]])+'\n').encode())
        return r
    jobs=[(k,s) for k in ('lowest_regulated','highest_whole_run','lowest_shunt') if k in report for s in (.375,.1875)]
    with ThreadPoolExecutor(2) as pool:rows=list(pool.map(one,jobs))
    with (a.out/'fine.csv').open('w') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows)
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('summary','decks','out'):p.add_argument(k,type=Path)
    p.add_argument('--spice',default='ngspice');run(p.parse_args())
