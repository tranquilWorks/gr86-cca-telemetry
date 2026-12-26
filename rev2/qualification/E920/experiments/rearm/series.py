"""Secondary comparison of a series inductor upstream of the GPS bank."""
from matrix import sim,assess,selections as original,trials as plan,require,replace,product,Path,sys

old=sim.instrument
def instrument(p,s):
    code=old(p,s)
    def edit(a,b,n=1):
        nonlocal code
        require(code.count(a)==n,'inductor change '+a)
        code=code.replace(a,b)
    # Add I(previous) to the existing convergence test. The accepted
    # maximum change stays 1 n-unit on the full vector.
    edit('std::array<double,20>', 'std::array<double,21>',2)
    edit(' now={w.v411,',' now={w.actual415,w.v411,')
    edit('double r415=0,','double l415=0,r415=0,')
    edit('if(!(in>>r415','if(!(in>>l415>>r415')
    edit('y.join(c408,r408);','''// i is positive from Y toward GPS_VIN.
        // Y + (L/h) i_prev = Vgps + (R + L/h) i, i=g Vgps-b.
        const double lratio=branch.l415/h, feed=r408+lratio;
        const double prior=lratio*actual415;
        y.join(c408,feed);
        y.b-=prior*c408.g/(1.+feed*c408.g);''')
    edit('pin408=c408.node(Y,r408);','pin408=c408.node(Y+prior,feed);')
    edit('double current415=(Y-pin408)/r408;','double current415=(Y+prior-pin408)/feed;')
    return code

oldbuild=sim.build
def build(s,scratch,compile_cpp=True):
    prefix,d,items=oldbuild(s,scratch,compile_cpp)
    path=d/'plan'
    L=float(s.name.split('_')[-1])*.01
    path.write_text(str(L)+' '+path.read_text())
    return prefix,d,items

def selections():
    for s in original():
        if s.name not in ('life_0_300','life_7_300'):continue
        for L in ((0,1584) if s.name=="life_7_300" else (0,1584,2200,2640,4700,6800)):
            yield replace(s,name='LX_'+s.name+'_'+str(L))

def trials(s):
    for i,item in enumerate(v for v in plan(s) if (v[-1] in ('early_empty','normal')) and v[-3]>5.):
        yield i,*item[1:]

def active(enabled):
    sim.instrument=instrument if enabled else old
    sim.build=build if enabled else oldbuild
    sim.trials=assess.trials=trials if enabled else plan

if __name__=='__main__':
    active(True)
    slot=int(sys.argv[2])
    for i,s in enumerate(selections()):
        if i%2==slot:sim.simulate(s,Path(sys.argv[1])/str(slot))
