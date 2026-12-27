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
def screen(ladder=(576,15.,16.9),series=1.5,amps=.9,tol=.0052,leak=50,fx=1):
 d=trips(ladder,tol,leak); u=trips([137,16.9,10],tol,leak,True)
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
 for b in (15.8,15.4,15.2,15.0,14.7):
  print(b,*[round(x,3)for x in screen((576,b,16.9))])
