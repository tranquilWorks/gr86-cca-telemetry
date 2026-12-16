from calibrate import Simulation,run
for mode in ['','50ohm','interlock','expired','span','disconnect','rail','invalid','save','stale','retention','residual','ratio','unconfirmed','wrong','stuck','noop','replay']:
    fixture=Simulation(mode)
    report={}
    try:run('bad' if mode=='wrong' else fixture.device,fixture,report,mode!='unconfirmed')
    except (ValueError,IOError) as exc:
        assert mode and report['verdict']=='abort',str(exc)
        print('PASS rejected',mode,str(exc))
    else:
        assert not mode and report['ratio']<.006
        print('PASS simulated two-channel calibration, retention and bounds',report['bounds'],report['ratio'])
    assert report['outputs_off']==(mode!='stuck') and fixture.is_off()

for v in [4.92,5.089]:
    fixture=Simulation()
    fixture.base=v
    report={}
    run(fixture.device,fixture,report,True)
    assert report['outputs_off'] and report['ratio']<=.006
    print('PASS adaptive trim',v,report['passive_shunts']['low'],report['passive_shunts']['high'])
from uart import J201
class Port:
    timeout=.1
    write_timeout=1
    def reset_input_buffer(self):pass
    def write(self,x):
        self.cmd=x
        return len(x)
    def read_until(self,*args):return self.lines.pop(0)+b'\r\n'
unit=J201()
unit.port=Port()
unit.port.lines=[b'unrelated',b'RAW 1234 1200 0.32 4.02']
assert unit.command('CAL RAW').startswith('RAW 1234') and unit.port.cmd==b'CAL RAW\n'
for bad in ['CAL 0','RESETCFG','CAL ADC SIG 0 0.500000\nSAVE']:
    try:unit.command(bad)
    except ValueError:pass
    else:raise AssertionError(bad)
unit.port.lines=[b'Refused: ADC stale']
try:unit.command('CAL ADC EXC 1 5.089000')
except IOError:pass
else:raise AssertionError('ignored refusal')
print('PASS J201 allowlist, framing and refusal')

class Changed(Simulation):
    def command(self,s):
        answer=super().command(s)
        if s.startswith('CAL VERIFY '):
            if self.fault=='bounds':self.bounds[s.split()[2]]=.001
            if self.fault=='point':self.raw['EXC'][0]=(3.999,4.955)
            if self.fault=='revision':self.revision-=1
            if self.fault=='binding':self.device='wrong'
        return answer
    def reboot(self):
        trace=super().reboot()
        if self.fault=='reboot':self.raw['SIG'][1]=(3.999,4.6)
        return trace
for fault in ('loaded','guard','bounds','point','revision','binding','reboot'):
    adapter=Changed(fault)
    try:run(adapter.device,adapter,{},True)
    except ValueError:assert adapter.is_off()
    else:raise AssertionError(fault)
print('PASS guarded shutdown and substituted bounds, stale revision, identity and point failures')
unit.port.lines=[b'REF 32000 3.9675000']
assert unit.command('CAL REF 4.950000')=='REF 32000 3.9675000'
unit.port.lines=[b'RAW 12000 13000 2.0000000 3.9675000']
try:unit.command('CAL REF 4.950000')
except IOError:pass
else:raise AssertionError('mixed REF and RAW')
print('PASS independent metered reference framing and rejection of legacy mixed response')

class Interrupted(Simulation):
    def command(self,s):
        answer=super().command(s)
        if s.startswith('CAL ADC') and self.revision==2:
            if self.fault=='lost':raise IOError('lost ACK')
            self.boot+=1
        return answer
for fault in ('lost','mid-reset'):
    adapter=Interrupted(fault)
    report={}
    try:run(adapter.device,adapter,report,True)
    except (IOError,ValueError):assert adapter.is_off() and adapter.revision==2 and report['verdict']=='abort'
    else:raise AssertionError(fault)
print('PASS intermediate reset and lost acknowledgment quarantined')

class Interlock(Simulation):
    enabled=False
    count=0
    def power_on(self):
        self.enabled=True
        super().power_on()
    def contacts(self):
        if not self.powered and self.fault==('end' if self.enabled else 'begin'):
            return True,False
        return super().contacts()
    def observe(self):
        sig,exc,i,stable=super().observe()
        self.count+=1
        if self.fault=='sig' and self.count==2:sig+=.0011
        if self.fault=='exc' and self.signal==.4 and self.count%3==1:exc+=.0011
        return sig,exc,i,stable
for fault in ('sig','exc','begin','end'):
    fixture=Interlock(fault)
    report={}
    try:run(fixture.device,fixture,report,True)
    except ValueError as e:
        assert fixture.is_off() and report['verdict']=='abort'
        if fault in ('sig','exc'):assert str(e)=='unstable meter',e
        if fault=='begin':assert not fixture.enabled
        if fault=='end':assert not report['outputs_off']
    else:raise AssertionError(fault)
print('PASS both meter spreads and open contacts before and after power')

class StaleChannel(Simulation):
    def command(self,s):
        answer=super().command(s)
        if self.boot>1 and self.mode=='high' and s=='CAL RAW':
            fields=answer.split()
            i=2 if self.fault=='exc' else 1
            fields[i]=str(int(fields[i])+(30000 if self.fault=='skew' else -20000))
            return ' '.join(fields)
        return answer
for mode in ('sig','exc','skew'):
    adapter=StaleChannel(mode)
    report={}
    try:run(adapter.device,adapter,report,True)
    except ValueError as exc:assert str(exc) in ('stale ADC','pair skew') and report['outputs_off']
    else:raise AssertionError(mode)
print('PASS rebooted stale individual channels and excessive pair skew fail closed')
