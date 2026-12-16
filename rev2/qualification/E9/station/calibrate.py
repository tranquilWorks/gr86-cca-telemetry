"""E9 guarded ADC calibration. Requires a commissioned fixture adapter for physical use."""
import secrets,time,argparse,datetime as dt,hashlib,importlib,json,math,re,sys
from pathlib import Path
from trim import choose,predict,OPEN
import utc_time as utc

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
    simulated_start=dt.time(7,11)
    def __init__(self,fault=''):
        self.boot=1
        self.fault=fault
        self.base=voltage("normal")
        self.plan={}
        self.device='02:00:00:00:00:09'
        self.raw={'SIG':{},'EXC':{}}
        self.bounds={}
        self.t=0
        self.revision=0
        self.powered=False
        self.off()

    def off(self):
        self.powered=False
        self.disable_stimulus()
    def disable_stimulus(self):
        self.safe=True
        self.mode="open"
        self.signal=0
        self.exc=self.base
    def stimulus_off(self):return self.safe
    def is_off(self):return self.safe and not self.powered
    def guarded(self):return self.powered and self.fault!='guard'
    def power_on(self):self.powered=True
    def metadata(self):
        return dict(ports_unloaded=self.fault!='loaded',hardware_trip=True,watchdog_ms=500,unit=self.device,profile=7,firmware_sha256=IMAGE,high_z=self.fault!='50ohm',
                    current_limit_mA=1,range_V=6,uncertainty_V=.0006,interlock=self.fault!='interlock',
                    instruments={k:dict(serial='SIM-'+k,cal='2026-10-01',due='2026-11-01' if self.fault=='expired' else '2027-10-01')
                                 for k in ['DMM','DAC','relay','supply']})
    def contacts(self):
        return (self.mode!='open' and self.plan[self.mode][0]=='top' or self.fault=='stuck',
                self.mode!='open' and self.plan[self.mode][0]=='bottom')
    def baseline(self):
        self.safe=False
        return self.base
    def configure(self,plan):
        self.plan=plan
    def set(self,sig,mode):
        self.safe=False
        self.mode=mode
        self.signal=sig
        self.exc=predict(self.base,.8,4990,1000,*self.plan[mode])
    def observe(self):
        if self.fault=='disconnect':raise IOError('DMM disconnected')
        return self.signal,5.25 if self.fault=='rail' else self.exc, .045,True
    def reboot(self):
        if self.fault!='noop':self.boot+=1
        self.t=0
        if self.fault=='retention':self.bounds={}
        return 'simulated-cycle'
    def command(self,s):
        require(self.powered,'DUT power absent')
        words=s.split()
        if s.startswith('CAL BOOT '):
            key='stale' if self.fault=='replay' else words[2]
            mac=int.from_bytes(bytes.fromhex(self.device.replace(':','')),'little')
            return f'BOOT {key} {mac:016X} {self.boot:016X}'
        if s=='CAL SHOW':
            ready=len(self.bounds)==2
            result=f'Device base MAC: {self.device}\nOil calibration device binding: matches\nPressure reference: Honeywell nominal0.1/0.9; NOT measured; sensor TEB remains\nRev1 oil model v5: ready={"yes" if ready else "no"} r0=0.1000000 r150=0.9000000 sensor_points=0 revision={self.revision} crc={self.revision:08X}\n'
            for k in self.raw:
                if len(self.raw[k])==2:
                    a,b=self.raw[k].values()
                    result+=f'  {k} points=3 ADC {a[0]:.6f}/{b[0]:.6f}V -> connector {a[1]:.6f}/{b[1]:.6f}V E={self.bounds.get(k,-1):.6f}V verified={"yes" if k in self.bounds else "no"}\n'
            return result
        if s=='CAL RAW' or s.startswith('CAL REF '):
            if self.fault!='stale':self.t+=20000
            if self.fault=='invalid':return 'RAW INVALID'
            err=.018 if self.fault=='residual' and self.signal==1.4 else .0001*math.sin(self.t)
            if self.fault=='ratio' and self.signal==1.4:err=.014
            if self.fault=='ratio' and abs(self.exc-5.054)<.003:err=.014
            gain=.73 if self.fault=='span' else GAIN
            if s.startswith('CAL REF '):return f'REF {self.t+1000} {self.exc*gain:.7f}'
            return f'RAW {self.t} {self.t+1000} {self.signal*GAIN+err:.7f} {self.exc*gain+(err if self.fault=="ratio" and abs(self.exc-5.054)<.003 else 0):.7f}'
        if self.fault=='save':return 'ADC save FAILED'
        k=words[2]
        if words[1]=='ADC':
            self.revision+=1
            raw=GAIN*(self.signal if k=='SIG' else self.exc)
            self.raw[k][int(words[3])]=(raw,float(words[4]))
            self.bounds.pop(k,None)
            return f'ADC point saved raw={raw:.7f}'
        if words[1]=='VERIFY':
            self.revision+=1
            self.bounds[k]=float(words[3])
            return 'ADC measured error bound saved'
        raise ValueError(s)

