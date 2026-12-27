"""20.1 MHz launch experiment. Both new clock spans are on F.Cu.
R and I are finite drive hypotheses, not guaranteed IBIS or card models.
Times ns, capacitance pF, currents mA. Driver and receiver no diode credit.
"""
from pathlib import Path
import os,sys,subprocess,math,re,tempfile,csv,itertools
from concurrent.futures import ProcessPoolExecutor
V=3.46;T=1000/20.1
def one(t):
 host,series,pkg,front,ro,io,cap,z0,dt=t
 mm=20.06 if host else 16.96
 hi=(2. if host else .625*V)
 lo=(.8 if host else .25*V)
 # Include both pull stubs and package entrances at this length.
 h=T*.45
 deck=f"""E922 clock span
.options method=trap reltol=0.000025 abstol=1e-11 vntol=1e-7
Vref r 0 PULSE(0 {V} 3n {front}n {front}n {h-front}n {T}n)
Bdrv 0 die I=max(-{io}m,min({io}m,(v(r)-v(die))/{ro}))
Cout die 0 3p
Lchip die tx {pkg}n
Rout tx out 0.2
Cp out 0 2.3p
Lstart out rs {pkg*.6+1.0}n
Rseries rs x {series}
Cx x 0 .45p
Rbleed x 0 10k
Tline x 0 y 0 Z0={z0} TD={mm*6.3}p
Rline y end {mm*.0025}
Cend end 0 {1. if host else 1.65}p
Lend end sock {pkg}n
Rend sock input .2
Cin input 0 {cap}p
.tran {dt}p 48n 0 {dt}p
.meas tran peak max v(input)
.meas tran neg min v(input)
.meas tran localmax max v(out)
.meas tran localmin min v(out)
.meas tran rh when v(input)={hi} rise=1
.meas tran rl when v(input)={lo} rise=1
.meas tran fh when v(input)={hi} fall=last
.meas tran fl when v(input)={lo} fall=last
.meas tran sz when v(input)=.30 fall=last
.meas tran extra when v(input)={hi} rise=2
.meas tran recess when v(input)={lo} fall=2
.end
"""
 with tempfile.TemporaryDirectory()as tmp:
  file=Path(tmp)/'send.cir';file.write_text(deck)
  r=subprocess.run([os.environ['NGSPICE'],'-n','-b',file],cwd=tmp,capture_output=True,text=True,timeout=25)
  a={k:float(y) for k,y in re.findall(r'^([a-z]+)\s+=\s+([-+.0-9eE]+)',r.stdout,re.M)}
  if not all(k in a for k in 'neg peak localmax localmin rh rl fh fl sz'.split()):raise ValueError((t,r.stdout[-320:],r.stderr[:64]))
  ns=lambda k:1e9*a[k]
  width=ns('fh')-ns('rh');low=T+ns('rl')-ns('fl')
  return dict(span='host'if host else 'card',ohm=round(series,4),nH=pkg,edge_ns=front,driver=ro,mA=io,pF=cap,z0=z0,ps=dt,
    over=max(a['peak']-V,-a['neg']),output=max(a['localmax']-V,-a['localmin']),slew=max(ns('rh')-ns('rl'),ns('fl')-ns('fh')),
    high=width,low=low,at03=ns('sz')-3-h-front/2,
    rise=ns('rh')-3-front/2,fall=ns('fl')-h-3-front/2,extra=int('extra'in a or 'recess'in a))
def cases():
 for host in [0,1]:
  for resistance in map(float,sys.argv[1:] or [22.]):
   for factor,pkg,cap,z,driver in itertools.product((.967,1.033),(.65,2.5),([3.,7.,12.,16.] if not host else [3.,5.,10.]),(51.,65.,78.),range(4)):
    transition,ro,io=[(1.25,10.,20.),(1.25,10.,25.),(.25,10.,40.),(3.,40.,20.)][driver]
    yield (host,resistance*factor,pkg,transition,ro,io,cap,z,5.)
if __name__=='__main__':
 with ProcessPoolExecutor(max_workers=9)as w:
  tab=None
  for r in w.map(one,cases()):
   if tab is None:
    tab=csv.DictWriter(sys.stdout,r.keys(),lineterminator='\n');tab.writeheader()
   tab.writerow({k:round(z,7)if type(z)==float else z for k,z in r.items()})
