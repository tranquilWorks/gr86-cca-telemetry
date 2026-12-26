"""Preserve the 3.0 to 3.70 ohm installed gate while sampling within it."""
from matrix import sim,assess,selections as original,trials as plan,require,replace,product,Path,sys
import focus
def selections():
    base={s.name:s for s in focus.selections()}
    for r,tag in product((3.5,3.30,3.70,3.48,3.57,3.0),('critical','life','hot')):
        s=base['dose_'+tag+'_5']
        yield replace(s,name='feed_'+tag+'_'+str(round(100*r)),R415=r)

def trials(s):
    rows=[]
    for ph in range(8):
        age=16100.+ph/s.primary+(ph%4)*.08
        for cap,lag in product((4.,4.1745,5.148),
            (0.,4.,8.,10.,11.,12.,13.,14.,15.,16.,17.,18.,20.,25.)):
            amp=.500-s.quiescent
            g=.4
            pre=3.42
            q=cap*(3.78-pre+.4*3.83/163.8)+(pre/163.8+.000010)*(lag+g)
            stop=max(25.,g+lag+q/amp)+86.
            rows.append((0,age,25.,g,lag,q,amp,stop,cap,pre,'installed'))
    for i,row in enumerate(sorted(rows)):yield i,*row
def active(enabled):sim.trials=assess.trials=trials if enabled else plan
if __name__=='__main__':
    active(True)
    slot=int(sys.argv[2])
    for i,s in enumerate(selections()):
        if i%2==slot:sim.simulate(s,Path(sys.argv[1])/str(slot))
