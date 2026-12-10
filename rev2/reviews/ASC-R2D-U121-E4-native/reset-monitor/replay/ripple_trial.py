"""Test an AC-coupled switch-node integrator against the issued FB-ripple criterion."""
from wave_header import header
import argparse,csv,gzip,json,re,shutil,subprocess
from native import read, verify, value
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from switch_retry import physical
from vendor import generate
from warm import warm_circuit
from closed_clock import closed_circuit
def fitted_inputs(a):
    parts=read(a.xml);verify(parts,json.loads(a.contract.read_text()))
    if parts['L121'][1]!='SRP1265A-220M' or abs(value(parts,'L121')-22e-6)>1e-12:
        raise ValueError('unsupported L121 DCR and saturation profile')
    if parts['Y121'][1]!='SIT8924BA-11-XXE-13.560000' or parts['U124'][1]!='74VHC393FT(BJ)':
        raise ValueError('unsupported clock division or frequency profile')
    if a.excitation=='syncout' and parts['U121'][2]['7']!='5V_SYNC_OUT':
        raise ValueError('SYNCOUT is not connected in this candidate')
    inputs=a.output/'fitted-inputs'
    for line in (8,16):
        original=a.input/str(line);folder=inputs/str(line)
        generate(a.xml,a.contract,original/'vendor.lib',folder,running=True,line=line)
        shutil.copyfile(original/'.spiceinit',folder/'.spiceinit')
        warm=warm_circuit((folder/'vendor.cir').read_text(),line)
        (folder/'closed.cir').write_text(closed_circuit(warm,2,350,4))
    return parts,inputs

