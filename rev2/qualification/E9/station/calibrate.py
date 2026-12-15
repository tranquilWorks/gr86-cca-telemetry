"""E9 guarded ADC calibration. Requires a commissioned fixture adapter for physical use."""
import argparse,datetime as dt,hashlib,importlib,json,math,re,sys
from pathlib import Path
from trim import choose,predict

HERE=Path(__file__).resolve().parent
IMAGE=hashlib.sha256((HERE.parent/'checks/images/cca_telemetry.ino.bin').read_bytes()).hexdigest()
GAIN=.8047847652
LEVELS={'SIG':[.4,1.4,2.5,3.6,4.6],'EXC':['low','minus','normal','plus','high']}
SHUNTS={'low':(300000,0),'minus':(619000,0),'normal':(0,0),'plus':(0,121000),'high':(0,60400)}

def require(ok,why):
    if not ok:raise ValueError(why)

def voltage(level):
    rt,rb=SHUNTS[level]
    a=4990/(1+4990/rt) if rt else 4990
    b=1000/(1+1000/rb) if rb else 1000
    return .8*(1+(a+360)/(b+14.3))

class Simulation:
    simulated=True
    def __init__(self,fault=''):
        self.fault=fault
        self.base=voltage("normal")
        self.plan={}
        self.device='02:00:00:00:00:09'
        self.raw={'SIG':{},'EXC':{}}
        self.bounds={}
        self.t=0
        self.off()

    def off(self):
        self.safe=True
        self.signal=0
        self.exc=self.base
    def is_off(self):return self.safe
    def metadata(self):
        return dict(unit=self.device,profile=7,firmware_sha256=IMAGE,high_z=self.fault!='50ohm',
                    current_limit_mA=1,range_V=6,uncertainty_V=.0006,interlock=self.fault!='interlock',
                    instruments={k:dict(serial='SIM-'+k,cal='2026-10-01',due='2026-11-01' if self.fault=='expired' else '2027-10-01')
                                 for k in ['DMM','DAC','relay','supply']})
    def baseline(self):
        self.safe=False
        return self.base
    def configure(self,plan):
        self.plan=plan
    def set(self,sig,mode):
        self.safe=False
        self.signal=sig
        self.exc=predict(self.base,.8,4990,1000,*self.plan[mode])
    def observe(self):
        if self.fault=='disconnect':raise IOError('DMM disconnected')
        return self.signal,5.25 if self.fault=='rail' else self.exc, .045,True
    def reboot(self):
        if self.fault=='retention':self.bounds={}
    def command(self,s):
        words=s.split()
        if s=='CAL SHOW':
            ready=len(self.bounds)==2
            result=f'Device base MAC: {self.device}\nRev1 oil model v5: ready={"yes" if ready else "no"} r0=0.1000000 r150=0.9000000 sensor_points=0\n'
            for k in self.raw:
                if len(self.raw[k])==2:
                    a,b=self.raw[k].values()
                    result+=f'  {k} points=3 ADC {a[0]:.6f}/{b[0]:.6f}V -> connector {a[1]:.6f}/{b[1]:.6f}V E={self.bounds.get(k,-1):.6f}V verified={"yes" if k in self.bounds else "no"}\n'
            return result
        if s=='CAL RAW':
            if self.fault!='stale':self.t+=20000
            if self.fault=='invalid':return 'RAW INVALID'
            err=.018 if self.fault=='residual' and self.signal==1.4 else .0001*math.sin(self.t)
            if self.fault=='ratio' and self.signal==1.4:err=.014
            if self.fault=='ratio' and abs(self.exc-5.054)<.003:err=.014
            gain=.73 if self.fault=='span' else GAIN
            return f'RAW {self.t} {self.t+1000} {self.signal*GAIN+err:.7f} {self.exc*gain+(err if self.fault=="ratio" and abs(self.exc-5.054)<.003 else 0):.7f}'
        if self.fault=='save':return 'ADC save FAILED'
        k=words[2]
        if words[1]=='ADC':
            self.raw[k][int(words[3])]=(GAIN*float(words[4]),float(words[4]))
            self.bounds.pop(k,None)
            return 'ADC point saved'
        if words[1]=='VERIFY':
            self.bounds[k]=float(words[3])
            return 'ADC measured error bound saved'
        raise ValueError(s)