def canonical(raw):
    # Retain raw in the command log. Only line endings are normalized.
    raw.encode('ascii')
    delimiter='\r\n' if '\r' in raw else '\n'
    require(raw.endswith(delimiter) and '\r' not in raw.replace(delimiter,'') and
            '\n' not in raw.replace(delimiter,''),'CAL SHOW framing')
    return '\n'.join(raw[:-len(delimiter)].split(delimiter))

def parse_final(raw,unit):
    rows=canonical(raw).split('\n')
    require(len(rows)==6 and rows[:3]==['Device base MAC: '+unit,'Oil calibration device binding: matches',
        'Pressure reference: Honeywell nominal0.1/0.9; NOT measured; sensor TEB remains'],'CAL SHOW identity or fields')
    model=re.fullmatch(r'Rev1 oil model v5: ready=yes r0=0\.1000000 r150=0\.9000000 sensor_points=0 revision=(\d+) crc=([0-9A-F]{8})',rows[3])
    require(model and int(model[1])<=0xffffffff,'nominal calibration only')
    parsed=dict(revision=int(model[1]),crc=model[2],unit=unit)
    for k,row in zip(('SIG','EXC'),rows[4:]):
        fit=re.fullmatch(r'  '+k+r' points=3 ADC (\d\.\d{6})/(\d\.\d{6})V -> connector (\d\.\d{6})/(\d\.\d{6})V E=(0\.\d{6})V verified=yes',row)
        require(fit,'invalid '+k+' map')
        parsed[k]=list(map(float,fit.groups()))
    return parsed

