"""Independent distributed-terminal transfer function with actual FB pickup."""
from itertools import product
from pathlib import Path
import cmath
import random
import sys
from inlet import write
import extracted
import installed
import loop
from loop import impedance as z,PI
import y_route


def model(ff,bank,esr,load,fs,tau,gain,delay):
    (ct,poly,local,cx,cy,cer,scale,loss,gps,ana,xn,gn,an,yn,cn,n175,r175,
     pR,tR,pl,tl,bulkR,cerR,lp)=bank
    R=extracted.resistance()
    y=y_route.resistances()
    p,q,t,s,a,m,b,f='C140.1 C1401.1 R128.1 C128.1 C127.1 C131.1 C136.1 R123.1'.split()
    x,h,o,g='R151.1 R401.1 U1401.12 R906.1'.split()
    def r(u,v=None):
        return scale*R[u,v or u]
    rPT=r(t,s)
    rTM=r(s,a)-rPT
    rMA=r(a)-r(s,a)
    rMS=r(s)-r(s,a)
    rAB=r(m,b)-r(a,m)
    rFB=r(f)-r(s,a)
    dvA=r(s,a)-r(f,a)
    dvS=r(s,a)-r(f,s)
    shunt=r(t)-rPT+r(x,h)+(.04324 if loss else .03666)
    feed=r(x)-r(x,h)+scale*(.0061+y['common'])+(.182 if loss else .141)
    rx=r(o)-r(o,g)+.003
    ra=r(g)-r(o,g)+(.003+1.06 if loss else .003+.94)
    rg=r(h)-r(h,o)+scale*.00472+.003+(.05 if loss else .001)
    arm1=esr+r(m)-r(m,b)+scale*.00083
    arm2=esr+r(b)-r(m,b)+scale*.00096
    def series(Y,Z):
        return Y/(1+Z*Y)
    def block(w):
        # Real fitted copper shared by the two P MLCCs. Kelvin pickoff
        # through the measured transfer, retaining the divider load.
        P=1/z(w,local/2,2*pR+r(p)-r(p,q),pl)+1/z(w,local/2,2*pR+r(q)-r(p,q),pl)
        P=series(P,r(p,q))
        B=1/z(w,poly/2,arm1,lp)+1/z(w,poly/2,arm2,lp)
        S=1/z(w,ct/2,2*tR,tl*2)
        A=S+series(B,rAB)
        upper=1/(1/1e4+w*ff*1e-12)
        divider=upper+2505.8+rFB
        M=series(A,rMA)+series(S,rMS)+1/divider
        Inst=1/z(w,cx,rx,xn)+1/z(w,ana,ra,an)
        Aux=series(Inst,r(o,g)-r(o,h))+1/z(w,gps,rg,gn)
        X=series(Aux,r(o,h)-r(x,h))
        if load is not None:
            C=series(load,scale*y['toLoad'])+1/z(w,cer,cerR+scale*y['toLocal'])
            F=series(C,scale*y['toHF'])+1/z(w,cn,r175+scale*y['toRemote'],n175)
            Y=series(F,scale*y['toFork'])+1/z(w,cy,bulkR+scale*y['toBulk'],2)
            X+=series(Y,feed+w*yn*1e-9)
        T=series(X,shunt)+series(M,rTM)
        root=P+series(T,rPT)
        # Voltage at Kelvin pickoff divided by P, then actual divider.
        transfer=(1+dvA*series(A,rMA)+dvS*series(S,rMS))/((1+rPT*T)*(1+rTM*M))
        control=2*PI*15.46*gain*(1+1/(w*tau*1e-6))*cmath.exp(-w*delay/fs)/(1+w/(PI*fs))
        return root,control*transfer*2505.8/divider
    return block


def cases():
    for low,scale,loss,p,x,gps,l,k in product((False,True),(.5,1.,1.1),(False,True),
                     (128.,288.),(6.65,16.44,24,31.2),(3.5,9.,15.6),(0.,40.,80.),(0.,80.)):
        b=(13.2 if low else 102.96,p,28. if low else 68.64,x,376.,8.127,scale,loss,gps,
          2.135 if low else 9.516,l,k,l,80.,7.7,16.,.059,.001,.001,
          .5 if low else 2.,.3 if low else 1.,.072,.003,.5 if low else 2.)
        yield ('low' if low else 'high'),41.34 if low else 36.66,b,.091 if low else .04418,None,440000,20,1.2 if low else .8,1.
    rng=random.Random(120013)
    q=rng.choice
    for _ in range(1024):
        b=(q((13.2,16.5,39.6,97.02,102.96)),q((128,160,240,288)),q((28,44,68.64)),
           q((6.65,16.44,31.2)),q((376,564)),q((8.127,36.2232)),q((.5,1.,1.1)),
           q((False,True)),q((3.5,9,15.6)),q((2.135,9.516)),*(q((0.,40.,80.))for i in range(4)),
           q((7.7,34.32)),q((2.,16.)),q((.033,.059)),q((.001,.010)),q((.001,.005)),
           q((.5,2.)),q((.3,1.)),q((.001,.072)),q((.001,.010)),q((.5,2.,5.)))
        yield 'connected',q((36.66,39.,41.34)),b,q((.04418,.071,.091)),q((-.15,0.,.15)),q(
                  (440000,500000,560000)),q((20.,21.)),q((.8,1.2)),q((.5,1.))


def run(dest):
    rows=[]
    original=loop.plant
    loop.plant=model
    try:
        for idx,(tag,*args) in enumerate(cases()):
            b=args[1]
            if not idx%512: print(idx,tag,flush=True)
            r=loop.measure(*args)
            r['RHP_at_plus6dB']=loop.contour(model(*args),args[4],scale=10**(6/20))[1]
            cols='copper hot_leg gps_uF analog_uF X_nH GPS_nH analog_nH Y_nH C175_uF C175_nH C175_R P_R TDK_R P_nH TDK_nH C162_R Y_R poly_nH'
            rows.append(dict(case=tag,index=idx,**dict(zip(cols.split(),b[6:],strict=True)),
                        **r,within=installed.passes(r)))
    finally:
        loop.plant=original
    write(dest/'terminal-ac-HOLD.csv',rows)


if __name__=='__main__':
    run(Path(sys.argv[1]))
