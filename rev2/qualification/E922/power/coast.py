"""Discharge and residual bias. Reuse E920 branch challenge states on E922.
Run in a temporary directory. Output rows include deliberately missing or
shorted components and a known-bad leakage case. Times from logic inhibit.
"""
import os,sys,subprocess,tempfile,csv,itertools,math
from pathlib import Path
def variants():
 for n,r,k,on,sd,inj,cp in (
  ('open',1e12,0,0,3.46,13,40),('pulls',4835,0,0,3.46,13,40),
  ('silicon',4835,.25,0,3.46,13,40),('extra',2417,0,0,3.46,13,40),
  ('partial',4835,0,0,1.5,13,40),('empty',1e12,0,0,0,13,40),
  ('stuck',4835,0,4.2,3.46,13,40),('late',4835,0,2.,3.46,13,40),
  ('early',4835,0,.4,3.46,13,40),('driven',50,.25,0,3.46,13,40),
  ('oversize',4835,0,0,3.46,13,59),('injected',4835,0,0,3.46,500,40),
  ('no-bleed',4835,0,0,3.46,13,40),('short-gate',4835,0,0,3.46,13,40),
  ('body',1.,.55,0,3.46,13,40)):
  for h in (0,1):
   yield n,r,k,on,sd,inj,cp,193 if h else 68
def verify():
 lines=['Switched cutoff and retention with explicit E922 bleeders','.options method=gear reltol=.00002 abstol=1e-11']
 rows=[]
 for j,(n,r,k,on,sd,inj,cp,tot) in enumerate(variants()):
  a=89 if tot>70 else 35
  bleed=350 if n not in ('no-bleed','body') else 1e12
  end=1 if n=='short-gate' else 4.2
  lines.extend(f"""
Ca{j} a{j} 0 {a}u IC=3.46
Cl{j} l{j} 0 {tot-a}u IC=3.46
Rl{j} a{j} l{j} .21
Cs{j} s{j} 0 {cp}u IC={sd}
R154x{j} l{j} 0 350
R809x{j} s{j} 0 {bleed}
Vg{j} g{j} 0 PWL(0 0 .295m 0 .2951m 1 {end}m 1 {end+.0001}m 0)
Vsw{j} w{j} 0 PWL(0 {int(on>0)} {on+.00001}m {int(on>0)} {on+.00011}m 0)
Bdump{j} a{j} 0 I=v(g{j})*v(a{j})/4.04
Bpin{j} s{j} l{j} I=max(0,v(s{j})-v(l{j})-{k})/{r}
Bdrv{j} s{j} l{j} I=v(w{j})*(v(s{j})-v(l{j}))/.442
Iext{j} 0 l{j} {inj}u
Isd{j} 0 s{j} 10u
By{j} y{j} 0 V=max(v(a{j}),v(l{j}))
.meas tran lcut{j} FIND v(y{j}) AT=4.2m
.meas tran lr{j} MAX v(y{j}) FROM=4.2m TO=560m
.meas tran pre{j} MAX v(y{j}) FROM=21m TO=560m
.meas tran rearm{j} MAX v(y{j}) FROM=150m TO=560m
.meas tran sr{j} MAX v(s{j}) FROM=140m TO=560m
""".strip().splitlines())
  rows.append(dict(case=n,logic_uF=tot,card_uF=cp,external_uA=inj,bleed_ohms=bleed))
 lines.extend(['.tran 6u 560m 0 6u uic','.end'])
 with tempfile.TemporaryDirectory()as d:
  file=Path(d)/'cuts.cir';file.write_text('\n'.join(lines)+'\n')
  p=subprocess.run([os.environ['NGSPICE'],'-n','-b',file],capture_output=True,timeout=140,text=True,check=True)
  assert 'aborted' not in p.stderr
  vals={a.strip():float(b.split()[0]) for x in p.stdout.splitlines()if x.startswith(('lcut','lr','sr','pre','rearm'))for a,b in[x.split('=',1)]}
  for j,row in enumerate(rows):
   for k in ['lcut','lr','pre','rearm','sr']:row[k+'_V']=vals[k+str(j)]
  return rows
def mr():
 # U152.3. High-Z values are sensitivities around a typical 90 kohm.
 for v in (4.9,5.1):
  r=2200*1.035;rp=45000
  end=(1.25*rp+v*r)/(rp+r)
  d=-math.log((.3*v-end)/(v-end))*r*rp/(rp+r)*145.e-6
  assert end<.3*v and d+.50<7
  print('MR at %.2f V, limit %.3f, final %.4f V, %.2f us to reset'%(v,v*.3,end,d+.5),file=sys.stderr)
 # One input guard, both 38.9 V at TVS and 5.25 V on MR. Excess
 # open-drain discharge demand above the pin's own stray capacitance.
 i=38.9/(22000*.965)+5.25/(2200*.965)
 assert i<.005
 print('external RESET demand mA',round(i*1000,3),file=sys.stderr)
if __name__=='__main__':
 mr()
 a=verify()
 w=csv.DictWriter(sys.stdout,list(a[0]),lineterminator='\n');w.writeheader();w.writerows(a)
