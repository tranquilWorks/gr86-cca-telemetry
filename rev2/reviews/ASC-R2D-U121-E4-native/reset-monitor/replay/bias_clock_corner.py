"""Test an auxiliary bias interface at the identified frozen-clock failure with a finite internal bootstrap diode."""
import argparse,csv,hashlib,json,math,re,shutil,subprocess
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from window_audit import audit

def run(a):
    main=(a.fixture/'trial.cir').read_text();aux=(a.reference/'trial.cir').read_text()
    assert main.count('Rparallel rail fb 69800.0')==aux.count('Rparallel rail fb 69800.0')==1
    macro=(a.reference/'vendor.lib').read_bytes()
    assert macro.count(b'B_U3_LDO 0 VCC')==1
    macro=macro.replace(b'B_U3_LDO 0 VCC',b'B_U3_LDO VIN VCC')
    needle=rb'(?mi)^(D_U4_D18[ \t]+VCC[ \t]+BST[ \t]+)D_D2([ \t]*)\r?$'
    macro,n=re.subn(needle,lambda m:m[1]+b'D_BOOT_REAL'+m[2],macro);assert n==1
    block=aux[aux.index('Dauxin vin ctlvin'):aux.index('.options method=')]
    resist=1.;ideality=1.3;thermal=8.617333262e-5*300.15
    def one(q):
        target,option=q;out=a.out/f'{target:g}-{option}';out.mkdir(parents=True,exist_ok=True)
        s=main.replace('vcc vin LM5146-Q1_TRANS','vcc ctlvin LM5146-Q1_TRANS')
        add=block.replace('8.18',f'{target:g}')
        assert f'{target:g}-v(auxreg)' in add
        if option=='passive':
            ex=a.edge.read_text()
            add+=ex[ex.index('Rrise lo padgate'):ex.index('.options method=')].replace('.temp 25\n','')
            s=s.replace('Rgl lo gl 1.7','Rgl padgate gl 1.7')
        iss=.020/math.expm1((.9-.020*resist)/(ideality*thermal))
        s=s.replace('.options method=',f'.model D_BOOT_REAL D(Is={iss:.12g} N=1.3 Rs=1 Cjo=5p Vj=.65 M=.33 Tt=1n Tnom=27)\n'+add+'.options method=')
        s=re.sub(r'(?m)^\.tran \S+ 420u 380u \S+ uic','.tran 1n 420u 380u 2n uic',s)
        s=re.sub(r'(?m)^\.options method=\w+', '.options method=trap',s)
        s=re.sub(r'(?m)^(\.save .*|wrdata closed.dat .*)$',r'\1 v(vcc) v(auxreg) i(Vauxmon) v(ctlvin)',s)
        (out/'trial.cir').write_text(s);(out/'vendor.lib').write_bytes(macro);shutil.copyfile(a.fixture/'.spiceinit',out/'.spiceinit')
        with (out/'solver.log').open('wb') as f:rc=subprocess.run([a.spice,'-b','trial.cir'],cwd=out,stdout=f,stderr=subprocess.STDOUT,timeout=2400).returncode
        log=(out/'solver.log').read_bytes();r=dict(target_V=target,lower_gate=option,solve='incomplete',source_sha256=hashlib.sha256(main.encode()).hexdigest(),deck_sha256=hashlib.sha256(s.encode()).hexdigest(),macro_sha256=hashlib.sha256(macro).hexdigest())
        if not rc and not re.search(rb'(?im)timestep too small|aborted|^Error:',log):
            with (out/'closed.dat').open() as f:
                keys=next(f).split();arr=[list(map(float,line.split())) for line in f if line.strip()]
            assert arr[-1][0]>=419.99e-6;v=[q for q in arr if q[0]>=396e-6];cy=audit(out);lo=lambda i:min(x[i] for x in cy);hi=lambda i:max(x[i] for x in cy)
            for name,k in [('vcc_min_V','v(vcc)'),('bst_min_V','v(bst,sw)'),('rail_min_V','v(rail)')]:r[name]=min(x[keys.index(k)] for x in v)
            r.update(solve='measured',rail_max_V=max(x[keys.index('v(rail)')] for x in v),cycles=len(cy),min_on_ns=lo(2),max_on_ns=hi(2),min_off_ns=lo(3),fb_min_mVpp=lo(7),Hz=1e9*len(cy)/sum(x[1] for x in cy),winding_abs_A=hi(9))
        (out/'result.json').write_text(json.dumps(r,indent=2)+'\n');return r
    with ThreadPoolExecutor(a.jobs) as pool:rows=list(pool.map(one,[(v,g) for v in a.targets for g in a.gates]))
    with (a.out/'windows.csv').open('w') as f:
        w=csv.DictWriter(f,fieldnames=list(dict.fromkeys(k for r in rows for k in r)),lineterminator='\n');w.writeheader();w.writerows(rows)
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('fixture','reference','edge','out'):p.add_argument(k,type=Path)
    p.add_argument('--targets',type=float,nargs='+',default=[8.18,8.55]);p.add_argument('--gates',nargs='+',default=['direct','passive'])
    p.add_argument('--jobs',type=int,default=2);p.add_argument('--spice',default='ngspice');run(p.parse_args())
