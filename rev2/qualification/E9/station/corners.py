"""Replay real C++ raw gate and station commands with modeled gain and ADC errors."""
import sys, csv, ctypes as ct, itertools, subprocess, tempfile
from pathlib import Path
from calibrate import Simulation,run,GAIN,voltage,predict,choose
here=Path(__file__).resolve().parent
src=here.parent/'firmware-source/firmware/rev1/cca_telemetry/src'

class Corner(Simulation):
    def __init__(self):
        super().__init__()
        lib.reset(True)
        self.gain=GAIN
        self.offset=0
    def reboot(self):
        lib.reset(False)
        return "simulated-cycle"
    def command(self,s,age=1000,supply=5):
        exc=round((self.exc*self.gain+self.offset)*4000)/4000
        raw=lib.command(s.encode(),self.signal*GAIN,exc,age,supply)
        if s!='CAL SHOW':return raw.decode().strip()
        from uart import J201
        class Port:
            timeout=.1
            write_timeout=1
            def reset_input_buffer(self):pass
            def write(self,data):
                assert data==b'CAL SHOW\n'
                self.lines=raw.splitlines(keepends=True)
                return len(data)
            def read_until(self,*args):return self.lines.pop(0)
        link=J201()
        link.port=Port()
        return link.command(s)

def bind(tmp,path):
    sketch=path.read_text()
    def section(a,b):
        i=sketch.index('static '+a)
        return sketch[i:sketch.index('static '+b,i)]
    (tmp/'handlers.inc').write_text(section('bool sharedExcitationHealthy(float refVolts) {','recording::OilInputs')+
        section('void loadOilCalibration() {','void invalidateOilTiming() {'))
    subprocess.run(['c++','-std=c++17','-I',src,'-I',here/'host','-I',tmp,'-shared','-fPIC',
                    here/'probe.cpp',here/'host/commands.cpp','-o',tmp/'gate.so'],check=True)
    dll=ct.CDLL(str(tmp/'gate.so'))
    dll.command.argtypes=(ct.c_char_p,ct.c_double,ct.c_double,ct.c_uint,ct.c_double)
    dll.command.restype=ct.c_char_p
    dll.reset.argtypes=(ct.c_bool,)
    dll.reset.restype=None
    return dll

def exercise():
    for raw,v in [(0,5),(4,5.11),(4,4.89),(float('nan'),5),(4,float('nan'))]:
        assert not sample(raw,v,True)
    for mv in range(4920,5090):
        base=mv/1000
        low,high=[predict(base,.8,4990,1000,*choose(base,voltage(mode))) for mode in ['low','high']]
        minimum=1
        n=0
        for signs in itertools.product([-.001,.001],repeat=4):
            a,b,c,d=signs
            r=4020*(1+b)
            gain=r/(1e6*(1+a)+r)*(1+200000*(1+d)/(1000*(1+c)))
            for offset,scale in itertools.product([-.001,.001],[.999,1.001]):
                x,y=[round((v*gain*scale+offset)*4000)/4000 for v in (low,high)]
                assert sample(x,low,True) and sample(y,high,True) and y-x>=.100002
                minimum=min(minimum,y-x)
                n+=1
        f=Corner()
        f.base=base
        f.gain=4020*.999/(1e6*1.001+4020*.999)*(1+200000*.999/(1000*1.001))
        f.offset=0
        assert not sample(round(low*f.gain*4000)/4000,low,False)
        f.signal=2.5
        f.exc=low
        probe=f'CAL REF {low:.6f}'
        assert f.command('CAL RAW')=='RAW INVALID'
        assert f.command(probe).startswith('REF ')
        assert f.command('CAL RAW')=='RAW INVALID'
        assert f.command(probe,age=25001)=='RAW INVALID'
        assert f.command(probe,supply=4.74)=='RAW INVALID'
        assert f.command('CAL REF 5.101000')=='RAW INVALID'
        assert f.command('CAL ADC EXC 0 5.101000').startswith('Refused:')
        report={}
        run(f.device,f,report,True)
        assert report['outputs_off'] and report['verdict']=='electrical sweep only'
        yield [base,low,high,n,minimum,report['bounds']['EXC'],report['ratio'],report['revision'],report['crc']]

if len(sys.argv)==2:
    # Optional isolated control from the trusted 894fe28 checkout.
    with tempfile.TemporaryDirectory() as tmp:
        lib=bind(Path(tmp),Path(sys.argv[1]))
        failures=0
        for mv in range(4920,5090):
            f=Corner()
            f.signal=2.5
            f.exc=predict(mv/1000,.8,4990,1000,*choose(mv/1000,voltage('low')))
            f.gain=4020*.999/(1e6*1.001+4020*.999)*(1+200000*.999/(1000*1.001))
            failures+=f.command(f'CAL REF {f.exc:.6f}')=='RAW INVALID'
        print('Control sketch CAL REF rejected',failures,'of 170 at one adverse gain corner')
        assert failures==170
