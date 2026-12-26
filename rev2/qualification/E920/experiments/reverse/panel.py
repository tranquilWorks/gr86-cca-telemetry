"""Directed adverse discharge and activation choices."""
from simulate_reverse import *

def yield_panel():
    # Spot-check the prior controls unchanged, then split PG/SNS and actual input.
    for ref in [0,1,35,58,72,83]:
        yield Route('published',ref,0,0.)
        yield Route('location',ref,0)
        yield Route('automatic',ref)
    # Cross delayed measurement, C168, and SNS independently, including one
    # low SNS held through EN below the guaranteed lower rising threshold.
    for ref,fall,cdelay in product((0,1,35,72,83),(3.164,3.953),(440.,3432.)):
        yield Route('split',ref,trigger=4.125,delay=50.,fall=fall,rise=3.58798 if fall<3.4 else 4.46642,
                     en_nF=cdelay,low=.56,high=.65)
    # Very low DC command feed. Retain an imposed .10 A external sink to 150 us.
    for ref,fall in product((72,73,80,81,82,83),(3.164,3.953)):
        yield Route('delayed',ref,fall=fall,rise=4.46642 if fall>3.5 else 0.,low=.56,high=.65,en_nF=3432.,cp=1)
    # Adverses over the full 4.2 ms wait. Active sensor, weakly supported X,
    # residual GPS, and comparisons with and without an upper inlet load.
    for ref in (72,73,83):
        a=Route('demand',ref,fall=3.164,low=.56,high=.65,en_nF=3432.,cp=1)
        yield replace(a,gps_A=.024106)
        yield replace(a,y_A=.040)
        yield replace(a,x_A=.100,length=80.)
        yield replace(a,x_A=.100)
        yield replace(a,x_A=.200)
        yield replace(a,x_A=.300)
        yield replace(a,x_A=.100,gps_A=.024106,y_A=.010,hold=50.)
        yield replace(a,x_A=.200,gps_A=.024106,y_A=.010,hold=50.)
    for ref in (1,35,58,72,83):
        for amount in (10.,50.):
            # Application unknown. If the high-side can conduct backward during a
            # recharge attempt, rejoin could temporarily bridge prebiased rails.
            yield Route('rejoin',ref,low=.56,high=.65,en_nF=3432.,fall=3.953,rise=4.46642,
                block=amount,reclose=500.,latch=int(amount>10))
    # Keep I_REV while off separate from I through the on channel.
    for ref in (0,1,35,58,72,83):
        a=Route('control',ref,fall=3.164,low=.56,high=.65,en_nF=3432.,cp=1)
        yield replace(a,name='ideal',mode=2)
        yield replace(a,name='clamp',fast_us=8.)
        yield replace(a,name='bleed',inhibit_us=8.)
        yield replace(a,name='divider',scale=6.34,en_nF=440.)
        yield replace(a,name='sns',fall=3.327,rise=4.640)
        yield replace(a,name='network',fall=3.327,rise=4.640,scale=6.34,en_nF=440.)
    for ref in (0,72,83):
        a=Route('noise',ref,trigger=4.125,delay=50.,fall=3.164,low=.56,high=.65,en_nF=3432.,cp=1)
        for g,r in [(.02,.175),(-.02,.195),(.05,.175),(-.05,.195)]:
            yield replace(a,ground=g,rSense=r)
    for ref in (72,83):
        for dx in (.100,.300):
            a=Route('what_if',ref,fall=3.164,low=.56,high=.65,en_nF=3432.,cp=1,x_A=dx,gps_A=.024106,y_A=.010,hold=50.)
            yield replace(a,name='early',fast_us=8.)
            yield replace(a,name='early',fast_us=75.)
            yield replace(a,name='later',inhibit_us=8.)
            yield replace(a,name='delay',inhibit_us=8.,en_nF=440.)
            yield replace(a,name='passive',fall=3.327,rise=4.640,scale=6.34,en_nF=440.)

def worker(task):
    base,slot,workers=task
    os.environ['SD_JOBS']='1'
    for i,t in enumerate(yield_panel()):
        if i%workers==slot:run(base/str(slot),i,t)

if __name__=='__main__':
    worker((Path(sys.argv[1]),int(sys.argv[2]),int(sys.argv[3])))
