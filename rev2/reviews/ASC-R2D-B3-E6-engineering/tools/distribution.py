"""Isolated longitudinal drops at 100 C. All sweeps are design sensitivities."""
import sys
sys.argv=['branch','E6']
from branch import *
from itertools import product
for k,v in zip('R153 R133 R134 R135 R132 R125 R126 C206 R168 C1211 R1211 R1212 R1213'.split(),'10mR 180k 10k 1.5M 2.2k 10k 10k 680u 1k 100p 10k 100k 27.4k'.split()):
 assert fp[k]['value'].split()[0]==v and not fp[k]['dnp'],k
pre=measure('L151.2','R153.1')[4]+10
table=[]
for a,b,common in ([('R153.2',u+'.'+p,pre)for u,p in nets['+3V3'] if u.startswith('U')]+[('U801.6','J801.4',0)]+[('R507.2','J70%d.1'%i,0)for i in range(1,5)]):
 n,_,_,_,d,_,count,*_=measure(a,b)
 table.append([n,a,b,d,count,common,*[round((d+common)*i,5)for i in [.075,.1,.25,.5]]])
wr('distribution','net start end path_mohm vias added_feed_mohm mV_75mA mV_100mA mV_250mA mV_500mA',sorted(table))
# Leakage and thresholds are independent perturbations, no device guarantees.
out=[]
for delta,bias,vol in product([-.005,0,.005],[-10e-9,0,10e-9],[.02,.2]):
 rs=[];fs=[]
 for a,b,c,d,e in product([-1,1],repeat=5):
  hi=180000*(1+a*.001);lo=10000*(1+b*.001);fb=1.5e6*(1+c*.01)
  up=2200*(1+d*.001);en=20000*(1+e*.001)
  G=1/hi+1/lo+1/fb
  rs.append(hi*((.4055+delta)*G+bias-vol/fb))
  v=.4+delta; H=1/up+1/fb+1/en
  fs.append((v*G+bias-v/(fb*fb*H))/(1/hi+1/(up*fb*H)))
 out.append([delta,bias*1e9,vol,*map(lambda x:round(x,7),[min(rs),max(rs),min(fs),max(fs),min(r-f for r,f in zip(rs,fs))])])
wr('monitor','sense_shift_V bias_nA VOL_V min_rise_V max_rise_V min_fall_V max_fall_V min_hysteresis_V',out)
out=[]
for c,r,leak in product([544,680,816],[990,1000,1010],[0,50,250,500]):
 tau=c*r*1e-6
 eq=leak*r/1e6
 out.append([c,r,leak,round(tau,6),eq,*[round(tau*math.log((3.3-eq)/(v-eq)),6)if v>eq else 'never' for v in [1,.5,.3,.1]]])
wr('bleed','C_uF R_ohm injected_uA tau_s asymptote_V to1_s to0p5_s to0p3_s to0p1_s',out)
# Two capacitors, ideal finite source, no clamp conduction. Solve periodic state,
# then locate each crossing with bisection on the continuous-time solution.
out=[]
for (rb,top),amp,rs,pf,hz,duty,corner in product([(27400,100000),(33200,100000),(27400,169000)],[3.3,5],[100,1000,4700,10000],[100,500,2000],[50,150],[.1,.5,.9],[-1,1]):
 spread=.004125 if top==169000 else .001
 a=110000*(1+spread*corner);b=rb*(1-spread*corner);c=pf*1e-12;d=100e-12
 M=np.array([[(-1/rs-1/a)/c,1/(a*c)],[1/(a*d),(-1/a-1/b)/d]])
 lam,VV=np.linalg.eig(M); W=np.linalg.inv(VV)
 H=duty/hz;L=(1-duty)/hz
 hi=W@np.array([amp*(a+b)/(rs+a+b),amp*b/(rs+a+b)])
 high=hi*(1-np.exp(lam*H))/(1-np.exp(lam*(H+L)))
 low=high*np.exp(lam*L)
 threshold=1.26*1.001/2+.017 if corner==1 else 1.223*.999/2-.017
 if top==169000:
  threshold=(1.26 if corner>0 else 1.223)*1e5*(1+corner*spread)/(top*(1-corner*spread)+1e5*(1+corner*spread))+.017*corner
 def cross(start,end,span,rise):
  lo=0;up=span
  for _ in range(42):
   t=(up+lo)/2
   if (VV[1]@(end+(start-end)*np.exp(lam*t))>threshold)==rise:up=t
   else:lo=t
  return (lo+up)/2
 ok=VV[1]@low<threshold<VV[1]@high
 times=['','','']
 if ok:
  tr=cross(low,hi,H,True);tf=cross(high,np.zeros(2),L,False)
  times=[round(x*1e6,5)for x in [tr,tf,tf-tr]]
 out.append([top,rb,amp,rs,pf,hz,duty,corner,round(VV[1]@high,7),round(threshold,7),ok,*times])
wr('frequency-edges','R1214_ohm R1213_ohm amplitude_V source_ohm cable_pF Hz duty corner peak_V threshold_V crosses rise_us fall_us width_error_us',out)
