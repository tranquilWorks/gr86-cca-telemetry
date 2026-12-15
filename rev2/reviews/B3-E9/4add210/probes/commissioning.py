"""Host-only E9 station probe for trusted 4add210. No actual I/O or calibration.
Run from E9, or provide the E9 directory as the sole argument. Requires g++.
The injected 5 mV offset illustrates a coverage gap and is not an ADC prediction.
"""
import sys
from pathlib import Path
station=(Path(sys.argv[1] if len(sys.argv)>1 else '.')/'station').resolve()
sys.path[:0]=[str(station)]
from uart import J201
__file__ = str(station/'corners.py')
# Reuse the compiled handlers and fixture definitions, omitting the CSV writer.
exec(Path(__file__).read_text().split('if len(sys.argv)==2:')[0])
class Framer:
  timeout=.1
  write_timeout=1
  def __init__(self,f):
    self.f=f
  def reset_input_buffer(self):
    self.lines=[]
  def write(self,s):
    text=s.decode('ascii').rstrip('\n')
    output=Corner.command(self.f,text)
    self.lines=[line.encode('ascii')+b'\n' for line in output.splitlines()]
    return len(s)
  def read_until(self,sep,n):
    return self.lines.pop(0)
class Combined(J201,Corner):
  def __init__(self):
    super().__init__()
    self.port=Framer(self)
with tempfile.TemporaryDirectory() as tmp:
  lib=bind(Path(tmp),src.parent/'cca_telemetry.ino')
  n=0
  for mv in range(4920,5090):
    c=Combined()
    c.base=mv/1000
    c.gain=4020*.999/(1e6*1.001+4020*.999)*(1+200000*.999/(1000*1.001))
    rep={}
    run(c.device,c,rep,True)
    assert rep['outputs_off'] and rep['verdict']=='electrical sweep only'
    if c.base < rep['fits']['EXC'][2] or c.base > rep['fits']['EXC'][3]:n+=1
    if mv in [4920,5020,5089]:
      print('baseline',mv,rep['fits']['EXC'],rep['passive_shunts']['normal'], min(r[4] for r in rep['readings']),max(r[4] for r in rep['readings']),rep['bounds']['EXC'])
  print(n,'of 170 untrimmed voltages are outside the measured excitation interval')
  class Nonlinear(Combined):
    def command(self,s):
      self.offset= -.005 if self.exc <4.94 else 0
      return super().command(s)
  c=Nonlinear()
  c.base=4.920
  rep={}
  run(c.device,c,rep,True)
  c.power_on()
  c.disable_stimulus()
  c.signal=2.5  # simulated signal, both trim relay contacts open
  reply=c.command('CAL RAW')
  a,b,l,h=rep['fits']['EXC']
  measured=l+(float(reply.split()[-1])-a)*(h-l)/(b-a)
  print('Extra untrimmed 5mV offset injected on EXC ADC for excitation <4.94. Station verdict',rep['verdict'],'post-reboot bound',rep['bounds']['EXC'],'actual',measured-c.base)
  class StuckReset(Combined):
    def reboot(self):pass
  c=StuckReset()
  rep={}
  run(c.device,c,rep,True)
  print('Stuck reset simulated with in-RAM C++ commands continuous, adapter accepted',rep['verdict'],'revision',rep['revision'],'CRC',rep['crc'])
  print('Last raw prior / first raw after fake reboot', [r[2] for r in rep['readings']][83:85])
