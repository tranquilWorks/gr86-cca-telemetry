"""Charge ceiling stress at the warm overlap, using additional C409 cases."""
from matrix import sim,assess,selections as original,trials as plan,require,replace,product,Path,sys

def selections():
    base={s.name:s for s in original()}
    for tag,bits in product(('hot','critical','life','loss','aged','plus'),(5,4,7,0)):
        actual='hot' if tag=='critical' else tag
        s=base[actual+'_0_300']
        n=base[actual+'_7_300']
        yield replace(s,name='dose_'+tag+'_'+str(bits),xcap=6.65 if tag=='critical' else s.xcap,
          C408=n.C408 if bits&1 else s.C408,C411=n.C411 if bits&2 else s.C411,
          ycer=n.ycer if bits&4 else s.ycer)

def trials(s):
    rows=[]
    for ph in range(8):
        age=16100.+ph/s.primary+(ph%4)*.08
        # No unwarranted guarantee of unity bias or warm history.
        for cap,lag in product((1.5,2.783,3.432,3.795,4.,4.1745,4.5,5.148,5.9455),
                           (4.,8.,10.,11.,12.,13.,14.,15.,16.,17.,18.,20.)):
            amp=.500-s.quiescent
            g=.4
            pre=3.42
            q=cap*(3.78-pre+.4*3.83/163.8)+(pre/163.8+.000010)*(lag+g)
            stop=max(25.,g+lag+q/amp)+86.
            rows.append((0,age,25.,g,lag,q,amp,stop,cap,pre,'focus'))
    for i,row in enumerate(sorted(rows)):yield i,*row

def active(enabled):sim.trials=assess.trials=trials if enabled else plan
if __name__=='__main__':
    active(True)
    slot=int(sys.argv[2])
    for i,s in enumerate(selections()):
        if i%2==slot:sim.simulate(s,Path(sys.argv[1])/str(slot))