def run(dut,fixture,report,connected=False,serial='SIM',*,audit_date=None,nonces=None):
    report.update(version=5,serial=serial,unit=dut,mode='simulated' if fixture.simulated else 'fixture',verdict='abort',commands=[],readings=[])
    deadline=time.monotonic()+180
    started=previous=None
    def sample():
        if not fixture.simulated:
            return utc.now()
        # Only simulations and read-only transcript replay use a fixed date.
        if previous is None:
            return dt.datetime.combine(audit_date or dt.date(2026,12,14),
                                       fixture.simulated_start,dt.timezone.utc)
        return previous+dt.timedelta(milliseconds=10)
    def time_check():
        nonlocal previous
        t=sample()
        if t<previous or t.date()!=started.date() or t-started>dt.timedelta(seconds=180):
            report.update(verdict='abort',clock_fault_utc=utc.stamp(t))
            raise ValueError('UTC rollover, clock reversal or timeout')
        previous=t
        return utc.stamp(t)
    def guard():
        time_check()
        require(time.monotonic()<deadline and fixture.guarded(),'fixture timeout or trip')
    def cmd(s):
        guard()
        report['attempted_command']=s
        answer=fixture.command(s)
        report['commands'].append([s,answer])
        del report['attempted_command']
        guard()
        return answer
    try:
        fixture.off()
        require(fixture.simulated or audit_date is None,'physical clock override')
        started=previous=sample()
        today=started.date()
        report.update(started_utc=utc.stamp(started),date=today.isoformat())
        require(serial.strip() and (fixture.simulated or serial!='SIM'),'unit serial required')
        require(fixture.is_off() and connected,'connection confirmation or unsafe output')
        meta=fixture.metadata()
        report['equipment']=meta
        require(meta['unit']==dut and meta['profile']==7 and meta['firmware_sha256']==IMAGE,'identity')
        require(meta['interlock'] and meta['high_z'] and 0<meta['current_limit_mA']<=2 and
                5.25<=meta['range_V']<=10 and 0<meta['uncertainty_V']<=.003,'fixture limits')
        require(meta.get('ports_unloaded') is True and meta.get('hardware_trip') is True and
                0<meta.get('watchdog_ms',0)<=1000,'unloaded ports, hardware cutoff and watchdog required')
        for k in ['DAC','DMM','relay','supply']:
            m=meta['instruments'][k]
            require(m['serial'] and dt.date.fromisoformat(m['cal'])<=today<dt.date.fromisoformat(m['due']),'instrument date')
        def show():
            answer=canonical(cmd('CAL SHOW'))
            require(answer.splitlines()[0]=='Device base MAC: '+dut and
                    answer.count('Rev1 oil model v5:')==1,'wrong device or model')
            return answer
        require(tuple(fixture.contacts())==(False,False),'contacts closed before power')
        report['open_before_enable']=True
        time_check()
        fixture.power_on()
        guard()
        def contacts(mode):
            branch=OPEN[0] if mode=='open' else report['passive_shunts'][mode][0]
            require(tuple(fixture.contacts())==(branch=='top',branch=='bottom'),'relay feedback')
        used=set()
        def identity():
            token=next(nonces,'') if nonces is not None else secrets.token_hex(8).upper()
            require(re.fullmatch('[A-F0-9]{16}',token) and token not in used,'nonce')
            used.add(token)
            ans=cmd('CAL BOOT '+token)
            m=re.fullmatch(r'BOOT '+token+r' ([0-9A-F]{16}) ([0-9A-F]{16})',ans)
            require(m and int(m[2],16) and int(m[1],16) and
                    int.from_bytes(bytes.fromhex(dut.replace(':','')),'little')==int(m[1],16),'boot proof')
            return m[2]
        original=report['before_boot']=identity()
        contacts('open')
        base=fixture.baseline()
        contacts('open')
        require(4.92<=base<=5.089,'untrimmed DC voltage outside planned range')
        report['baseline_V']=base
        report['passive_shunts']={mode:choose(base,voltage(mode)) for mode in SHUNTS}
        report['passive_shunts']['open']=OPEN
        fixture.configure(report['passive_shunts'])
        initial=show()
        require('sensor_points=0' in initial,'archive measured pressure endpoints before ADC refit')
        def revision(text):
            m=re.search(r' sensor_points=0 revision=(\d+) crc=([0-9A-F]{8})$',text,re.M)
            require(m,'model revision or CRC')
            return int(m[1]),m[2]
        start,_=revision(initial)
        last=None
        def read(k,setting):
            nonlocal last
            guard()
            mode=setting if k=='EXC' else 'normal'
            fixture.disable_stimulus()
            contacts('open')
            guard()
            fixture.set(setting if k=='SIG' else 2.5,mode)
            contacts(mode)
            values=[]
            meters=[]
            for _ in range(3):
                guard()
                sig,exc,amps,stable=fixture.observe()
                captured=time_check()
                contacts(mode)
                meters.append((sig,exc))
                if mode=='open':require(abs(exc-base)<=.001 and abs(sig-2.5)<.025,'open baseline')
                uncertainty=meta['uncertainty_V']
                require(stable and .3<=sig<=4.7 and 4.90+uncertainty<=exc<=5.10-uncertainty and 0<=amps<=.075,'DMM or interlock')
                # Single-use metered reference sample, never enables runtime validity.
                probe=k=='EXC' and not verified
                answer=cmd(f'CAL REF {exc:.6f}' if probe else 'CAL RAW').strip()
                if probe:
                    match=re.fullmatch(r'REF (\d+) ([0-9.]+)',answer)
                    require(match,'invalid reference')
                    t=(None,int(match[1]))
                    known,raw=exc,float(match[2])
                    require(abs(raw/GAIN-known)<=.040,'meter disagreement')
                else:
                    match=re.fullmatch(r'RAW (\d+) (\d+) ([0-9.]+) ([0-9.]+)',answer)
                    require(match,'invalid ADC')
                    t=int(match[1]),int(match[2])
                    known,raw=(sig,float(match[3])) if k=='SIG' else (exc,float(match[4]))
                require(all(x is None or 0<=x<=0xffffffff for x in t),'timestamp range')
                if not probe:
                    require(min((t[0]-t[1])&0xffffffff,(t[1]-t[0])&0xffffffff)<=25000,'pair skew')
                require(last is None or all(x is None or y is None or 0<((x-y)&0xffffffff)<30000000
                                           for x,y in zip(t,last)),'stale ADC')
                last=tuple(x if x is not None or last is None else last[i] for i,x in enumerate(t))
                value=setting if k=='SIG' else base if mode=='open' else voltage(setting)
                require(abs(known-value)<.025 and 0<=raw<=5.25,'stimulus or range')
                if mode=='open' and verified:
                    a,b,c,d=fits['SIG']
                    err=c+(float(match[3])-a)*(d-c)/(b-a)-sig
                    require(abs(err)+2*uncertainty+.001<=bounds['SIG'],'open signal residual')
                    report.setdefault('open_signal',[]).append([t,sig,float(match[3]),err,uncertainty])
                values.append((raw,known))
                report['readings'].append(dict(channel=k,setting=setting,mode=mode,phase=phase,
                    captured_utc=captured,timestamp_us=t,meter_V=[sig,exc],amps=amps,uncertainty_V=uncertainty,
                    raw_V=[None if probe else float(match[3]),raw if probe else float(match[4])]))
            require(all(max(v)-min(v)<=.001 for v in zip(*meters)),'unstable meter')
            return values
        fits={}
        levels={'EXC':LEVELS['EXC'],'SIG':LEVELS['SIG']}
        verified=False
        phase='setup'
        def fit(k,text):
            rows=re.findall(r'^  '+k+r' points=3 ADC ([.0-9]+)/([.0-9]+)V -> connector ([.0-9]+)/([.0-9]+)V E=([-0-9.]+)V verified=(yes|no)$',text,re.M)
            require(len(rows)==1,'unique fit row')
            return tuple(map(float,rows[0][:5])),rows[0][5]
        read('EXC','open')
        for k,points in levels.items():
            for setting in points[::4]:
                values=read(k,setting)
                if setting==points[0]:low=values[-1]
                else:require(values[-1][0]-low[0]>=.1,'insufficient raw span')
        for k,points in levels.items():
            raw_points=[]
            known_points=[]
            for i,setting in enumerate(points[::4]):
                raw,known=read(k,setting)[-1]
                ack=re.fullmatch(r'ADC point saved raw=([.0-9]+)',cmd(f'CAL ADC {k} {i} {known:.6f}').strip())
                require(ack and abs(float(ack[1])-raw)<=.001,'saved sample mismatch')
                require(identity()==original,'unexpected reboot during fit')
                raw_points.append(float(ack[1]))
                known_points.append(round(known,6))
            stored,status=fit(k,show())
            require(status=='no' and all(abs(a-b)<=.000001 for a,b in zip(stored,raw_points+known_points)),
                    'fit differs from sampled or requested points')
            a,b,c,d=stored[:4]
            require(b-a>=.100002 and d>c,'readback span')
            fits[k]=a,b,c,d
        def sweep():
            result={}
            for k,points in levels.items():
                a,b,c,d=fits[k]
                worst=0
                for setting in points+points[::-1]+(['open'] if k=='EXC' else []):
                    errors=[c+(raw-a)*(d-c)/(b-a)-v for raw,v in read(k,setting)]
                    report.setdefault('residuals',[]).append(dict(channel=k,setting=setting,post_cycle=verified,
                        errors_V=errors,spread_V=max(errors)-min(errors),uncertainty_V=meta['uncertainty_V']))
                    worst=max(worst,max(map(abs,errors))+max(errors)-min(errors))
                result[k]=math.ceil((worst+2*meta['uncertainty_V']+.001)*1e6)/1e6
                require(.001<=result[k]<=.025,'residual outside bounds')
            if verified:
                errors=[row[3] for row in report['open_signal']]
                spread=max(errors)-min(errors)
                report['residuals'].append(dict(channel='SIG',setting='open',post_cycle=True,
                    errors_V=errors,spread_V=spread,uncertainty_V=meta['uncertainty_V']))
                bound=max(map(abs,errors))+spread+2*meta['uncertainty_V']+.001
                result['SIG']=max(result['SIG'],math.ceil(bound*1e6)/1e6)
            return result
        def paired(start):
            # Apply frozen bounds. Cross-stimulus observations cannot increase them.
            for i in range(start,len(report['readings']),3):
                group=report['readings'][i:i+3]
                require(len(group)==3,'incomplete group')
                if group[0]['raw_V'][0] is None:continue  # REF only
                scores=[]
                for row in group:
                    actual=[]
                    for k,x in zip(('SIG','EXC'),row['raw_V']):
                        a,b,c,d=fits[k]
                        require(0<=x<=5.25,'pair range')
                        actual.append(c+(x-a)*(d-c)/(b-a))
                    s,e=row['meter_V']
                    u=row['uncertainty_V']
                    require(actual[1]>0,'pair excitation')
                    observed=actual[0]/actual[1]
                    row.update(corrected_V=actual,residual_V=[actual[0]-s,actual[1]-e],
                        ratio_error=observed-s/e,
                        ratio_upper=max(abs(observed-(s+u)/(e-u)),abs(observed-(s-u)/(e+u))))
                    scores.append(row['ratio_upper'])
                # Retain both failure reasons, even if the ratio itself also fails.
                failures=['ratio'] if max(scores)>.006 else []
                for j,k in enumerate(('SIG','EXC')):
                    errors=[r['residual_V'][j] for r in group]
                    upper=max(map(abs,errors))+max(errors)-min(errors)+2*u+.001
                    if upper>bounds[k]+1e-12:failures.append(k)
                require(not failures,'paired residual '+','.join(failures))
        phase='fit check'
        bounds=sweep()
        # Include repeat and post-reboot guard, always round up.
        bounds={k:math.ceil((v+.0005)*1e6)/1e6 for k,v in bounds.items()}
        require(max(bounds.values())<=.025,'residual guard')
        ratio=(bounds['SIG']+.94*bounds['EXC'])/(4.90-bounds['EXC'])
        require(ratio<=.006,'combined ratio')
        report.update(fits=fits,bounds=bounds,ratio=ratio)
        paired(0)
        for k,v in bounds.items():
            require('ADC measured error bound saved' in cmd(f'CAL VERIFY {k} {v:.6f}'),'verify failed')
            require(identity()==original,'unexpected reboot during verification')
        def confirm():
            data=show()
            rev,crc=revision(data)
            require(rev==(start+6)&0xffffffff and 'Oil calibration device binding: matches' in data.splitlines() and
                    'Rev1 oil model v5: ready=yes r0=0.1000000 r150=0.9000000 sensor_points=0 ' in data,
                    'stale revision, model, or binding')
            for k in levels:
                values,status=fit(k,data)
                require(status=='yes' and all(abs(a-b)<.00000051 for a,b in zip(values,(*fits[k],bounds[k]))),
                        'persisted '+k+' points or bound mismatch')
            return rev,crc
        fixture.disable_stimulus()
        require(fixture.stimulus_off(),'stimulus stuck on')
        contacts('open')
        before=confirm()
        verified=True
        phase='calibrated'
        start_pair=len(report['readings'])
        report['calibrated']=sweep()
        paired(start_pair)
        fixture.disable_stimulus()
        contacts('open')
        require(fixture.stimulus_off() and confirm()==before,'pre-cycle retention')
        require(identity()==original,'unexpected reset')
        report['pre_cycle']=report['commands'][-2][1]
        report['parsed']=parse_final(report['pre_cycle'],dut)
        report['pre_sha256']=hashlib.sha256(report['pre_cycle'].encode()).hexdigest()
        guard()
        trace=fixture.reboot()
        contacts('open')
        after=identity()
        require(after!=original,'unchanged boot')
        require(isinstance(trace,str) and trace.strip(),'power trace')
        require(fixture.metadata()==meta,'changed DUT or profile')
        report.update(after_boot=after,power_trace=trace)
        last=None
        require(fixture.stimulus_off() and confirm()==before and canonical(report['commands'][-1][1])==canonical(report['pre_cycle']),'reboot retention')
        report['post_cycle']=report['commands'][-1][1]
        require(parse_final(report['post_cycle'],dut)==report['parsed'],'readback changed')
        report.update(revision=before[0],crc=before[1])
        phase='rebooted'
        start_pair=len(report['readings'])
        report['retest']=sweep()
        require(all(report['retest'][k]<=v for k,v in bounds.items()),'reboot drift')
        paired(start_pair)
        report['readback_sha256']=hashlib.sha256(report['post_cycle'].encode()).hexdigest()
        require(identity()==after and confirm()==before,'post-cycle identity or calibration drift')
        require(parse_final(report['commands'][-1][1],dut)==report['parsed'],'final readback drift')
        report['verdict']='electrical sweep only'
    finally:
        fixture.off()
        report['open_after_shutdown']=tuple(fixture.contacts())==(False,False)
        report['outputs_off']=fixture.is_off() and report['open_after_shutdown']
        if started is not None:
            # Preserve both dates even on a failed run. Shutdown always comes first.
            stopped=sample()
            report['finished_utc']=utc.stamp(stopped)
            if (stopped<previous or stopped.date()!=today or stopped-started>dt.timedelta(seconds=180)
                    or time.monotonic()>=deadline):
                report['verdict']='abort'
                require(report['outputs_off'],'shutdown failed')
                raise ValueError('UTC rollover, clock reversal or timeout')
        if not report['outputs_off']:report['verdict']='abort'
        require(report['outputs_off'],'shutdown failed')

