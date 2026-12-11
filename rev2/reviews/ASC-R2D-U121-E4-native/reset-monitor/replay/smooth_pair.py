"""Compare two gate networks with continuous MOS channels calibrated to the fitted 5 A resistance."""
import argparse,csv,hashlib,json,math,re,shutil,subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from window_audit import audit
def run(job,a):
    name,case,plow=job
    out=a.out/(name+'-'+str(plow))/case.name;out.mkdir(parents=True,exist_ok=True)
    deck=(case/'trial.cir').read_text()
    # Apply the original 5 V Rds(on) including series resistance, not a constant
    # full-on channel immediately above threshold. The plateau is a sensitivity.
    fits={}
    for label,driver,term,plateau in [('upper','gh','vin gh sw sw',2.5),('lower','gl','sw gl ls ls',plow)]:
        calibration=getattr(a,'channel_fits',{}).get(label)
        if calibration:plateau=calibration['plateau']
        m=re.search(r'(?mi)^\.model '+label+r'_channel SW\(Ron=(\S+).*$',deck);ron=float(m[1]);vt=1.7;kp=10/(plateau-vt)**2;vch=3.3-math.sqrt(3.3**2-10/kp);rd=ron-vch/5
        if rd<=0:raise ValueError('fit implies negative series resistance')
        deck=deck.replace(m[0],f'.model {label}_channel NMOS(Level=1 VTO={vt} KP={kp:.12g} RD={rd:.12g} IS=1e-30 CBD=0 CBS=0 CGSO=0 CGDO=0 LAMBDA=0)')
        deck,n=re.subn(r'(?m)^S'+label+r' .*$',f'M{label} {term} {label}_channel W=10u L=10u',deck);assert n==1
        deck=deck.replace('@s'+label+'[i]','@m'+label+'[id]')
        fits[label]=dict(R_ohm=ron,VGS_at_5A=plateau,Vt=vt,KP=kp,series_R_ohm=rd)
        if calibration:
            from gate_benchmark import replacement,source_charge,PARTS
            suffix='hi' if label=='upper' else 'lo'
            short='h' if label=='upper' else 'l'
            drain,gate,source,_=term.split()
            d=dict(PARTS[calibration['part']],plateau=plateau)
            roll=calibration['roll'];rg=calibration['rg']
            for pat,new in [(r'^Cgd'+suffix+r' .*$',replacement(gate,drain,source,suffix,d,roll)),(r'^Cds'+suffix+r' .*$',f'Cds{suffix} {drain} {source} {d["coss"]-d["crss"]}p'),(r'^Cg'+short+r' .*$',source_charge(gate,source,suffix,d,roll))]:
                deck,n=re.subn(pat,lambda m:new,deck,flags=re.M);assert n==1
            deck,n=re.subn(r'(?m)^(Rg'+short+r' \S+ \S+) 1.7$',lambda m:m[1]+' '+str(rg),deck)
            assert n==1
            fits[label]['charge_fit']=calibration
    deck,n=re.subn(r'(?m)^\.tran \S+ 420u 380u \S+ uic',f'.tran {a.max_ns/2:g}n 420u 380u {a.max_ns:g}n uic',deck)
    assert n==1
    deck,n=re.subn(r'(?m)^(\.options )method=\w+',r'\g<1>method='+a.method,deck);assert n==1
    (out/'trial.cir').write_text(deck)
    for f in ('.spiceinit','vendor.lib'):shutil.copyfile(case/f,out/f)
    with (out/'solve.log').open('wb') as h:rc=subprocess.run([a.spice,'-b','trial.cir'],cwd=out,stdout=h,stderr=subprocess.STDOUT,timeout=1800).returncode
    log=(out/'solve.log').read_bytes();res={'group':name,'case':case.name,'low_side_plateau_axis_V':plow,'solve':'incomplete','fits':fits,'deck_sha256':hashlib.sha256(deck.encode()).hexdigest()}
    if rc==0 and not re.search(rb'aborted|timestep too small|^Error:',log,re.M|re.I):
        with (out/'closed.dat').open() as h:
            names=h.readline().split();tail=[list(map(float,line.split())) for line in h]
        if tail[-1][0]>=419.99e-6:
            c=audit(out)
            with (out/'cycles.csv').open('w') as h:
                w=csv.writer(h,lineterminator='\n');w.writerow('start_us period_ns high_ns low_ns VIN_min_V TP122_min_V TP122_max_V FB_mVpp BST_min_V peak_winding_A'.split());w.writerows(c)
            lo=lambda k:min(v[k] for v in c);hi=lambda k:max(v[k] for v in c);hz=len(c)/sum(v[1] for v in c)*1e9
            res.update(solve='measured',min_on_ns=lo(2),max_on_ns=hi(2),min_off_ns=lo(3),min_rail_V=lo(5),max_rail_V=hi(6),min_FB_mVpp=lo(7),min_BST_V=lo(8),frequency_Hz=hz,voltage_timing_screen=(lo(5)>=4.9 and hi(6)<=5.1 and hz<=1e6 and lo(2)>50 and hi(2)<=1000 and lo(3)>=200 and lo(7)>=12))
    (out/'result.json').write_text(json.dumps(res,indent=2)+'\n')
    return {k:v for k,v in res.items() if k!='fits'}
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('baseline',type=Path);p.add_argument('changed',type=Path);p.add_argument('out',type=Path);p.add_argument('--spice',default='ngspice');p.add_argument('--max-ns',type=float,default=2);p.add_argument('--method',choices=['trap','gear'],default='trap');a=p.parse_args()
    names=['16-3.3-3.3-0.503-0.04-0.15-420','8-3.267-3.135-0.503-0.16-0.99-420']
    jobs=[(tag,path/n,v) for tag,path in [('direct',a.baseline),('22ohm',a.changed)] for n in names for v in (2.7,3.1)]
    with ThreadPoolExecutor(4) as pool:rows=list(pool.map(lambda j:run(j,a),jobs))
    with (a.out/'comparison.csv').open('w') as f:
        w=csv.DictWriter(f,fieldnames=list(dict.fromkeys(k for r in rows for k in r)),lineterminator='\n');w.writeheader();w.writerows(rows)
