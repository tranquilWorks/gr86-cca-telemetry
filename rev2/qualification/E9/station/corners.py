"""Replay real C++ raw gate and station commands with modeled gain and ADC errors."""
import csv, ctypes as ct, itertools, subprocess, tempfile
from pathlib import Path
from calibrate import Simulation,run,GAIN,voltage,predict,choose
here=Path(__file__).resolve().parent
src=here.parent/'firmware-source/firmware/rev1/cca_telemetry/src'

class Corner(Simulation):
    def adc(self):
        return round((self.exc*self.gain+self.offset)*4000)/4000
    def command(self,s):
        out=super().command(s)
        if s.startswith('CAL REF ') or s=='CAL RAW':
            if s.startswith('CAL REF '):
                if not sample(self.adc(),float(s.split()[-1]),True):return 'RAW INVALID'
            elif 'EXC' not in self.bounds:
                if not sample(self.adc(),0,False):return 'RAW INVALID'
            else:
                (lo,a),(hi,b)=self.raw['EXC'].values()
                exc=a+(self.adc()-lo)*(b-a)/(hi-lo)
                if not 4.845+self.bounds['EXC']<=exc<=5.25-self.bounds['EXC']:return 'RAW INVALID'
            return out.rsplit(' ',1)[0]+f' {self.adc():.7f}'
        if s.startswith('CAL ADC EXC'):
            self.raw['EXC'][int(s.split()[3])]=(self.adc(),float(s.split()[4]))
            return f'ADC point saved raw={self.adc():.7f}'
        return out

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
        report={}
        run(f.device,f,report,True)
        assert report['outputs_off'] and report['verdict']=='electrical sweep only'
        yield [base,low,high,n,minimum,report['bounds']['EXC'],report['ratio']]

with tempfile.TemporaryDirectory() as tmp:
    lib=Path(tmp)/'gate.so'
    subprocess.run(['c++','-std=c++17','-I',src,'-shared','-fPIC',here/'probe.cpp','-o',lib],check=True)
    sample=ct.CDLL(str(lib)).sample
    sample.argtypes=(ct.c_double,ct.c_double,ct.c_bool)
    results=list(exercise())
    assert len(results)==170
    with (here/'corners.csv').open('w',newline='') as f:
        w=csv.writer(f)
        w.writerow('base_V low_V high_V gate_cases min_span_V adverse_bound_V adverse_ratio'.split())
        w.writerows(results)
    print('PASS 170 reference-first station sweeps, 10880 endpoint pairs, runtime guard unchanged')
