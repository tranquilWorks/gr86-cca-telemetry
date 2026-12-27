"""CMD/DAT0 over the candidate tracks. No credit for rail clipping."""
from clock import *
cells=int(os.environ.get('CELLS','5'))
def span(tag,frm,to,d,z):
 # Distributed RLC pi sections. Delay in ps.
 n=max(1,round(cells*d/85))
 lines=[]
 for j in range(n):
  a=frm if not j else tag+str(j);b=to if j==n-1 else tag+str(j+1)
  k=tag+str(j);L=d*z/n/1000;C=d/z/n/2;R=d/6.3*.0025/n
  lines.extend([f'C{k}a {a} 0 {C}p',f'L{k} {a} m{k} {L}n',f'R{k} m{k} {b} {R}',f'C{k}b {b} 0 {C}p'])
 return '\n'.join(lines)
def bidir(t):
 rx,dat,rs,sec,edge,ro,io,ch,rc,cap,z0=t
 # model the .20/.205mm lines on L1/L6 as their full loaded copper lengths
 # and lump two CMD barrels. Evaluate through TMUX and 10k.
 h,c=(16.11,31.19)if dat else (15.34,27.66)
 hc=2.66 if dat else 1.76
 cc=23.0 if dat else 9.67
 h-=hc;c-=cc
 core=float(os.getenv('VLOGIC','3.46'))
 socket=core-float(os.getenv('DROP','0'))
 top,load=(socket,core) if rx else (core,socket)
 low=.25*load;high=(.75 if rx else .625)*load
 x='card'if rx else 'host'
 y='host'if rx else 'card'
 period=1000/20.1
 via=0 if dat else 2
 deck=f"""E922 one bit turnarounds
.options method=gear maxord=2 reltol=0.00007 abstol=1e-11 vntol=1e-7
Vref r 0 PULSE(0 {top} 3n {edge}n {edge}n {period*.5-edge}n {period}n)
Bdrv 0 {x} I=max(-{io}m,min({io}m,(v(r)-v({x}))/{ro}))
Cdrv host 0 3p
Rchip host die .2
Lchip die tx {sec}n
Cpin tx 0 2.35p
{span('a','tx','ttx',hc*6.3,z0)}
Ltx ttx rtx {0.6*sec}n
Rtx rtx launch {rs+.001}
Cafter launch 0 .25p
{span('h','launch','before',h*6.3,z0)}
Vnear before b 0
Cc b 0 {ch*.5+.25}p
Rsw b c {rc}
Lsw c d {sec}n
Cd d 0 {ch*.5+.25}p
Vprobe d e 0
Rseries e f .001
Lseries f g {.1*sec}n
{span('q','g','vm',c*3.15,z0)}
Lvia vm vo {.01+via*sec*.48}n
Cvia vo 0 {.01+via*.8}p
{span('k','vo','j2',c*3.15,z0)}
Rrx j2 rrx {rs+.001}
Lrx rrx v3 {.6*sec}n
{span('e','v3','v2',cc*6.3,z0)}
Cpad v2 0 1.35p
Vcore vcc 0 {socket}
Rup vcc v2 10k
Lend v2 sock {sec}n
Rend sock card .2
Ccard card 0 {cap}p
.tran 6p 44n 0 6p
.meas tran peak max v({y})
.meas tran neg min v({y})
.meas tran smax max v({x})
.meas tran smin min v({x})
.meas tran nh max i(Vnear)
.meas tran nl min i(Vnear)
.meas tran nr rms i(Vnear)
.meas tran fr rms i(Vprobe)
.meas tran hi max i(Vprobe)
.meas tran lo min i(Vprobe)
.meas tran rh when v({y})={high} rise=1
.meas tran rl when v({y})={low} rise=1
.meas tran fh when v({y})={high} fall=last
.meas tran fl when v({y})={low} fall=last
.meas tran extra when v({y})={high} rise=2
.meas tran recess when v({y})={low} fall=2
.end
"""
 with tempfile.TemporaryDirectory()as tmp:
  f=Path(tmp)/'media.cir';f.write_text(deck)
  try:r=subprocess.run([os.environ['NGSPICE'],'-n','-b',f],cwd=tmp,capture_output=True,text=True,timeout=3)
  except subprocess.TimeoutExpired:
   print('refine',t,file=sys.stderr)
   f.write_text(deck.replace('6p 44n 0 6p','2p 51n 0 2p'))
   r=subprocess.run([os.environ['NGSPICE'],'-n','-b',f],cwd=tmp,capture_output=True,text=True,timeout=15)
  a={k:float(y) for k,y in re.findall(r'^([a-z]+)\s+=\s+([-+.0-9eE]+)',r.stdout,re.M)}
  ns=lambda k:1e9*a[k]-3.-edge/2.-(.5*period if k[0]=='f'else 0)
  return dict(core=core,card=socket,rx=rx,dat=dat,r=rs,mm=cc,nH=sec,edge=edge,driver=ro,mA=io,Con=ch,switch=rc,pF=cap,z0=z0,
    over=max(a['peak']-load,-a['neg']),out=max(a['smax']-top,-a['smin']),current=max(a['hi'],-a['lo'],a['nh'],-a['nl']),rms=max(a['nr'],a['fr']),
    slew=max(ns('rh')-ns('rl'),ns('fl')-ns('fh')),early=min(ns('rl'),ns('fh')),late=max(ns('rh'),ns('fl')),
    extra=int('extra'in a or 'recess'in a))
def tests():
 for rs in map(float,sys.argv[1:] or [0.]):
  for rx,dat,sec,cap,z,driver,sw in itertools.product([0,1],[0,1],[.65,2.5],[3.,12.],[51.,78.],range(4),[0,1]):
   ch,rc=[(3.3,.5),(6.,4.5)][sw]
   transition,ro,io=[(1.25,10.,20.),(1.25,10.,25.),(.25,10.,40.),(3.,40.,20.)][driver]
   yield (rx,dat,rs,sec,transition,ro,io,ch,rc,cap,z)
if __name__=='__main__':
 with ProcessPoolExecutor(max_workers=9)as w:
  tab=None
  for r in w.map(bidir,tests()):
   if tab is None:
    tab=csv.DictWriter(sys.stdout,r.keys(),lineterminator='\n');tab.writeheader()
   tab.writerow({k:round(z,7)if type(z)==float else z for k,z in r.items()})
