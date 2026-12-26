"""Independent six-node passive transfer, including both internal taps."""
from argparse import ArgumentParser
import csv
from itertools import product
from check import BASE, require, save
from coupling import read


def sweep():
    import numpy as np
    # Use the largest image estimate in either direction and the
    # simulated pad fields. Retain the ordinary and thicker fillet.
    records=read("parallel")
    fields=read("land-field")
    def c(n,m):
        return max(sum(float(q["image_proxy_pF"]) for q in records if
                       q["net"]==a and q["neighbor"]==b) for a,b in ((n,m),(m,n)))
    def pad(h,g):
        return .001*max(float(q["mutual_fF"]) for q in fields if q["upper"]=="True"
                        and float(q["fillet_mm"])==h and (float(q["guard_mm"])>0)==g)
    pins=read("comparator-kick")
    static=max(float(q["DC_mV"]) for q in pins if q["selected"]=="True")
    stem="/Storage/SD_Interlock/"
    # Nodes in order are warning tap, A+, foot, reference tap, A-/B-, B+.
    # Normalize voltage inputs to unit steps, scale after the solve.
    # Sources are 5V_VIN, logic, socket, both outputs and the LED.
    d=np.eye(6)[[1,5]]-np.eye(6)[4]
    times=np.r_[0.,np.logspace(-5,9,421)]
    test=np.r_[0.,np.logspace(-5,9,841)]
    result=[]
    worst=0.
    for high,drift in product((-1.,1.),(.002,.0035,.0045)):
        def k(r,f):
            return r*(1.+high*f)
        g=np.zeros((6,6))
        src=np.zeros_like(g)
        def R(a,b,r):
            g[a,a]+=1./r
            if b is not None:
                g[b,b]+=1./r
                g[a,b]-=1./r
                g[b,a]-=1./r
        def feed(a,source,r):
            g[a,a]+=1./r
            src[a,source]+=1./r
        feed(0,0,k(100000,.00035+drift))
        R(0,1,k(10000,.00235))
        R(1,2,k(10000,-.00235))
        R(2,None,k(14.3,-.0125))
        feed(3,1,k(33200,-.001125-drift))
        R(3,4,k(10000,-.00235))
        R(4,None,k(10000,.00235))
        feed(5,2,k(40700,.00625+.30/40700))
        R(5,None,k(10000,-.00235))
        g*=1.e3
        src*=1.e3
        # G is mS, C is pF, t is ns. At DC the two circuits must
        # have identical final voltages for every driven source.
        end=np.linalg.solve(g,src)
        def modal(C,impulse,t,ramp=0.):
            # Symmetric similarity transform of C^-1 G. Columns are
            # independent voltage sources. The instantaneous response
            # satisfies C v(0+) = injected charge per volt.
            inv=np.linalg.inv(np.linalg.cholesky(C))
            values,basis=np.linalg.eigh(inv@g@inv.T)
            require(values.min()>0.,"passive poles")
            u=inv.T@basis
            c0=np.linalg.solve(C,impulse)
            a=d@u
            b=u.T@C@(c0-end)
            require(np.max(np.abs(a@b-d@(c0-end)))<1.e-10,"initial charge")
            z=np.exp(-t[:,None]*values)
            column=(z[:,None,:]*a)@b
            if ramp:
                # Convolution of the socket supply step with a unit-area
                # rectangular kernel. DC cancels before differencing.
                rise=np.minimum(t,ramp)
                convolved=(np.exp(-np.maximum(0.,t-ramp)[:,None]*values)*
                           -np.expm1(-rise[:,None]*values)/(ramp*values))
                column[:,:,2]=(convolved[:,None,:]*a)@b[:,2]
            return column
        for node,card,ref,mid in product((16.,25.),(5.,25.),(451.5,518.5),(.3,1.5)):
            C0=np.diag([mid,node,1.5,mid,ref,card])
            base=modal(C0,np.zeros_like(C0),times)
            for profile,h,scale,bypass in (("selected",.2,2.,0.),
                      ("thick",.35,2.,0.),("bypass",.2,2.,.005),
                      ("full step",.2,2.,0.),("socket",.2,2.,0.)):
                M=np.zeros_like(C0)
                C=C0.copy()
                def join(i,j,q):
                    C[i,i]+=q
                    C[j,j]+=q
                    C[i,j]-=q
                    C[j,i]-=q
                def charge(i,j,q):
                    C[i,i]+=q
                    M[i,j]+=q
                join(0,1,scale*c(stem+"INPUT_MON_MID","INPUT_MON"))
                join(3,4,scale*c(stem+"SD_REF_MID","SD_REF"))
                for pin,name in ((1,"INPUT_MON"),(5,"CARD_MON")):
                    join(pin,4,scale*(pad(h,False)+c(name,"SD_REF")))
                for index,name in ((3,"CORE_RAILS_GOOD"),(4,"SD_BUS_ON")):
                    charge(4,index,scale*(pad(h,True)+c(name,"SD_REF")))
                charge(0,0,scale*c(stem+"INPUT_MON_MID","5V_VIN"))
                charge(1,0,scale*c("INPUT_MON","5V_VIN"))
                charge(2,5,scale*c(stem+"MON_RETURN","LED_OIL_A"))
                charge(1,3,bypass)
                excursion=np.array([.070,.344,3.46,3.46,3.46,3.46])
                if profile=="full step":excursion[0]=44.
                delta=modal(C,M,times)-base
                # A step is more abrupt than card ramp. Sum each
                # independent maximum even at unrelated time samples.
                # Matched diagonal option treats each pin loading as
                # including its effective shunt to quiet neighbors.
                blocked=modal(np.diag(C.diagonal()),np.zeros_like(C),times)
                for treatment,base_delta in (("unloaded",delta),("matched",modal(C,M,times)-blocked)):
                    peak=np.max(abs(base_delta),axis=0)*excursion*1e3
                    total=peak.sum(axis=1)
                    allowed=float(np.min(3460.*(5.-static-total+peak[:,2])/np.maximum(peak[:,2],1.e-12)))
                    if profile=="socket":
                        # Keep +70 mV of instantaneous pin perturbation
                        # and add another entire 3.46 V ramp over 100 us.
                        tcard=np.r_[times,1.e5+times]
                        old=modal(np.diag(C.diagonal()),np.zeros_like(C),tcard,1.e5) if treatment=="matched" else modal(C0,np.zeros_like(C),tcard,1.e5)
                        limited=modal(C,M,tcard,1.e5)-old
                        extra=np.max(np.abs(limited[:,:,2]),axis=0)*3460.
                        allowed=float(np.min(3460.*(5.-static-total+peak[:,2]-extra)/np.maximum(peak[:,2],1.e-12)))
                        peak[:,2]=extra+peak[:,2]*70./3460.
                        total=peak.sum(axis=1)
                    pin=int(np.argmax(total))
                    reserve=5.-static-total[pin]
                    if profile=="selected" and treatment=="matched":
                        tight=modal(C,M,test)-modal(np.diag(C.diagonal()),np.zeros_like(C),test)
                        fine=np.max(abs(tight),axis=0)*excursion*1e3
                        worst=max(worst,float(np.max(fine-peak)))
                    result.append(dict(mode=profile,comparison=treatment,sign=int(high),age_ppm=round(drift*1e6),
                       MON_pF=node,CARD_pF=card,REF_pF=ref,midpoints_pF=mid,
                       pin="AB"[pin],VIN_mV=float(peak[pin,0]),logic_mV=float(peak[pin,1]),
                       SD_mV=float(peak[pin,2]),CORE_mV=float(peak[pin,3]),BUS_mV=float(peak[pin,4]),
                       LED_mV=float(peak[pin,5]),dynamic_mV=float(total[pin]),static_mV=static,
                       residual_mV=float(reserve),socket_jump_limit_mV=allowed))
    print("Maximum 2x time resolution change mV",worst)
    require(worst<.001,"time-grid resolution")
    return result


def verify():
    data=read("six-node")
    peak={}
    for mode,treatment in product(("selected","thick","bypass","full step","socket"),("matched","unloaded")):
        rows=[r for r in data if r["mode"]==mode and r["comparison"]==treatment]
        require(len(rows)==96 and {int(r["age_ppm"]) for r in rows}=={2000,3500,4500} and
                all(abs(float(r["dynamic_mV"])+float(r["static_mV"])+float(r["residual_mV"])-5)<1.e-7
                for r in rows),"coupled response grid")
        peak[mode,treatment]=min(float(r["residual_mV"]) for r in rows)
    print("Six-node step response worst mV",peak)
    require(min(peak["socket","matched"],peak["socket","unloaded"],
            peak["selected","matched"])>0 and max(peak["selected","unloaded"],
            peak["bypass","matched"],peak["full step","matched"])<0,"response controls")


if __name__=="__main__":
    cli=ArgumentParser(description=__doc__)
    cli.add_argument("--write",action="store_true")
    args=cli.parse_args()
    save("six-node",sweep(),args.write)
    verify()
