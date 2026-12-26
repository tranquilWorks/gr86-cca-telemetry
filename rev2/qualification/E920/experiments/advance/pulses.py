"""Independent continuous three-node solution for short U123 clamp pulses.

C141, both probe nodes and the two tap arms. Source through R132.
The bias capacitor is given a stiff initial charge. No PWM or MR logic
is inferred from a comparison that did not reach the chosen overdrive.
"""
from itertools import product
from math import exp
import numpy as np
from controller import require

# Symmetrize by premultiplying each voltage by sqrt(capacitance).
class State:
    def __init__(self,g,c,u):
        s=np.sqrt(c)
        self.steady=np.linalg.solve(g,u)
        self.poles,self.v=np.linalg.eigh(g/s[:,None]/s[None,:])
        require(self.poles[0]>0.,'passive response')
        self.left=self.v/s[:,None]
        self.right=self.v.T*s[None,:]
    def prepare(self,iv):
        self.coeff=self.left*(self.right@(iv-self.steady))[None,:]
        return self
    def state(self,t):
        return self.steady+self.coeff@np.exp(-self.poles*t)
    def signal(self,t,node):
        c=self.coeff[node];q=self.poles
        return self.steady[node]+c[0]*exp(-t*q[0])+c[1]*exp(-t*q[1])+c[2]*exp(-t*q[2])

def states(r,vs,sink,cap,unit):
    a=16000.*(1+.00235*unit)+.05*unit
    b=3090.*(1-.0125*unit)-.05*unit
    r*=1.-.0125*unit
    g1=1./(1.e4*(1.+.0024*unit))
    g2=1./a;g3=1./b;g4=1./r
    h=np.array([[g1+g2,-g2,0.],[-g2,g2+g3+g4,-g4],[0.,-g4,g4]])
    v=np.array([g1*vs-unit*.375e-6,-unit*25e-9,-unit*50e-9])
    c=np.array([2200.*(1-.06*unit)+159.+250.,cap,cap])*1e-6
    high=State(h,c,v)
    u=v.copy()
    u[0]-=sink
    flowing=State(h,c,u).prepare(high.steady)
    h[0,0]+=sink/.25
    off=State(h,c,v)
    plateau=when(flowing,0,.25,0.,400.)
    require(plateau is not None and off.steady[0]<.25,'limited U123 turn-on')
    off.prepare(flowing.state(plateau))
    return high,flowing,off,plateau

def when(state,k,threshold,lo,hi,rising=False):
    def hit(t):return state.signal(t,k)>=threshold if rising else state.signal(t,k)<=threshold
    if hit(lo):return lo
    if not hit(hi):return None
    for _ in range(35):
        m=.5*(lo+hi)
        if hit(m):hi=m
        else:lo=m
    return hi

def steps(states,t):
    high,flow,off,plateau=states
    return flow.state(t) if t<=plateau else off.state(t-plateau)

def drop(net,node,threshold):
    high,flow,off,plateau=net
    if high.steady[node]<=threshold:return 0.
    passed=when(flow,node,threshold,0.,plateau)
    if passed is not None:return passed
    passed=when(off,node,threshold,0.,400.)
    return passed+plateau if passed is not None else None

def pulse(net,duration,trip):
    # A guaranteed low interval starts on the descending edge and ends on
    # the final upward crossing. If a pulse ends before the descending
    # threshold, return zero as a lower bound even if storage carries on.
    falling=drop(net,2,trip)
    if falling is None or duration<falling:return 0.,-1.
    high=net[0].prepare(steps(net,duration))
    exit=when(high,2,trip,0.,600.,True)
    require(exit is not None,'tip exit')
    return duration+exit-falling,exit

def panel():
    data=[]
    for r,vs,sink,cap,unit in product((10000.,22600.,53600.),(4.8,7.,13.73,16.,25.6),(.003,.005),(25.,50.),(-1,1)):
        low=.352 if unit<0 else .415
        model=states(r,vs,sink,cap,unit)
        release=drop(model,0,1.9)
        start=drop(model,2,low)
        require(release is not None and start is not None,'OD reached')
        for t in (5.,20.,40.,70.,100.,150.):
            l=start;h=t+start
            for _ in range(22):
                m=(l+h)*.5
                if pulse(model,m,low)[0]<t:l=m
                else:h=m
            width,tail=pulse(model,h,low)
            lower,end=pulse(model,50.,low)
            high,late=pulse(model,100.,low)
            data.append(dict(series=r,VDD=vs,sink_mA=sink*1000.,cap_each_pF=cap,
                 sign=unit,sense_OD_V=low,delay_us=t,initial_RELEASE=model[0].steady[0],
                 initial_pin=model[0].steady[2],gate_1V9_us=release,low_us=start,full_clamp_us=model[3],
                 command_below_us=l,command_ge_us=h,qualified_us=width,
                 held_after_command_us=tail,latency_from_1V9_us=start+t-release,
                 at50us_lower_us=lower,at50us_spare_us=lower-t,at100us_lower_us=high,
                 at100us_spare_us=high-t))
    return data