def run(job,a):
    source,r,c,*profile=job
    supply,ron,step,stop=profile or (.033,.065,.99,350)
    ident=f'{source}-{r}-{c}'+(f'-{supply}-{ron}-{step}-{stop}' if profile else '')
    template=8 if source<=8 else 16
    src=a.input/str(template);out=a.output/ident;out.mkdir(parents=True,exist_ok=True)
    raw=(src/'vendor.lib').read_bytes();old=b'IF(V(U3_N16802890)>0.5, 7.5,0)';assert raw.count(old)==1
    (out/'vendor.lib').write_bytes(raw.replace(old,b'IF(V(U3_N16802890)>0.5, MAX(0,MIN(7.5,V(VIN_INT)-0.72)),0)'))
    shutil.copyfile(src/'.spiceinit',out/'.spiceinit')
    s=physical((src/'closed.cir').read_text()).replace('linearize\n','')
    if source!=template:
        orig=f'Vline in 0 {template}\n'
        if s.count(orig)!=1:raise ValueError('fixture line source differs')
        s=s.replace(orig,f'Vline in 0 {source:g}\n')
    if r:
        # Initial capacitor voltages match a 5 V precharged rail without a startup kick.
        bias=5 if a.excitation=='sw' else 1.5
        coupling=value(a.parts,'C184')*1e9 if a.xml and a.excitation=='syncout' else 2.2
        damping=value(a.parts,'R185') if a.xml and a.excitation=='syncout' else 220
        coupling*=getattr(a,'coupling_scale',1.0);damping*=getattr(a,'damping_scale',1.0)
        bounded=getattr(a,'min_pin_swing',False)
        if bounded:
            if a.excitation!='syncout':raise ValueError('pin voltage limits apply to SYNCOUT')
            bias=1.7
        driver='loaded_syncout' if bounded else a.excitation
        network=f'Rintegrate {driver} ramp {r}k\nCramp ramp 0 {c}n IC={bias}\nCinjection ramp rp {coupling:g}n IC={bias-.8}\nRinjection rp fb {damping:g}\n'
        if bounded:network='Bpinbound loaded_syncout 0 V={.4+2.6*v(syncout)/3}\n'+network
        s=s.replace('.options',network+'.options')
    if a.clock_state!='locked':
        hold=3.3 if a.clock_state=='lost-high' else 0.
        if a.direct_loss:
            # Identical 2 ns input edges before 150 us. Use one native PWL source
            # and a finite edge for the last transition into the held state.
            pts=[(0.,0.)];cut=150e-6;period=1.17994e-6;first=1e-6;k=0
            while first+k*period<cut:
                t=first+k*period
                pts += [(t+dt,val) for dt,val in ((0.,0.),(2e-9,3.3),(590e-9,3.3),(592e-9,0.)) if t+dt<cut]
                k+=1
            pts.extend([(cut,pts[-1][1]),(cut+2e-9,hold)])
            s=re.sub(r'(?m)^Vsync sync 0 PULSE.*', 'Vsync sync 0 PWL('+ ' '.join(f'{t:.12g} {v:g}' for t,v in pts)+')',s)
        else:
            s=s.replace('Vsync sync 0 PULSE','Vsync sync_clock 0 PULSE')
            s=s.replace('Rrt rt 0',f'Bhold sync 0 V={{time<150u ? v(sync_clock) : {hold}}}\nRrt rt 0')
    if profile:
        s=s.replace('Rfeed in sensed 0.033',f'Rfeed in sensed {supply}').replace('SW(Ron=.065 ',f'SW(Ron={ron} ')
        s=s.replace('Bload rail 0 I={.99*',f'Bload rail 0 I={{{step}*').replace(' IC=0.99',f' IC={step}')
    s=s.replace('.tran 2n 350u 0 4n uic',f'.tran {a.max_ns/2:g}n {stop}u {stop-40}u {a.max_ns:g}n uic')
    (out/'trial.cir').write_text(s)
    if getattr(a,'prepare_only',False):return {'line_V':source,'solve':'prepared'}
    with (out/'run.log').open('wb') as h:
        try:rc=subprocess.run([a.spice,'-b','trial.cir'],cwd=out,stdout=h,stderr=subprocess.STDOUT,timeout=a.timeout).returncode
        except subprocess.TimeoutExpired:rc=None
    log=(out/'run.log').read_bytes();ans=dict(line_V=source,R_kohm=r,C_nF=c,solve='timeout' if rc is None else 'incomplete')
    ans.update(excitation=a.excitation,clock=a.clock_state,max_step_ns=a.max_ns,loss_source='direct-PWL' if a.direct_loss else 'original')
    if getattr(a,'min_pin_swing',False) or getattr(a,'coupling_scale',1)!=1 or getattr(a,'damping_scale',1)!=1:
        ans.update(SYNCOUT_min_pin_swing=getattr(a,'min_pin_swing',False),C184_scale=a.coupling_scale,R185_scale=a.damping_scale)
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
                high=[];low=[];prev_edge=None
                for last,now in zip(data,data[1:]):
                    va=last[3]-.5*last[9];vb=now[3]-.5*now[9]
                    if (va<0)==(vb<0):continue
                    at=last[0]+(now[0]-last[0])*(-va)/(vb-va)
                    (high if vb>va else low).append(at)
                if len(high)>1 and len(low)>1:
                    ans.update(shortest_period_ns=min(y-x for x,y in zip(high,high[1:]))*1e9,
                              shortest_high_ns=min(min(y-x for y in low if y>x) for x in high if x<low[-1])*1e9,
                              shortest_low_ns=min(min(y-x for y in high if y>x) for x in low if x<high[-1])*1e9,
                              peak_winding_A=max(abs(x[10]) for x in data))
                rr=[v for v in data if v[0]>=(stop-3)*1e-6]
                (out/'final-cycles.csv.gz').write_bytes(gzip.compress((header(h)+''.join(','.join(map(str,row))+'\n' for row in rr)).encode(),mtime=0))
    (out/'result.json').write_text(json.dumps(ans,indent=2)+'\n');return ans
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('input',type=Path);p.add_argument('output',type=Path);p.add_argument('--min-pin-swing',action='store_true');p.add_argument('--coupling-scale',type=float,default=1);p.add_argument('--damping-scale',type=float,default=1);p.add_argument('--prepare-only',action='store_true');p.add_argument('--lines',nargs='+',type=float,default=[8,16]);p.add_argument('--xml',type=Path);p.add_argument('--contract',type=Path);p.add_argument('--stress',action='store_true');p.add_argument('--max-ns',type=float,default=8);p.add_argument('--direct-loss',action='store_true');p.add_argument('--only-failed',type=Path);p.add_argument('--excitation',choices=['sw','syncout'],default='sw');p.add_argument('--clock-state',choices=['locked','lost-low','lost-high'],default='locked');p.add_argument('--r-kohm',type=float);p.add_argument('--c-nf',type=float);p.add_argument('--spice',default='ngspice');p.add_argument('--timeout',type=int,default=300);p.add_argument('--jobs',type=int,default=6);a=p.parse_args()
    if bool(a.xml)!=bool(a.contract):p.error('supply both candidate XML and contract')
    if a.xml:a.parts,a.input=fitted_inputs(a)
    if a.r_kohm is None:a.r_kohm=value(a.parts,'R184')/1e3 if a.xml and a.excitation=='syncout' else 10
    if a.c_nf is None:a.c_nf=value(a.parts,'C183')*1e9 if a.xml and a.excitation=='syncout' else 3.3
    cases=[(v,r,c) for v in (8,16) for r,c in [(0,0),(10,3.3),(4.7,3.3),(10,1)]]
    if a.stress:
        # Resistor and capacitor tolerances load the SW integrator in opposite directions.
        cases=[(v,round(a.r_kohm*r,6),round(a.c_nf*c,6),.503,drive,load,420) for v in a.lines for r,c,drive,load in [(1.01,1.05,.160,.99),(.99,.95,.160,.99),(1,1,.040,.15)]]
    if a.only_failed:
        with a.only_failed.open() as f:
            missing={(float(row['line_V']),float(row['R_kohm']),float(row['C_nF'])) for row in csv.DictReader(f) if row['solve']!='measured'}
        cases=[row for row in cases if row[:3] in missing]
    with ThreadPoolExecutor(a.jobs) as pool:rs=list(pool.map(lambda c:run(c,a),cases))
    with (a.output/'results.csv').open('w') as f:
        w=csv.DictWriter(f,fieldnames=list(dict.fromkeys(k for r in rs for k in r)),lineterminator='\n');w.writeheader();w.writerows(rs)
