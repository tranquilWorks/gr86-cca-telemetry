"""Test an AC-coupled switch-node integrator against the issued FB-ripple criterion."""
import argparse,csv,gzip,json,re,shutil,subprocess
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from switch_retry import physical
def run(job,a):
    source,r,c,*profile=job
    supply,ron,step,stop=profile or (.033,.065,.99,350)
    ident=f'{source}-{r}-{c}'+(f'-{supply}-{ron}-{step}-{stop}' if profile else '')
    src=a.input/str(source);out=a.output/ident;out.mkdir(parents=True,exist_ok=True)
    raw=(src/'vendor.lib').read_bytes();old=b'IF(V(U3_N16802890)>0.5, 7.5,0)';assert raw.count(old)==1
    (out/'vendor.lib').write_bytes(raw.replace(old,b'IF(V(U3_N16802890)>0.5, MAX(0,MIN(7.5,V(VIN_INT)-0.72)),0)'))
    shutil.copyfile(src/'.spiceinit',out/'.spiceinit')
    s=physical((src/'closed.cir').read_text()).replace('linearize\n','')
    if r:
        # Initial capacitor voltages match a 5 V precharged rail without a startup kick.
        bias=5 if a.excitation=='sw' else 1.5
        network=f'Rintegrate {a.excitation} ramp {r}k\nCramp ramp 0 {c}n IC={bias}\nCinjection ramp rp 2.2n IC={bias-.8}\nRinjection rp fb 220\n'
        s=s.replace('.options',network+'.options')
    if a.clock_state!='locked':
        s=s.replace('Vsync sync 0 PULSE','Vsync sync_clock 0 PULSE')
        hold=3.3 if a.clock_state=='lost-high' else 0
        s=s.replace('Rrt rt 0',f'Bhold sync 0 V={{time<150u ? v(sync_clock) : {hold}}}\nRrt rt 0')
    if profile:
        s=s.replace('Rfeed in sensed 0.033',f'Rfeed in sensed {supply}').replace('SW(Ron=.065 ',f'SW(Ron={ron} ')
        s=s.replace('Bload rail 0 I={.99*',f'Bload rail 0 I={{{step}*').replace(' IC=0.99',f' IC={step}')
    s=s.replace('.tran 2n 350u 0 4n uic',f'.tran 4n {stop}u {stop-40}u 8n uic')
    (out/'trial.cir').write_text(s)
    with (out/'run.log').open('wb') as h:
        try:rc=subprocess.run([a.spice,'-b','trial.cir'],cwd=out,stdout=h,stderr=subprocess.STDOUT,timeout=a.timeout).returncode
        except subprocess.TimeoutExpired:rc=None
    log=(out/'run.log').read_bytes();ans=dict(line_V=source,R_kohm=r,C_nF=c,solve='timeout' if rc is None else 'incomplete')
    ans.update(excitation=a.excitation,clock=a.clock_state)
    if profile:ans.update(source_R_including_R110_ohm=supply,FET_R_ohm=ron,load_A=step,stop_us=stop)
    if rc==0 and not re.search(rb'aborted|^Error:|timestep too small',log,re.M|re.I):
        with (out/'closed.dat').open() as f:
            h=next(f);data=[list(map(float,l.split())) for l in f]
        if data and data[-1][0]>=(stop-.01)*1e-6:
            data=[v for v in data if v[0]>=(stop-24)*1e-6];edges=[];pp=[]
            for i in range(1,len(data)):
                prev,row=data[i-1:i+1]
                if prev[3]<2.4<=row[3]:
                    if edges:pp.append(1000*(max(x[5] for x in data[edges[-1]:i])-min(x[5] for x in data[edges[-1]:i])))
                    edges.append(i)
            if pp:
                ans.update(solve='measured',cycles=len(pp),FB_min_cycle_mVpp=min(pp),FB_max_cycle_mVpp=max(pp),TP122_min_V=min(t[2] for t in data),TP122_max_V=max(t[2] for t in data),BST_min_V=min(t[9] for t in data),frequency_Hz=len(pp)/(data[edges[-1]][0]-data[edges[0]][0]))
                rr=[v for v in data if v[0]>=(stop-3)*1e-6]
                (out/'final-cycles.csv.gz').write_bytes(gzip.compress((','.join(h.split())+'\n'+''.join(','.join(map(str,row))+'\n' for row in rr)).encode(),mtime=0))
    (out/'result.json').write_text(json.dumps(ans,indent=2)+'\n');return ans
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('input',type=Path);p.add_argument('output',type=Path);p.add_argument('--stress',action='store_true');p.add_argument('--excitation',choices=['sw','syncout'],default='sw');p.add_argument('--clock-state',choices=['locked','lost-low','lost-high'],default='locked');p.add_argument('--r-kohm',type=float,default=10);p.add_argument('--c-nf',type=float,default=3.3);p.add_argument('--spice',default='ngspice');p.add_argument('--timeout',type=int,default=300);p.add_argument('--jobs',type=int,default=6);a=p.parse_args()
    cases=[(v,r,c) for v in (8,16) for r,c in [(0,0),(10,3.3),(4.7,3.3),(10,1)]]
    if a.stress:
        # Resistor and capacitor tolerances load the SW integrator in opposite directions.
        cases=[(v,round(a.r_kohm*r,6),round(a.c_nf*c,6),.503,drive,load,420) for v in (8,16) for r,c,drive,load in [(1.01,1.05,.160,.99),(.99,.95,.160,.99),(1,1,.040,.15)]]
    with ThreadPoolExecutor(a.jobs) as pool:rs=list(pool.map(lambda c:run(c,a),cases))
    with (a.output/'results.csv').open('w') as f:
        w=csv.DictWriter(f,fieldnames=list(dict.fromkeys(k for r in rs for k in r)),lineterminator='\n');w.writeheader();w.writerows(rs)