with tempfile.TemporaryDirectory() as tmp:
    lib=bind(Path(tmp),src.parent/'cca_telemetry.ino')
    sample=lib.sample
    sample.argtypes=(ct.c_double,ct.c_double,ct.c_bool)
    import json
    from calibrate import persist,canonical,parse_final
    # Stable synthetic challenges for a reproducible host fixture only.
    f=Corner()
    report={}
    run(f.device,f,report,True,'TEST',nonces=iter(f'{i:016X}' for i in range(1,20)))
    # Compare the original compiled acquisition, then save the new format separately.
    previous=json.loads((here.parent/'checks/82e/host-station.json').read_bytes())
    legacy=json.loads(json.dumps(report))
    legacy['version']=4
    for k in ('started_utc','finished_utc'):del legacy[k]
    for row in legacy['readings']:del row['captured_utc']
    assert legacy==previous
    path=here.parent/'checks/019/host-station.json'
    path.write_text(json.dumps(report,indent=2)+'\n')
    for suffix in ('.pre_cycle.uart','.post_cycle.uart'):Path(str(path)+suffix).unlink(missing_ok=True)
    persist(path,report)
    raw=report['post_cycle']
    print('Compiled SHOW',len(raw),len(canonical(raw)),report['pre_sha256'],report['readback_sha256'])
    assert len(raw)==441 and len(canonical(raw))==440
    assert parse_final(raw.replace('\n','\r\n'),f.device)==report['parsed']
    for invalid in (raw[:-1],raw[:-2]+'\n',raw+'extra\n',raw.split('\n',1)[1],raw.replace('  SIG','  EXC'),raw.replace('  EXC','  SIG'),raw.replace('09\n','08\n')):
        try:parse_final(invalid,f.device)
        except ValueError:pass
        else:raise AssertionError(invalid)
    results=list(exercise())
    assert len(results)==170
    with (here/'corners.csv').open('w',newline='') as f:
        w=csv.writer(f)
        w.writerow('base_V low_V high_V gate_cases min_span_V adverse_bound_V adverse_ratio revision crc'.split())
        w.writerows(results)
    print('PASS 170 firmware command sweeps through interlock, save, CRC reload and reboot retest, 10880 endpoint pairs, runtime guard unchanged')

    class Nonlinear(Corner):
        def command(self,s):
            self.offset=-.005 if self.exc<4.94 else 0
            return super().command(s)
    f=Nonlinear()
    f.base=4.92
    report={}
    run(f.device,f,report,True)
    error=max(abs(v) for r in report['residuals'] if r['setting']=='open' for v in r['errors_V'])
    assert .005<error<report['bounds']['EXC']<=.025
    print('PASS injected low-range residual',error,'guarded by',report['bounds']['EXC'])
    class Stuck(Corner):
        def reboot(self):return "no-cycle"
    f=Stuck()
    try:run(f.device,f,{},True)
    except ValueError as e:assert str(e)=='unchanged boot' and f.is_off()
    else:raise AssertionError('stuck reset')
    class Bias(Corner):
        def __init__(self):
            super().__init__()
            self.resetDone=False
            self.idx=0
        def reboot(self):
            self.resetDone=True
            return super().reboot()
        def command(self,s):
            old=self.signal
            if self.resetDone and self.mode=='open' and s=='CAL RAW':
                self.idx+=1
                self.signal += .0004 if self.idx%2 else -.0004
            out=super().command(s)
            self.signal=old
            return out
    f=Bias()
    report={}
    try:run(f.device,f,report,True)
    except ValueError as exc:
        assert str(exc)=='reboot drift' and report['outputs_off']
        assert report['retest']['SIG']==.003433 and report['bounds']['SIG']==.002730
        print('PASS open SIG repeat rejected', report['retest']['SIG'], 'saved',report['bounds']['SIG'])
    else:raise AssertionError('open SIG spread missed')

    class Pair(Corner):
        resetDone=False
        def reboot(self):
            self.resetDone=True
            return super().reboot()
        def command(self,s):
            original=self.signal,self.exc
            if s=='CAL RAW' and self.mode==mode and self.resetDone==post:
                self.signal+=sig
                self.exc+=exc
            try:return super().command(s)
            finally:self.signal,self.exc=original
    for mode,post in itertools.product(('low','minus','plus','high','open'),(False,True)):
        for sig,exc in [(0,0),(.003,0),(-.003,0),(.040,0),(-.040,0),(0,.003),(0,-.003),(.003,.003),(-.003,.003)]:
            f=Pair()
            report={}
            try:run(f.device,f,report,True)
            except ValueError as e:
                assert (sig or exc) and report['verdict']=='abort',e
                if mode=='high' and sig>0 and not post:
                    assert 'SIG' in str(e) and ('ratio' in str(e))==(sig>.030),e
                    print('PASS high EXC rejected',sig,str(e))
            else:
                assert not sig and not exc
                pairs=[r for r in report['readings'] if r['raw_V'][0]!=None]
                assert all(r['ratio_upper']<=.006 for r in pairs)
                assert all(len([r for r in pairs if r['phase']==phase and r['setting']=='high'])==6
                           for phase in ('calibrated','rebooted'))
            assert report['outputs_off'] and f.is_off()
    print('PASS 90 paired controls and signed fault injections before and after reboot')