def run(dut,fixture,report,connected=False):
    report.update(version=1,unit=dut,mode='simulated' if fixture.simulated else 'fixture',verdict='abort',commands=[],readings=[])
    def cmd(s):
        answer=fixture.command(s)
        report['commands'].append([s,answer])
        return answer
    try:
        fixture.off()
        require(fixture.is_off() and connected,'connection confirmation or unsafe output')
        meta=fixture.metadata()
        report['equipment']=meta
        require(meta['unit']==dut and meta['profile']==7 and meta['firmware_sha256']==IMAGE,'identity')
        require(meta['interlock'] and meta['high_z'] and 0<meta['current_limit_mA']<=2 and
                5.25<=meta['range_V']<=10 and 0<meta['uncertainty_V']<=.003,'fixture limits')
        today=dt.date(2026,12,14) if fixture.simulated else dt.date.today()
        for k in ['DAC','DMM','relay','supply']:
            m=meta['instruments'][k]
            require(m['serial'] and dt.date.fromisoformat(m['cal'])<=today<dt.date.fromisoformat(m['due']),'instrument date')
        def show():
            answer=cmd('CAL SHOW')
            require('Device base MAC: '+dut in answer and 'oil model v5:' in answer,'wrong device or model')
            return answer
        base=fixture.baseline()
        require(4.92<=base<=5.089,'untrimmed DC voltage outside planned range')
        report['baseline_V']=base
        report['passive_shunts']={mode:choose(base,voltage(mode)) for mode in SHUNTS}
        fixture.configure(report['passive_shunts'])
        initial=show()
        require('sensor_points=0' in initial,'archive measured pressure endpoints before ADC refit')
        last=None
        def read(k,setting):
            nonlocal last
            fixture.set(setting if k=='SIG' else 2.5,setting if k=='EXC' else 'normal')
            values=[]
            for _ in range(3):
                sig,exc,amps,stable=fixture.observe()
                require(stable and .3<=sig<=4.7 and 4.90<=exc<=5.10 and 0<=amps<=.075,'DMM or interlock')
                answer=cmd('CAL RAW').strip()
                match=re.fullmatch(r'RAW (\d+) (\d+) ([0-9.]+) ([0-9.]+)',answer)
                require(match,'invalid ADC')
                t=int(match[1]),int(match[2])
                require(last is None or all(0<((x-y)&0xffffffff)<30000000 for x,y in zip(t,last)),'stale ADC')
                last=t
                known,raw=(sig,float(match[3])) if k=='SIG' else (exc,float(match[4]))
                value=setting if k=='SIG' else voltage(setting)
                require(abs(known-value)<.025 and 0<=raw<=5.25,'stimulus or range')
                values.append((raw,known))
                report['readings'].append([k,setting,t,sig,exc,amps,raw])
            require(max(x[1] for x in values)-min(x[1] for x in values)<=.001,'unstable meter')
            return values
        fits={}
        for k,points in LEVELS.items():
            for setting in points[::4]:
                values=read(k,setting)
                if setting==points[0]:low=values[-1]
                else:require(values[-1][0]-low[0]>=.1,'insufficient raw span')
        for k,points in LEVELS.items():
            for i,setting in enumerate(points[::4]):
                _,known=read(k,setting)[-1]
                require('ADC point saved' in cmd(f'CAL ADC {k} {i} {known:.6f}'),'save failed')
            m=re.search(k+r' points=3 ADC ([.0-9]+)/([.0-9]+)V -> connector ([.0-9]+)/([.0-9]+)V',show())
            require(m,'fit readback')
            a,b,c,d=map(float,m.groups())
            require(b-a>=.100002 and d>c,'readback span')
            fits[k]=a,b,c,d
        def sweep():
            result={}
            for k,points in LEVELS.items():
                a,b,c,d=fits[k]
                worst=0
                for setting in points+points[::-1]:
                    errors=[c+(raw-a)*(d-c)/(b-a)-v for raw,v in read(k,setting)]
                    worst=max(worst,max(map(abs,errors))+max(errors)-min(errors))
                result[k]=math.ceil((worst+2*meta['uncertainty_V']+.001)*1e6)/1e6
                require(.001<=result[k]<=.025,'residual outside bounds')
            return result
        bounds=sweep()
        # Include repeat and post-reboot guard, always round up.
        bounds={k:math.ceil((v+.0005)*1e6)/1e6 for k,v in bounds.items()}
        require(max(bounds.values())<=.025,'residual guard')
        ratio=(bounds['SIG']+.94*bounds['EXC'])/(4.90-bounds['EXC'])
        require(ratio<=.006,'combined ratio')
        report.update(fits=fits,bounds=bounds,ratio=ratio)
        for k,v in bounds.items():
            require('ADC measured error bound saved' in cmd(f'CAL VERIFY {k} {v:.6f}'),'verify failed')
        fixture.off()
        require(fixture.is_off(),'output stuck on')
        before=show()
        fixture.reboot()
        last=None
        after=show()
        require(before==after and 'ready=yes' in after and after.count('verified=yes')==2,'retention')
        report['retest']=sweep()
        require(all(report['retest'][k]<=v for k,v in bounds.items()),'reboot drift')
        report['verdict']='electrical sweep only'
    finally:
        fixture.off()
        report['outputs_off']=fixture.is_off()
        require(report['outputs_off'],'shutdown failed')

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('report',type=Path)
    p.add_argument('--adapter',help='commissioned Python module providing open_fixture()')
    p.add_argument('--unit',default='02:00:00:00:00:09')
    p.add_argument('--confirmed',action='store_true')
    args=p.parse_args()
    report={}
    with args.report.open('x') as f:
        try:
            fixture=importlib.import_module(args.adapter).open_fixture() if args.adapter else Simulation()
            run(args.unit,fixture,report,args.confirmed)
        except Exception as exc:
            report.update(verdict='abort',error=str(exc))
            raise
        finally:json.dump(report,f,indent=2,allow_nan=False)
