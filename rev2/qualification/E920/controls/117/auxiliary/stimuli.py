"""Fixed E9.20 design trials. Retained stress rows never replace positive service checks."""
from itertools import product
from limits import LINK_MIN,LINK_MAX

TEMPERATURES=(-40,25,125)
SIGNS=(-1,1)
EDGES=(.1,5.)
PHASES=(.05,.5,.90)
C170=(313.5,330.,346.5)


def matched():
    # Same sequence as the handoff's E9.18 108-case group.
    for sign,t,p,i,e in product(SIGNS,TEMPERATURES,PHASES,range(3),EDGES):
        for age in (.0005,.001):
            yield "settling",dict(kind="simultaneous",pulses=1,hold=1000.,level=sign,
               temperature=t,phase=p,cff=C170[i],edge=e,age=age)


def scenarios():
    yield from matched()
    for sign,t,phase,e,c,age in product(SIGNS,TEMPERATURES,PHASES,EDGES,(323.4,336.6),(.0005,.001)):
        yield "trimmed-C170",dict(kind="simultaneous",pulses=1,hold=1000.,level=sign,
               temperature=t,phase=phase,cff=c,edge=e,age=age)
    for sign,t,phase,e in product(SIGNS,TEMPERATURES,PHASES,EDGES):
        yield "stacked-humidity",dict(kind="simultaneous",pulses=1,hold=1000.,level=sign,
              temperature=t,phase=phase,cff=330.,edge=e,age=.0015)
        for c in (310.2,349.8):
            yield "thermal-C170",dict(kind="simultaneous",pulses=1,hold=1000.,level=sign,
               temperature=t,phase=phase,cff=c,edge=e,age=.001)
    for t,sgn,card,ff,res,esr,esl in product((-40,125),SIGNS,(0.,8.,12.,34.476),(323.4,336.6),
                                                (LINK_MIN,LINK_MAX),(.001,.010),(.00025,.002)):
        yield "joint-impedance",dict(kind="simultaneous" if card else "standby",
             pulses=1,hold=1000.,level=sgn,temperature=t,phase=.05,
             cff=ff,link=res,esr=esr,esl=esl,card=card)
    # Bias sensitivities. The 22 uF predecessor's data are typical only.
    # The assigned card includes the board capacitors and media.
    for b22,b10,small in ((.95,.8,.95),(.9,.65,.80),(.85,.65,.80),(.75,.4,.60)):
        cs=(59.4*b22+.08*small)*.85*.90
        cb=(39.6*b22+9.5*b10+5.12*small)*.85*.90
        card=(19.8*b22+.08*small)*.85*.90
        for t,sign,e,cf in product((-40,125),SIGNS,EDGES,(310.2,349.8)):
            yield "bias-stack",dict(kind="simultaneous",pulses=1,hold=1000.,level=sign,
                  cs=cs,cb=cb,card=card,temperature=t,phase=.05,cff=cf,edge=e)
    for label,cs,cb,cc in (
            ("intermediate",40.,30.,12.),("floor",25.,25.,12.),("target",40.,38.,12.),("mixed",40.,38.,8.),
            ("rated",66.1,60.4,22.1),("charge-high",83.65,78.3,34.476)):
        for t,k,e,level in product(TEMPERATURES,("sd","full"),EDGES,SIGNS):
            yield label,dict(cs=cs,cb=cb,card=cc,temperature=t,level=level,kind=k,edge=e)
    for r,kind in (("standby","standby"),("socket-empty","no-card"),("off-overload","application"),
                   ("cold-edge","start-peak")):
        for t,sign,e in product(TEMPERATURES,SIGNS,EDGES):
            yield r,dict(card=12. if r=="socket-empty" else 0.,temperature=t,level=sign,
                         kind=kind,edge=e,pulses=1,hold=1000.)
    for sign,kind,e in product(SIGNS,("sd","full","transmit","simultaneous"),EDGES):
        yield "retry",dict(kind=kind,level=sign,edge=e,pulses=6)
        yield "sustained",dict(kind=kind,level=sign,edge=e,pulses=1,hold=1000.)
    for sign,t,c,cc in product(SIGNS,(-40,125),(313.5,346.5),(8.,22.1,34.476)):
        yield "socket-range",dict(level=sign,temperature=t,cff=c,card=cc,pulses=1,hold=1000.,
                                  phase=.05,kind="simultaneous")
    for sign in SIGNS:
        for cff,link in product((0.,330.,470.,560.,820.,1500.),(.05,.10)):
            yield "compensation",dict(level=sign,cff=cff,link=link,kind="simultaneous",pulses=1,hold=1000.)
        # Independent path extremes. Reuse the selected multipliers
        # exactly, changing only R153, takeoff, temperature and stimulus.
        for link,t,source in product((LINK_MIN,LINK_MAX),TEMPERATURES,("L151.2","C155.1","C157.1")):
            yield "path",dict(level=sign,temperature=t,link=link,source=source,kind="simultaneous",
                              phase=.05,pulses=1,hold=1000.)
        for age in (0.,.0005,.001,.0015,.002,.005):
            yield "drift",dict(level=sign,age=age,pulses=1,hold=1000.,kind="simultaneous")
        for ramp in (.08,.15,.25,.50,.65):
            yield "ramp",dict(level=sign,ramp=ramp)
        for gain in (3.,6.,8.,10.,12.,16.,20.):
            yield "amplifier",dict(level=sign,gain=gain)
        for freq,coil,v in product((360.,440.),(4.352,8.16),(4.55,5.10)):
            yield "independent",dict(level=sign,L=coil,freq=freq,vin=v)
        for es,el in product((.001,.010,.030,.050),(.00025,.002)):
            yield "parasitics",dict(level=sign,esr=es,esl=el,pulses=1,hold=1000.)
        for vin,ext in product((4.55,5.10,5.50),(0.,.25,1.)):
            yield "excursion",dict(level=sign,vin=vin,extra=ext)
        for cs,cb,cc in ((25.,25.,12.),(40.,38.,12.)):
            for dt in (.01,.005,.0025):
                yield "convergence",dict(cs=cs,cb=cb,card=cc,level=sign,dt=dt)
        for b22,b10,small in ((.95,.60,.75),(.85,.4,.6),(.4,.4,.4)):
            cs=(59.4*b22+.08*small)*.85*.90
            cb=(39.6*b22+9.5*b10+5.12*small)*.85*.90
            card=(19.8*b22+.08*small)*.85*.90
            for k in ("sd","full","simultaneous"):
                yield "mixed-bias",dict(level=sign,cs=cs,cb=cb,card=card,kind=k,pulses=1,hold=1000.)
        yield "selected-wave",dict(level=sign,trace=True,pulses=2)
