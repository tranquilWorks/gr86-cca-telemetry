"""External flex pulses and short faults. Same source matrix and topology as E921
limits.py with fitted threshold, clamp leakage and capacitance, wider tolerance.
KCL for interval levels. Diagonalize the passive RC network for each edge.
"""
import csv,sys
from pathlib import Path
from itertools import product
from functools import lru_cache
import numpy as np
root=Path(__file__).resolve().parents[2]
M=root/'E912/checks/inputs/flex-edges.csv'
rows=[r for r in csv.DictReader(open(M)) if r['E6']=='False']
def endpoints(s,old,leak=100,diode=1000):
 a=10000*(1+(.014 if old else .04)*s)
 b=100000*(1+s*.005125)+s*.02
 c=27400*(1-s*.009125)-s*.05
 u=169000*(1-s*.009125)-s*.05 if old else 47000*(1-s*.009125)-s*.05
 d=b if old else 22000*(1+s*.009125)+s*.05
 bias=s*(leak+.01)*1e-9
 clamp=(80 if old else diode)*1e-9 if s==1 else 0.
 reference=(1.26 if s==1 else 1.223)*(1+s*.0125)+s*(.000445 if old else .00065)
 pin=d*(reference+u*bias)/(u+d)+s*(.009+.008+.0024+.6*10**(-54/20))
 return a,b,c,u,d,bias,clamp,pin
@lru_cache(None)
def transition(a,b,c,pf,cd,cp,bias,clamp,w,v):
 g=np.diag([1/w,0.,1/c])+np.diff(np.eye(3),axis=0).T@np.diag([1/a,1/b])@np.diff(np.eye(3),axis=0)
 D=np.linalg.solve(g,[v/w,-clamp,-bias])
 scale=np.sqrt(1e-12*np.array([pf,cd,cp]))
 l,Q=np.linalg.eigh(g/np.outer(scale,scale))
 assert min(l)>0.
 def response(start,t):
  return D+Q@(np.exp(-l*t)*(Q.T@((start-D)*scale)))/scale
 return D,response
def edges(old,cd,diode,cf=100):
 worst=single=0;crosses=0;lo=hi=5.
 for r in rows:
  s=int(r['corner'])
  a,b,c,u,d,bias,clamp,pin=endpoints(s,old,diode=diode)
  rs,vhi,vlo,pf=map(float,(r[k] for k in ('R','Vhi','Vlo','pF')))
  ohm=100 if r['open_drain']=='True' else rs
  q=a,b,c,pf,cd,cf*(1+.054*s)+26,bias,clamp
  H,rise=transition(*q,rs,vhi)
  L,fall=transition(*q,ohm,vlo)
  duty,hz=map(float,(r['duty'],r['Hz']))
  high=rise(L,duty/hz);low=fall(high,(1-duty)/hz);high=rise(low,duty/hz)
  hi=min(hi,H[-1]-pin);lo=min(lo,pin-L[-1])
  if low[-1]>=pin or high[-1]<=pin:continue
  crosses+=1
  def find(fn,start,span,sgn,level):
   assert low[-1]<level<high[-1]
   x,y=0.,span
   for _ in range(34):
    t=(x+y)*.5
    if (fn(start,t)[-1]-level)*sgn>0:y=t
    else:x=t
   return y*1e6
  tH,tL=duty/hz,(1-duty)/hz
  tr=find(rise,low,tH,1,pin);tf=find(fall,high,tL,-1,pin)
  if old:assert max(abs(tr-float(r['rise_us'])),abs(tf-float(r['fall_us'])))<.0001
  single=max(single,abs(tr-tf)+8)
  for band in (.002,.008):
   delta=(find(rise,low,tH,1,pin+band)-tf if s<0 else tr-find(fall,high,tL,-1,pin-band))
   worst=max(worst,abs(delta)+8)
 return (old,cd,diode,cf,crosses,len(rows),hi*1000,lo*1000,single,worst)
def faults():
 for s,vi in product((-1,1),(-36,-19,-16,-5,0,3.3,5,12,16,18,24,28,36)):
  a,b,c,u,d,ib,iz,vm=endpoints(s,False)
  raw=(vi/a-iz-ib*c/(b+c))/(1/a+1/(b+c))
  # 1.25 V forward allowance. 10.2 V at 5 mA plus 8 mV/K x100 K.
  q=max(-1.25,min(11.,raw));x=(q/b-ib)/(1/b+1/c)
  amp=(vi-q)/a
  assert -.3<x<5.5 and abs(amp)<.005
  if vi>0:assert x<3.2
  assert 36**2/(10000*.96)<.75 and 11*36/(10000*.96)<.250
  yield (vi,s,q,x,amp,amp**2*a,.5+x,7-x)
if __name__=='__main__':
 w=csv.writer(sys.stdout,lineterminator='\n')
 if len(sys.argv)>1:
  w.writerow('source_V sign clamp_V pin_V line_A R1211_W low_abs_V high_abs_V'.split()); w.writerows(faults())
 else:
  w.writerow('control pF_clamp nA_clamp pF_filter crossed tested up_mV down_mV err_us hyst_us'.split())
  for v in [(True,6,80),(False,6,200),(False,100,1000),(False,150,2000),(False,150,10000)]:
   y=edges(*v)
   w.writerow([round(x,6)for x in y]);sys.stdout.flush()
   assert y[4]==y[5]==1728 and min(y[6:8])>0 and max(y[8:])<=55.576
