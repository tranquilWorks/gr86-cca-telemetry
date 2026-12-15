from calibrate import Simulation,run
for mode in ['','50ohm','interlock','expired','span','disconnect','rail','invalid','save','stale','retention','residual','ratio','unconfirmed','wrong']:
    fixture=Simulation(mode)
    report={}
    try:run('bad' if mode=='wrong' else fixture.device,fixture,report,mode!='unconfirmed')
    except (ValueError,IOError) as exc:
        assert mode and report['verdict']=='abort',str(exc)
        print('PASS rejected',mode,str(exc))
    else:
        assert not mode and report['ratio']<.006
        print('PASS simulated two-channel calibration, retention and bounds',report['bounds'],report['ratio'])
    assert report['outputs_off']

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
