"""Replay the reference-current loss at the routed board's unload edge with matched capacitor and placement trials."""
import argparse,csv,hashlib,re,subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np

def test(a):
    baseline=a.source.read_text();rx=r'(?m)^Cshunt (\S+) za (\S+)$'
    m=re.search(rx,baseline);assert m and m[1]=='pc130_1' and '\nlinearize\n' not in baseline
    cap=float(m[2]);jobs=[(v,p) for v in a.values for p in a.positions]
    def one(item):
        nf,position=item
        pad='pu122_4' if position=='local' else 'pc130_1'
        if position=='local':sub=f'Cshunt {pad} za {cap*nf/10:.15g}'
        elif position=='series':
            sub=f'Rshuntcap pc130_1 shuntcap_pad 10\nCshunt shuntcap_pad za {cap*nf/10:.15g}'
        else:sub=f'Cshunt {pad} za {cap*nf/10:.15g}'
        deck=re.sub(rx,sub,baseline)
        deck,n=re.subn(r'(?m)^(\.tran \.25u 0.009 0 )\S+( uic)',lambda m:m[1]+f'{a.step:g}u'+m[2],deck);assert n==1
        for pat in ('.save ','wrdata wave.dat '):
            deck='\n'.join(line+' v(pu122_4) v(pc130_1) v(za)' if line.startswith(pat) else line for line in deck.splitlines())+'\n'
        d=a.out/(str(nf)+'n-'+position);d.mkdir(parents=True,exist_ok=True);(d/'board.cir').write_text(deck)
        with (d/'gear.log').open('wb') as f:rc=subprocess.run([a.spice,'-b','board.cir'],cwd=d,stdout=f,stderr=subprocess.STDOUT).returncode
        assert not rc and not re.search(rb'(?im)aborted|timestep too small|^Error:',(d/'gear.log').read_bytes())
        w=np.loadtxt(d/'wave.dat',skiprows=1);t=w[:,0];rail=w[:,1];sh=w[:,11]*1000
        assert t[-1]>=.009-1e-10;regulated=t>=.006;i=np.where(regulated)[0];j=i[sh[i].argmin()]
        # Interpolate all 0.120 mA crossings. The stated elapsed time is only within the regulated window.
        a1=sh[:-1];b1=sh[1:];start=t[:-1];dt=np.diff(t);frac=np.zeros(len(dt));both=(a1<.12)&(b1<.12);frac[both]=1
        up=(a1<.12)&(b1>=.12);down=(a1>=.12)&(b1<.12)
        frac[up]=(.12-a1[up])/(b1[up]-a1[up]);frac[down]=(.12-b1[down])/(a1[down]-b1[down])
        elapsed=1e9*np.sum((dt*frac)[start>=.006])
        with (d/'edge.csv').open('w') as f:
            writer=csv.writer(f,lineterminator='\n');writer.writerow(['t_s','TP122_V','U122_KA_V','reference_current_mA','U122_cathode_V','C130_rail_pad_V','reference_anode_V'])
            for k in np.where(np.abs(t-.008)<100e-9)[0]:writer.writerow([t[k],rail[k],w[k,10],sh[k],*w[k,-3:]])
        return dict(position=position,nominal_C_nF=nf,fixture_C_nF=cap*1e9*nf/10,max_step_us=a.step,samples=len(w),shunt_min_mA=sh[j],min_at_s=t[j],
                    below_0p12mA_ns=elapsed,regulated_min_V=rail[i].min(),whole_max_V=rail.max(),
                    shunt_pass=bool(sh[j]>=.12),rail_pass=bool(rail[i].min()>=4.9 and rail.max()<=5.1),deck_sha256=hashlib.sha256(deck.encode()).hexdigest())
    with ThreadPoolExecutor(a.jobs) as pool:rows=list(pool.map(one,jobs))
    with (a.out/'results.csv').open('w') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows)
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for key in ('source','out'):p.add_argument(key,type=Path)
    p.add_argument('--values',nargs='+',type=float,default=[.1,.47,1,2.2,4.7,10]);p.add_argument('--positions',nargs='+',choices=['fitted','local','series'],default=['fitted','local']);p.add_argument('--step',type=float,default=.1875);p.add_argument('--jobs',type=int,default=4);p.add_argument('--spice',default='ngspice');test(p.parse_args())
