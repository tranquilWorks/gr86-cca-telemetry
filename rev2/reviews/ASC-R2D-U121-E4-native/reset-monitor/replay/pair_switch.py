"""Measure a fitted mixed MOSFET pair with separate channel, capacitance and gate-charge sensitivities."""
from wave_header import header
import argparse,csv,gzip,hashlib,json,re,shutil,subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace
from native import read,verify
from pair_issued import check
from ripple_trial import fitted_inputs,run as prepare
from window_audit import audit
def run(a):
    parts=read(a.xml);verify(parts,json.loads(a.contract.read_text()));check(parts)
    opt=SimpleNamespace(xml=a.xml,contract=a.contract,excitation='syncout',input=a.input,output=a.out,prepare_only=True)
    opt.parts,opt.input=fitted_inputs(opt)
    def one(source):
        data=json.loads((source/'result.json').read_text());opt0=SimpleNamespace(**vars(opt));opt0.output=a.out/'inputs'
        opt0.max_ns=data['max_step_ns'];opt0.clock_state=data['clock'];opt0.direct_loss=data['loss_source']=='direct-PWL'
        opt0.min_pin_swing=data.get('SYNCOUT_min_pin_swing',False);opt0.coupling_scale=data.get('C184_scale',1);opt0.damping_scale=data.get('R185_scale',1)
        case=[data[k] for k in ('line_V','R_kohm','C_nF','source_R_including_R110_ohm','FET_R_ohm','load_A','stop_us')]
        prepare(case,opt0)
        initial=opt0.output/source.name;deck=(initial/'trial.cir').read_text();out=a.out/source.name;out.mkdir(exist_ok=True)
        for f in ('vendor.lib','.spiceinit'):shutil.copyfile(initial/f,out/f)
        # Both capacitance limits are at 25 V, 1 MHz. Keep Crss bounded by Coss for each die.
        caps=(2309.,133.,95.,882.,63.,48.) if a.max_caps else (1736.,111.,70.,663.,52.,35.)
        if data['load_A']==.99:rh,rl=.121,.340
        else:rh,rl=.035,.100
        def once(pattern,replacement):
            nonlocal deck
            deck,n=re.subn(pattern,replacement,deck,flags=re.M);assert n==1,pattern
        once(r'^Supper vin sw gh sw gate$','Supper vin sw gh sw upper_channel')
        once(r'^Slower sw ls gl ls gate$','Slower sw ls gl ls lower_channel')
        once(r'^.model gate SW\(Ron=\S+ (.*)$',f'.model upper_channel SW(Ron={rh} '+r'\1'+f'\n.model lower_channel SW(Ron={rl} '+r'\1')
        for name,val in [('Cgh',caps[0]-caps[2]),('Cgdhi',caps[2]),('Cdshi',caps[1]-caps[2]),('Cgl',caps[3]-caps[5]),('Cgdlo',caps[5]),('Cdslo',caps[4]-caps[5])]:
            once('^('+name+r' \S+ \S+) \S+$',r'\g<1> '+f'{val:g}p')
        once(r'^(.save .*)$',r'\1 v(gh) v(gl)')
        once(r'^(wrdata closed.dat .*)$',r'\1 v(gh,sw) v(gl,ls)')
        if a.gate_on is not None:
            # Keep the 1.7 Ω internal gate assumption. Parallel discharge
            # diodes let each driver's sink bypass the added turn-on resistor.
            for pin,drive,gate in (('h','ho','gh'),('l','lo','gl')):
                outpin='bufgate'+pin
                once('^R'+gate+' '+drive+' '+gate+' 1.7$',f'R{gate} {outpin} {gate} 1.7\nRturn{pin} {drive} {outpin} {a.gate_on:g}\nDoff{pin} {outpin} {drive} gate_discharge')
            deck=deck.replace('.options','.model gate_discharge D(Is=5n N=1.08 Rs=.5 Cjo=12p)\n.options',1)
        if a.observe_loss:
            once(r'^(.save .*)$',r'\1 @supper[i] @slower[i] v(sw) v(ls)')
            once(r'^(wrdata closed.dat .*) v\(gh,sw\) v\(gl,ls\)$',r'\1 v(vin,sw) @supper[i] v(sw,ls) @slower[i] v(gh,sw) v(gl,ls)')
        if a.method!='gear':deck=deck.replace('method=gear',f'method={a.method}')
        if a.max_ns is not None:
            deck,n=re.subn(r'^.tran [^ ]+ 420u 380u [^ ]+ uic',f'.tran {a.max_ns/2:g}n 420u 380u {a.max_ns:g}n uic',deck,flags=re.M);assert n==1
        (out/'trial.cir').write_text(deck)
        if a.prepare_only:return dict(case=source.name,solve='prepared',deck_sha256=hashlib.sha256(deck.encode()).hexdigest())
        with (out/'solve.log').open('wb') as f:rc=subprocess.run([a.spice,'-b','trial.cir'],cwd=out,stdout=f,stderr=subprocess.STDOUT,timeout=1800).returncode
        log=(out/'solve.log').read_bytes();report=dict(case=source.name,high_R_ohm=rh,low_R_ohm=rl,capacitance_axis='maximum' if a.max_caps else 'typical',gate_R_sensitivity_ohm=1.7,solver_rc=rc,deck_sha256=hashlib.sha256(deck.encode()).hexdigest(),solve='incomplete')
        if not rc and not re.search(rb'timestep too small|aborted|^Error:',log,flags=re.M|re.I):
            with (out/'closed.dat').open() as f:
                fields=f.readline();tail=[tuple(map(float,line.split())) for line in f]
            if tail and tail[-1][0]>=419.99e-6:
                cycles=audit(out);lo=lambda i:min(r[i] for r in cycles);hi=lambda i:max(r[i] for r in cycles)
                gates=[x for row in tail for x in row[-2:]]
                with (out/'cycles.csv').open('w') as f:
                    w=csv.writer(f,lineterminator='\n');w.writerow('start_us period_ns high_ns low_ns VIN_min_V TP122_min_V TP122_max_V FB_mVpp BST_min_V peak_winding_A'.split());w.writerows(cycles)
                sample=header(fields)+''.join(','.join(map(str,row))+'\n' for row in tail if row[0]>=417e-6)
                (out/'final-cycles.csv.gz').write_bytes(gzip.compress(sample.encode(),mtime=0))
                hz=len(cycles)/sum(r[1] for r in cycles)*1e9
                passed=hz<=1e6 and lo(2)>50 and hi(2)<=1000 and lo(3)>=200 and lo(5)>=4.9 and hi(6)<=5.1 and lo(7)>=12 and lo(8)>0 and hi(9)<3.7 and max(map(abs,gates))<=10
                report.update(solve='measured',frequency_Hz=hz,min_on_ns=lo(2),max_on_ns=hi(2),min_off_ns=lo(3),min_FB_mVpp=lo(7),min_rail_V=lo(5),max_rail_V=hi(6),min_bootstrap_V=lo(8),min_local_VIN_V=lo(4),peak_abs_winding_A=hi(9),min_device_VGS_V=min(gates),max_device_VGS_V=max(gates),screen_pass=passed)
        (out/'result.json').write_text(json.dumps(report,indent=2)+'\n');return report
    sources=[f.parent for f in sorted(a.cases.glob('*/result.json'))]
    if a.names:sources=[f for f in sources if f.name in a.names]
    if not sources:raise ValueError('no cases selected')
    with ThreadPoolExecutor(a.jobs) as pool:results=list(pool.map(one,sources))
    with (a.out/'windows.csv').open('w') as f:
        w=csv.DictWriter(f,fieldnames=list(dict.fromkeys(k for row in results for k in row)),lineterminator='\n');w.writeheader();w.writerows(results)
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('xml','contract','input','cases','out'):p.add_argument(k,type=Path)
    p.add_argument('--gate-on',type=float,help='extra turn-on ohms with a parallel fast-discharge diode');p.add_argument('--prepare-only',action='store_true');p.add_argument('--observe-loss',action='store_true');p.add_argument('--names',nargs='*');p.add_argument('--method',choices=['gear','trap'],default='gear');p.add_argument('--max-ns',type=float);p.add_argument('--max-caps',action='store_true');p.add_argument('--jobs',type=int,default=3);p.add_argument('--spice',default='ngspice');run(p.parse_args())
