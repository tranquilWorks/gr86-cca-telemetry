"""Measure enable shutdown after a hard upstream sag without the proprietary controller macro."""
import argparse,csv,gzip,itertools,subprocess,re,json
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from native import read,value,verify
from supervisor import elements

def one(t,parts,a):
    profile,sign,floor,parasitic=t
    threshold=1.164 if profile=='hot' else 1.236
    network=elements(parts,profile,sign,supply='aux',running=True,line=16)
    network=re.sub(r'(?m)^(Cen en 0) \S+',lambda m:m[1]+' '+str(value(parts,'C183')+parasitic*1e-12),network)
    d=a.out/('-'.join(map(str,t)));d.mkdir(parents=True,exist_ok=True)
    text=f"""Supervisor hard sag from 16 V. Physical SW and VOUT are outside this fixture.
Vline sensed 0 PWL(0 16 8u 16 8.01u {floor} 1m {floor})
Vaux aux 0 {3.366 if profile=='cold' else 3.234}
Vref uv_ref25 0 {2.487 if profile=='cold' else 2.513}
{network}
Bhy 0 en I={{(v(en)>{threshold})*{9e-6 if profile=='cold' else 11e-6}}}
.tran 10n 1m 0 30n uic
.control
set wr_singlescale
set wr_vecnames
run
wrdata wave.dat v(en) v(uv_sense) v(uv_fastref) v(uv_fastd)
quit
.endc
.end
"""
    (d/'edge.cir').write_text(text)
    r=subprocess.run([a.spice,'-b','edge.cir'],cwd=d,capture_output=True,timeout=120)
    if r.returncode or re.search(rb'aborted|timestep too small|^Error:',r.stdout+r.stderr,re.I|re.M):
        return [*t,'incomplete','','','']
    with (d/'wave.dat').open() as f:
        next(f);prev=None;events=[];minpre=99
        for line in f:
            time,en,*_=map(float,line.split())
            if 7e-6<time<8e-6:minpre=min(minpre,en)
            if prev and time>=8e-6 and (prev[1]>=threshold)!=(en>=threshold):
                edge=prev[0]+(time-prev[0])*(threshold-prev[1])/(en-prev[1]);events.append(edge)
            prev=(time,en)
    if time<.0009999:return [*t,'truncated','','','']
    return [*t,'measured',minpre,len(events),(events[0]-8e-6)*1e6 if events else '']
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('xml','contract','out'):p.add_argument(k,type=Path)
    p.add_argument('--spice',default='ngspice');a=p.parse_args();parts=read(a.xml);verify(parts,json.loads(a.contract.read_text()))
    cs=itertools.product(['cold','hot'],[-1,1],[0,6,6.5],[20,110])
    with ThreadPoolExecutor(5) as ex:rs=list(ex.map(lambda t:one(t,parts,a),cs))
    with (a.out/'supervisor-edges.csv').open('w') as h:
        w=csv.writer(h,lineterminator='\n');w.writerow('profile ratio_corner sag_floor_V stray_pF solve min_EN_before_V crossings first_shutdown_us'.split());w.writerows(rs)
