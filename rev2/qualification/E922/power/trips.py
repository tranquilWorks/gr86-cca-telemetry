from pathlib import Path
from itertools import product
import os
f=Path(__file__).resolve()
g=f.parents[2] if f.parents[1].name=='E922' else Path(os.environ['B']).parent
p=(g/'E912/tools/protection.py').read_text()
exec(p[p.index('def ladder('):p.index('def display(')])
def trips(r,err=.0052,bias=0,ef=False):
 return list(ladder((r[0],err),(r[1],err),(r[2],err,0,0),(.00010 if ef else .00001)+bias*1e-6,
      (1.175,1.225,1.08,1.125,1.17,1.225,1.085,1.125) if ef else (.5125,.5395,.4925,.5075,.4925,.5075,.4605,.4875)))
def mn(t,k):return min(x[k+'_low'] for x in t)
def mx(t,k):return max(x[k+'_high']for x in t)
def ov_limits(values,extra,err=.0052,board=50):
 # kOhm, mA. See E912 ladder() above. Add a one-way OV sink in nA to
 # BOTH equations. Keep independent signed error on the two input nodes.
 out=[]
 for a,b,c,d,e,f in product((-1,1),repeat=6):
  x,y,z=[r*(1+err*j) for r,j in zip(values,(a,b,c))]
  i=d*(board+10)*1e-6
  j=(e*(board+10)+(extra if f==1 else 0))*1e-6
  def u(v):return v*(1+x/(y+z))+x*(i+j*z/(y+z))
  def o(v):return v*(1+(x+y)/z)+i*x+j*(x+y)
  out.append(dict(uv_up_low=u(.5125),uv_up_high=u(.5395),uv_down_low=u(.4925),uv_down_high=u(.5075),
                  ov_up_low=o(.4925),ov_up_high=o(.5075),ov_down_low=o(.4605),ov_down_high=o(.4875)))
 return out

def screen(ladder=(576,15.,16.9),series=1.5,amps=.9,tol=.0052,leak=50,fx=1,zener=120):
 d=ov_limits(ladder,zener,tol,leak); u=trips([137,16.9,10],tol,leak,True)
 # 2x hot copper sensitivity, cable, F1101, S5J, Q1103.
 pre=1.15+.1*1.8+fx*(.038*1.8+.006*amps)+.12*amps
 fet=(.24+fx*.035)*amps
 post=fet+amps*(.20+.25+fx*.047+series*1.025)
 return [pre+max(mx(d,'uv_up')+.005,mx(u,'uv_up')+.055+fet,7+post+.055),
   mn(d,'uv_down')-.055-post,
   mn(d,'uv_up')-mx(u,'uv_up')-.055-fet,
   mn(d,'uv_down')-mx(u,'uv_down')-.055-fet,
   mn(u,'ov_up')-mx(d,'ov_up')-.055,
   min(mn(d,'ov_down')-.005,mn(u,'ov_down')-.050)-16]
if __name__=='__main__':
 for ref,r in [('U101',(549,18.,14.7)),('U1103',(576,15.,16.9))]:
  t=ov_limits(r,120)
  print(ref, 'rectified UV up/down and OV up/down, V')
  for k in ['uv_up','uv_down','ov_up','ov_down']:
   print(k,round(mn(t,k),5),round(mx(t,k),5))
   assert abs(mx(ov_limits(r,0),k)-mx(trips(r,.0052,50),k))<1e-10
  a,b,c=r
  # Hard short from OV to ground. With no OV detection the UV comparator
  # can still assert from the much steeper two-resistor ratio.
  def short(v,sign):
   x=a*(1+sign*.0052)
   return v*(1+x/(b*(1-sign*.0052)))+sign*x*60e-6
  print('OV short UV pickup V',short(.5125,-1),short(.5395,1))
  # At 200 V rectified, how much conduction is necessary at the target?
  # 60 nA injected at each input. Ignore capacitive filtering.
  p=(a+b)*.9948
  limit=4.7
  need=((200-limit)/p+2*60e-6-limit/(c*1.0052))*1e3
  rc=1/(1/((a+b)*1.0052)+1/(c*1.0052))*154*1e-3
  print('required uA at 4.7 V, 200 V source',need,'RC us',rc)
  assert need<60
  # Off, neglect positive rectifier drop. Count both IC pins at independent
  # shutdown maxima and both signed bias currents as sinks. Excludes other
  # device / PCB leakage and off-state backfeed.
  for v in (12,16):
   parked=35+v*1000/(sum(r)*.9948)+.120+.120
   print('key-off partial budget uA at',v,'V',round(parked,4))
 print('diode nA, source required, far end, UV order x2, OV order, reset headroom / V')
 for ia in (0,120,150,160,500,5000):
  print(ia,*[round(x,5)for x in screen(zener=ia)])
 v,x,*gaps=screen(zener=120)
 assert v<12 and x>7 and min(gaps)>0 and screen(zener=500)[0]>12
 print('doubled track loss sensitivity V',screen(zener=120,fx=2)[0])
