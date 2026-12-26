"""Study one change at a time and keep adverse controls separate."""
from drive import Setup,replace,product

FAST=Setup(tmax=2.,xtrtol=3,method='trap',end=110.)
HIGH=replace(FAST,vin=5.10,L=1.20,fb=206.8,bulk=161.304,
             ceramic=11.498,top=5355.4215,bottom=1013.131975)
EXPORT={
    'nominal':Setup(end=110.),
    'refined':FAST,
    'trap':Setup(method='trap',xtrtol=3,tmax=5.,end=580.),
    'lower':replace(HIGH,vin=4.65),
    'high':replace(HIGH,method='gear',xtrtol=7),
    'upper':replace(HIGH,end=580.)}


def early():
    # Each 80 us window includes the delayed cold start and complete
    # first moving microsecond. A separate 580 us trace challenges the
    # longer tail; neither is a complete restart qualification.
    base=replace(FAST,end=80.)
    for n,(l,v) in enumerate(product((.7,1.20,1.50,1.80,2.20,3.30),(4.65,4.84,5.1))):
        yield f'corner{n:02d}',replace(base,L=l,vin=v)
    for n,(bulk,cer,esr) in enumerate(((48.128,1.40,.012),(94.,7.37,.096),
                                       (161.304,11.498,.096),(161.304,11.498,.012))):
        yield f'bank{n}',replace(base,bulk=bulk,ceramic=cer,ESR=esr)
    for n,ff in enumerate((1.,206.8,233.2,392.,400.,408.)):
        yield f'feed{n}',replace(base,fb=ff)
    for n,(out,fb) in enumerate(((.1,-.05),(.1,.09),(.30,-.05),(.35,0.),(.35,.09))):
        yield f'warm{n}',replace(base,start=out,initial_fb=fb)
    for n,(mode,forced) in enumerate(product(('light','fault','silent'),(True,False))):
        yield f'load{n}',replace(base,launch=mode,forced=forced)
    for n,dc in enumerate((.015,.10,.30,1.,3.)):
        yield f'loss{n}',replace(base,dcr=dc)
    for n,(tol,method,step,tr) in enumerate((
            (.001,'gear',12.,7),(.001,'gear',2.,7),(.001,'gear',2.,1),
            (.0005,'gear',1.,1),(.001,'trap',5.,3),(.001,'trap',2.,3),
            (.0005,'trap',1.,3),(.00025,'trap',.5,2))):
        yield f'solver{n}',replace(base,tol=tol,method=method,tmax=step,xtrtol=tr)
    for n,(mesh,c) in enumerate(product(('cold','fine','hot'),(100.,1200.,10000.,100000.))):
        yield f'edge{n:02d}',replace(base,inlet=mesh,die=c,method='gear',xtrtol=7)


def history():
    base=Setup(dump=20.2,tmax=2.,end=85.)
    cold=replace(base,lead=13000.,ramp=1000.)
    branch=replace(base,launch='dividers')
    cap=replace(branch,inspect=True)
    coldbranch=replace(cold,launch='dividers')
    diagnostic=replace(coldbranch,inspect=True)
    guard=replace(base,dump=0.,tmax=1.,xtrtol=1,tol=.0005,end=80.)
    extended=replace(coldbranch,tmax=8.,end=5500.)
    # Keep the six Gear controls that stopped early. The alternate
    # method has the same or tighter truncation and local error settings.
    for k,p in enumerate((
            cold,replace(cold,uic=True),base,replace(base,dump=0.,uic=True),
            replace(guard,itl=1024),
            replace(branch,end=580.),replace(base,end=580.),replace(branch,end=580.,uic=True),
            replace(guard,tmax=.5,itl=256),replace(guard,tmax=.25,itl=256),
            replace(guard,method='trap'),replace(guard,tmax=.8),
            coldbranch,replace(coldbranch,uic=True),replace(coldbranch,lead=28000.,dump=22.35),
            replace(guard,tmax=.5,order=1),
            cap,replace(cap,state=.51),replace(cap,state=0.,uic=True),
            diagnostic,replace(diagnostic,uic=True),replace(diagnostic,state=.51),
            replace(diagnostic,state=.25),extended,replace(extended,uic=True),
            replace(extended,uic=True,tmax=2.),
            replace(extended,uic=True,tmax=2.,method='trap',xtrtol=3)),1):
        yield f'h{k}',p


def challenge():
    # Keep the input hot before the 12 or 28 ms disabled wait. The
    # marker forces steps no longer than 2 ns near the first pulse.
    # Interleave the passive and state changes under an identical ramp.
    base=replace(dict(history())['h21'],end=85.)
    for n,(L,vin) in enumerate(product((1.20,1.50,1.80,2.20),(4.65,5.10))):
        yield f'leg{n}',replace(base,L=L,vin=vin)
    for n,(lead,dump,cen) in enumerate(product((13000.,29000.),(18.20,22.35),(33.,47.))):
        yield f'arm{n}',replace(base,lead=lead,dump=dump,cen=cen)
    for n,initial in enumerate((.30,.32,.34,.36,.38,.40,.42,.44,.46,.48)):
        yield f'bias{n}',replace(base,uic=False,state=initial)
    for n,hold in enumerate((False,True)):
        yield f'trap{n}',replace(base,method='trap',xtrtol=3,uic=hold)
        yield f'board{n}',replace(base,inlet='hot',die=100000.,uic=hold)
        yield f'pack{n}',replace(base,vin=5.10,L=1.20,bulk=161.304,ceramic=11.498,
                                 top=5355.4215,bottom=1013.131975,fb=206.8,uic=hold)


def pilot():
    # Preliminary settings with complete logs. Include short failures
    # even after a different method or edge configuration finished.
    return dict(p6=Setup(),p8=Setup(inlet='fine',die=100.),p11=Setup(vin=5.1,L=1.8),
                p12=Setup(inlet='cold',die=1200.,tmax=5.,xtrtol=3,method='trap'),
                p14=replace(HIGH,ceramic=11.4972,end=90.,method='gear',xtrtol=2),
                p15=Setup(inlet='fine',die=100000.,tmax=2.,xtrtol=3),
                p16=Setup(vin=4.84,L=.7,tmax=2.,xtrtol=3),
                p17=replace(HIGH,end=90.),p18=replace(HIGH,end=90.,method='gear',xtrtol=7),
                p19=replace(FAST,end=90.),
                h29=Setup(launch='dividers',dump=20.2,state=.5164,tmax=5.,end=5500.,
                          method='trap',xtrtol=3))


def stalled():
    # Manually interrupted after repeated, identical progress markers.
    # The solver prints six significant digits. No trajectory is claimed.
    return dict(p7=(Setup(inlet='fine'),8.09655e-5),
                p9=(Setup(end=11000.),2.98049e-3),
                p13=(Setup(tmax=2.,xtrtol=2),8.02123e-5),
                h28=(Setup(launch='dividers',dump=20.2,state=.5164,tmax=5.,end=5500.),3.60512e-4))


def cases():
    seq=list(early())+list(EXPORT.items())+[('upperGear',replace(EXPORT['high'],end=580.))]
    seq+=list(history())+list(challenge())+list(pilot().items())
    assert len(dict(seq))==len(seq) and len(set(p for k,p in seq))==len(seq)
    return dict(seq)
