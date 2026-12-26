"""Challenge sensor-launch moving means with exact rational time and charge."""
from fractions import Fraction as F
from itertools import product
from math import ceil
from random import Random
from pathlib import Path
import sys
if not __debug__:
    raise RuntimeError('disable Python optimization')
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'inspection'))
import launch
rng=Random(253812)
cases=0
for dt,k in product([i for i in range(1,51) if not 1000%i],range(40)):
 n=1000//dt
 start=1
 half=n//2
 stop=n+16
 marks=[start,start+half,stop]
 x=[rng.randrange(-10**4,220000) for j in range(stop+3)]
 accum=[0]
 for a,b in zip(x,x[1:]):
    accum.append(accum[-1]+a+b)
 def integral(t):
    j=int(t);r=t-j
    return F(accum[j],2)+x[j]*r+((x[j+1]-x[j])*r*r/2 if r else 0)
 points={F(i) for i in range(len(x)-n)}
 for i in range(len(x)-n-1):
    a=x[i+n]-x[i]
    b=x[i+n+1]-x[i+1]
    if a*b<0:
        points.add(F(i)+F(-a,b-a))
 def avg(i,j,extra):
    return ceil((integral(j)-integral(i))/(j-i))+extra
 def amount(delta):
    return 500+ceil(F(2*(max(x)-min(x)),delta-2))
 moving=max(avg(i,i+n,amount(1000))for i in points)
 cycle=max(avg(i,j,amount((j-i)*dt))for i,j in zip(marks,marks[1:]))
 def assess(v):
    return launch.windows(v,dt,marks,500,1)
 obs=assess(x)
 assert (moving,cycle)==(obs['sliding_upper_ua'],obs['cycle_upper_ua'])
 add=480000-max(moving,cycle)
 accept=assess([v+add for v in x])
 assert max(accept['sliding_upper_ua'],accept['cycle_upper_ua'])==480000
 try:assess([v+add+1 for v in x])
 except ValueError as err:assert str(err) in ('U1401 sliding demand','U1401 switch cycle demand')
 else:raise AssertionError((dt,k))
 cases+=1
print('PASS',cases,'exact fraction signed traces, all uniform sample grids ≤50 ns dividing 1µs. Upper equality passes and +1µA refuses every case.')
