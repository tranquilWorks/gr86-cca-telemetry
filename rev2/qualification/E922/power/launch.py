"""Excitation startup. Units V, kOhm, uF, uA, ms unless noted."""
from itertools import product
def corner(top,lo,sgn,dt=.0092,db=.0052,leak=.15,rtn=.05):
    a=top*(1+sgn*dt)
    b=10.*(1-sgn*db)
    return lo*(1+a/b)+sgn*(a*.001*leak+rtn)
def main():
    for da,db in ((.0092,.0052),(.015,.012)):
        u=corner(27.4,1.225,1,da,db)
        o=corner(36.,1.17,-1,da,db)
        print('rising UVLO high / OVP low / worst margin V',u,o,min(4.90-u,o-5.10))
    print('OVP release sensitivity V',corner(36.,1.085,-1))
    for cap,coef,limit in [(7.8,1.47,79.),(6.55,1.56,80.),(6.,1.56,80.),(5.,1.56,80.)]:
        # Include 100 uF external and 550 uA parasitic despite dropping C507.
        charge=(44.+4.7+4.+.01)*coef+100.
        top=75.+.55+charge*5.55*25.5/cap*.001
        minimum=charge*5.55*25.5/(limit-75.55)*.001
        print('C501 / total downstream uF / mA / spare mA / minimum uF',cap,charge,top,limit-top,minimum)
    for cap in (12.7,15.6,18.4):
        # Apply E920 slow envelope without taking credit for shorter F1 time.
        en=1.2*(.250+14.5*cap)
        full=1000*5.15*cap/(23.75*3.75)
        fault=1.2*(.875+20*cap)
        ready=930+en+full+fault
        print('upper C501 / latest FLT / data ms',cap,ready,max(ready,2000.)+180)
    # R531, R532: startup against enable 1.0 V and forced inhibit.
    for vin in (3.9,4.90,5.10):
        vs=[]
        for i,j,k,s in product((-1,1),repeat=4):
            a=27.4*(1+.0092*i)
            b=22.*(1+.035*j)
            vs.append(((vin+.05*k)/a+.010*s)/(1./a+1./b))
        print('pin 7 V at',vin,min(vs),max(vs))
if __name__=='__main__':main()
