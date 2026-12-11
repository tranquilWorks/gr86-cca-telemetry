"""Evaluate the two-diode external VCC connection in selected powered switching windows."""
import argparse
import csv
import hashlib
import json
import re
import shutil
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from window_audit import audit
def simulate(job,a):
    case,voltage=job
    out=a.out/(case.name+'-'+str(voltage));out.mkdir(parents=True,exist_ok=True)
    s=(case/'trial.cir').read_text()
    if s.count('vcc vin LM5146-Q1_TRANS')!=1:raise ValueError('controller pin map')
    s=s.replace('vcc vin LM5146-Q1_TRANS','vcc ctlvin LM5146-Q1_TRANS')
    # A current-limited auxiliary source with input power reflected to the 5 V output.
    # This model tests the interface. It is independent of any candidate boost controller.
    network=f"""
Dauxin vin ctlvin auxdiode
Cauxin ctlvin 0 100n IC=7
Dreverse vcc ctlvin auxdiode
.model auxdiode D(Is=2n N=1.15 Rs=.32 Cjo=20p)
Vauxmon auxreg auxdrive 0
Baux 0 auxreg I={{min(.065,max(0,({voltage}-v(auxreg))/.8))}}
Cauxreserve auxreg 0 2.2u IC={voltage}
Daux auxdrive vcc auxdiode
Bconsume rail 0 I={{max(0,i(Vauxmon))*v(auxreg)/(.75*max(2,v(rail)))}}
Iactive vcc 0 2.3m
"""
    s=s.replace('.options',network+'\n.options',1)
    if getattr(a,'converter_input',None):
        # The auxiliary converter supplies the reserve capacitor. Its input sees
        # the converter's delivered energy, including capacitor recharge.
        node=a.converter_input
        s=s.replace('Baux 0 auxreg I=', 'Vconverter 0 returnaux 0\nBaux returnaux auxreg I=')
        s=s.replace('Bconsume rail 0 I={max(0,i(Vauxmon))*v(auxreg)/(.75*max(2,v(rail)))}',
                    f'Bconsume {node} 0 I={{max(0,i(Vconverter))*v(auxreg)/(.75*max(2,v({node})))}}')
        if s.count('i(Vconverter)')!=1:raise ValueError('converter input load missing')
    if getattr(a,'method',None):
        s,n=re.subn(r'(?m)^(\.options )method=\w+',r'\g<1>method='+a.method,s);assert n==1
        s,n=re.subn(r'(?m)^\.tran \S+ 420u 380u \S+ uic','.tran 1n 420u 380u 2n uic',s);assert n==1
    s=re.sub(r'(?m)^(\.save .*)$',r'\1 v(ctlvin) v(vcc) v(auxreg) i(Vauxmon) @dauxin[id]',s)
    s=re.sub(r'(?m)^(wrdata closed.dat .*)$',r'\1 v(ctlvin) v(vcc) v(auxreg) i(Vauxmon) @dauxin[id]',s)
    lib=(case/'vendor.lib').read_bytes()
    # Keep the dropout ceiling, but an ideal voltage source directly on VCC prevents external drive.
    # Use a one-way 40 mA source and route the low-side driver's feed from actual VCC.
    old=b'E_U3_ABM4         VCC 0 VALUE';assert lib.count(old)==1
    lib=lib.replace(old,b'E_U3_ABM4         VCC_LDO_TARGET 0 VALUE')
    low=b'E_U4_E3         U4_N16855274 AGND VCC AGND 1'
    assert lib.count(low)==1
    lib=lib.replace(low,b'V_U4_LO_FEED VCC U4_N16855274 0\r\nB_U3_LDO 0 VCC I={min(.040,max(0,(v(VCC_LDO_TARGET)-v(VCC))/.5))}')
    (out/'trial.cir').write_text(s);(out/'vendor.lib').write_bytes(lib);shutil.copyfile(case/'.spiceinit',out/'.spiceinit')
    with (out/'solve.log').open('wb') as f:rc=subprocess.run([a.spice,'-b','trial.cir'],cwd=out,stdout=f,stderr=subprocess.STDOUT,timeout=1800).returncode
    log=(out/'solve.log').read_bytes();ans={'case':case.name,'aux_target_V':voltage,'converter_input_node':getattr(a,'converter_input',None),'solve':'incomplete','deck_sha256':hashlib.sha256(s.encode()).hexdigest(),'macro_sha256':hashlib.sha256(lib).hexdigest()}
    if rc or re.search(rb'aborted|timestep too small|^Error:',log,re.M|re.I):return ans
    with (out/'closed.dat').open() as f:
        keys=f.readline().split();rows=[dict(zip(keys,map(float,r.split()))) for r in f if r.strip()]
    if not rows or rows[-1]['time']<419.99e-6:return ans
    cycles=audit(out);z=[r for r in rows if r['time']>=396e-6]
    def extremes(key):return min(r[key] for r in z),max(r[key] for r in z)
    def mean(key):return sum((x[key]+y[key])*.5*(y['time']-x['time']) for x,y in zip(z,z[1:]))/(z[-1]['time']-z[0]['time'])
    ans.update(solve='measured',cycles=len(cycles),frequency_Hz=1e9*len(cycles)/sum(r[1] for r in cycles),min_on_ns=min(r[2] for r in cycles),max_on_ns=max(r[2] for r in cycles),min_off_ns=min(r[3] for r in cycles),min_FB_mVpp=min(r[7] for r in cycles),min_regulated_V=extremes('v(rail)')[0],max_regulated_V=extremes('v(rail)')[1],min_VCC_V=extremes('v(vcc)')[0],min_BST_V=extremes('v(bst,sw)')[0],peak_abs_VGS=max(max(abs(r[k]) for k in ('v(gh,sw)','v(gl,ls)')) for r in z),mean_aux_mA=1000*mean('i(Vauxmon)'),max_reverse_input_uA=max(0,-extremes('@dauxin[id]')[0])*1e6)
    return ans
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('inputs',type=Path);p.add_argument('out',type=Path);p.add_argument('--spice',default='ngspice');p.add_argument('--converter-input',choices=['rail','vin']);p.add_argument('--method',choices=['trap','gear']);p.add_argument('--targets',nargs='+',type=float,default=[8.55,9.05]);a=p.parse_args()
    cases=[f.parent for f in a.inputs.glob('*/trial.cir') if '3.267-' in f.parent.name]
    if len(cases)!=2:raise ValueError('expected 7.8 and 16 V heavy-load windows')
    with ThreadPoolExecutor(2) as pool:r=list(pool.map(lambda x:simulate(x,a),[(c,v) for c in sorted(cases,reverse=True) for v in a.targets]))
    with (a.out/'auxiliary-windows.csv').open('w') as f:
        w=csv.DictWriter(f,fieldnames=list(dict.fromkeys(k for row in r for k in row)),lineterminator='\n');w.writeheader();w.writerows(r)
