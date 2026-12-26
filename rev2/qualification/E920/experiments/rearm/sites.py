"""Prioritize the two most accessible bypass sites and C409 pressure."""
from matrix import sim,assess,selections as original,trials as plan,require,replace,product,Path,sys
def selections():
    base={s.name:s for s in original()}
    for tag,rds in [('life',(300,330,370)),('hot',(300,330,370)),('loss',(300,330)),('corner',(300,330)),('plus',(300,330)),('aged',(300,330))]:
        for r in rds:
            s=base[f'{tag}_0_{r}']
            n=base[f'{tag}_7_{r}']
            for bits in (5,4,2,1):
                yield replace(s,name=f'{tag}_{bits}_{r}',C408=n.C408 if bits&1 else s.C408,
                    C411=n.C411 if bits&2 else s.C411,ycer=n.ycer if bits&4 else s.ycer)
    # Counterfactual ESR extremes and path spread.
    for t in ('life','hot'):
        s,n=base[t+'_0_300'],base[t+'_7_300']
        for mask in (0,4,5,7):
            for r,ra,rb,l in [(3.,.120,.180,.016),(3.7,.120,.180,.016)]:
                yield replace(s,name=f'{t}_{mask}_{round(100*r)}_z',R415=r,C408=n.C408 if mask&1 else s.C408,
                       C411=n.C411 if mask&2 else s.C411,ycer=n.ycer if mask&4 else s.ycer,ESR408=ra,ESR411=rb,L411=l)
def trials(s):
    # Keep the same 8-phase, 12-lag matrix of short warm cuts.
    for i,item in enumerate(v for v in plan(s) if v[-1]=='normal'):
        yield i,*item[1:]
def active(enabled):
    sim.trials=assess.trials=trials if enabled else plan
if __name__=='__main__':
    active(True)
    slot=int(sys.argv[2])
    for i,s in enumerate(selections()):
        if i%2==slot:sim.simulate(s,Path(sys.argv[1])/str(slot))