def audit(record,date):
    """Run the exact acceptance arithmetic against a read-only transcript."""
    require(record['version']==5 and record['mode']=='fixture' and record['date']==date.isoformat(),
            'station version, mode or UTC date')
    start=utc.observed(record['started_utc'])
    finish=utc.observed(record['finished_utc'])
    require(start.date()==date==finish.date() and start<=finish<=start+dt.timedelta(seconds=180),
            'station UTC span')
    previous=start
    for r in record['readings']:
        observed=utc.observed(r['captured_utc'])
        require(previous<=observed<=finish,'station UTC reading order')
        previous=observed
    commands=iter(record['commands'])
    observations=iter(record['readings'])
    class Transcript(Simulation):
        def command(self,s):
            item=next(commands,None)
            require(item and len(item)==2 and item[0]==s,'missing or out-of-order command')
            return item[1]
        def metadata(self):return record['equipment']
        def observe(self):
            r=next(observations,None)
            require(r,'missing observation')
            return *r['meter_V'],r['amps'],True
        def baseline(self):return record['baseline_V']
        def reboot(self):return record['power_trace']
    expected={}
    tokens=(s[9:] for s,_ in record['commands'] if s.startswith('CAL BOOT '))
    run(record['unit'],Transcript(),expected,True,record['serial'],audit_date=date,nonces=tokens)
    # Clock values are observations, validated above. Recompute every
    # electrical, identity and instrument result for the original UTC date.
    expected.update(mode='fixture',started_utc=record['started_utc'],finished_utc=record['finished_utc'])
    for dst,src in zip(expected['readings'],record['readings'],strict=True):
        dst['captured_utc']=src['captured_utc']
    require(json.loads(json.dumps(expected,allow_nan=False))==record,'station replay or evidence mismatch')

def persist(path,report):
    for key in ('pre_cycle','post_cycle'):
        if key in report:
            with Path(str(path)+'.'+key+'.uart').open('xb') as f:f.write(report[key].encode('ascii'))

if __name__=='__main__':
    p=argparse.ArgumentParser(description='Station v5. One UTC acquisition day, abort and retain the run on rollover.')
    p.add_argument('report',type=Path)
    p.add_argument('--adapter',help='commissioned Python module providing open_fixture()')
    p.add_argument('--unit',default='02:00:00:00:00:09')
    p.add_argument('--serial',default='SIM')
    p.add_argument('--confirmed',action='store_true')
    args=p.parse_args()
    report={}
    with args.report.open('x') as f:
        try:
            fixture=importlib.import_module(args.adapter).open_fixture() if args.adapter else Simulation()
            run(args.unit,fixture,report,args.confirmed,args.serial)
        except Exception as exc:
            report.update(verdict='abort',error=str(exc))
            raise
        finally:
            json.dump(report,f,indent=2,allow_nan=False)
            persist(args.report,report)
