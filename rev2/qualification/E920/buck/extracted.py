"""Independent E920 provisional hot mesh replay including the split X paths.

Use the two normalized resistance matrices in copper-HOLD.csv. Ports are
referenced to L121.2 or R128.2. A transfer entry is the common resistance
from the drive to two ports. Reduce radial branches as a passive tree,
retain the independent FB pickup as a transfer measurement, then solve
the changing capacitor states with U152 constraints at each step.
"""
import csv
from itertools import product
from pathlib import Path
import sys
from inlet import HERE,require,write
from physical import solve
from probe import trial
import recorder


def resistance():
    with (HERE/'copper-HOLD.csv').open() as f:
        rows=list(csv.DictReader(f))
    out={}
    for r in rows:
        pair=r['port1'],r['port2']
        require(pair not in out,'duplicate transfer')
        out[pair]=float(r['mOhm'])*.001
    require(len(out)==80,'ports')
    for (i,j),v in out.items():
        require(v==out[j,i] and 0<=v<=min(out[i,i],out[j,j]),'mesh symmetry')
    return out


def harness(original):
    z=resistance()
    p,t,s,a,m,b='C140.1 R128.1 C128.1 C127.1 C131.1 C136.1'.split()
    rPT=z[t,s]
    rTM=z[s,a]-rPT
    rMS=z[s,s]-z[s,a]
    rMA=z[a,a]-z[s,a]
    common=z[m,b]-z[a,m]
    # Merge the two parallel P terminals. Even the lower driven branch
    # includes the shared 0.897 mOhm part of the hot path.
    q='C1401.1'
    pathP=z[p,q]+1/(1/(z[p,p]-z[p,q])+1/(z[q,q]-z[p,q]))
    f='R123.1'
    rFB=z[f,f]-z[s,a]
    x,y,o,g='R151.1 R401.1 U1401.12 R906.1'.split()
    data=original()
    def edit(k,v):
        nonlocal data
        require(data.count(k)==1,'mesh anchor '+k)
        data=data.replace(k,v)
    edit('double ycurrent=0','double kelvin=0,physical128=0;\n    double ycurrent=0')
    edit('w.rwire*=c.wire;','w.rwire=c.wire;')
    edit('constexpr double rPT=.0013,rTS=.0016,rSA=.0032;',f'''constexpr double rPT={rPT},rTM={rTM},rMS={rMS},rMA={rMA};
        const double rAB={common}*rwire,rXT={z[t,t]-rPT}*rwire,shared={z[x,y]}*rwire;
        const double rBrake={rFB}*rwire;
        const double arm1=rpoly+({z[m,m]-z[m,b]}+.00083)*rwire;
        const double arm2=rpoly+({z[b,b]-z[m,b]}+.00096)*rwire;
        const double rP=pESR+{pathP}*rwire;
        Source mid,bank,aux,inst;
        const double sharedGPS={z[o,y]-z[x,y]}*rwire,sharedAux={z[o,g]-z[o,y]}*rwire;''')
    edit('a.cap(vr,poly/2,rpoly,h);','bank.cap(vr,poly/2,arm1,h);')
    edit('a.cap(vu,poly/2,rpoly+.004,h);','bank.cap(vu,poly/2,arm2,h);a.join(bank,rAB);')
    edit('s.g+=1/dividerR;','mid.g+=1/(dividerR+rBrake);')
    edit('s.join(a,rwire*rSA);','mid.join(a,rwire*rMA);mid.join(s,rwire*rMS);')
    edit('p.cap(vp,c1401,pESR,h);','p.cap(vp,c1401,rP,h);')
    edit('t.join(s,rTS*rwire);','t.join(mid,rTM*rwire);')
    edit('x.join(oil,xESR);','inst.join(oil,xESR);')
    edit('x.join(gps,rGPS);','aux.join(gps,rGPS);')
    edit('x.join(ana,rAna);','inst.join(ana,rAna);aux.join(inst,sharedAux);x.join(aux,sharedGPS);')
    edit('S=s.node(T,rTS*rwire); P=p.node(T,rPT*rwire); A=a.node(S,rSA*rwire);',f'''
        double u=mid.node(T,rTM*rwire);
        S=s.node(u,rMS*rwire); P=p.node(T,rPT*rwire); A=a.node(u,rMA*rwire);
        double bal=bank.node(A,rAB);
        kelvin=u*dividerR/(dividerR+rBrake)
              +{z[s,a]-z[f,a]}*(u-A)/rMA+{z[s,a]-z[f,s]}*(u-S)/rMS;
        double auxV=aux.node(X,sharedGPS),instV=inst.node(auxV,sharedAux);
        physical128=(T-X)/rTX;
        T-=physical128*rXT; X+=physical128*shared;''')
    edit('residual=il-ix-iy-S/dividerR;','residual=il-ix-iy-u/(dividerR+rBrake);')
    edit('advance(vr,A,poly/2,rpoly); advance(vu,A,poly/2,rpoly+.004);',
         'advance(vr,bal,poly/2,arm1);advance(vu,bal,poly/2,arm2);')
    edit('advance(vp,P,c1401,pESR);','advance(vp,P,c1401,rP);')
    for branch,voltage,storage,resistor in [('oil','instV','u1401','xESR'),('ana','instV','va2','rAna'),('gps','auxV','vg','rGPS')]:
        edit(branch+'.node(X,',branch+'.node('+voltage+',')
        edit('(X-'+storage+')/'+resistor,'('+voltage+'-'+storage+')/'+resistor)
    edit('double shunt=(w.T-w.X)/w.rTX;','double shunt=w.physical128;')
    edit('lag=a*lag+(1-a)*w.S;', 'lag=a*lag+(1-a)*w.kelvin;')
    edit('fb=w.S-(1-ratio)*lag-', 'fb=w.kelvin-(1-ratio)*lag-')
    return data


def cases():
    z=resistance()
    u='R151.1'
    a='R401.1'
    b='U1401.12'
    c='R906.1'
    t='R128.1'
    s='C128.1'
    for scale,sign,arm,cap,mode,vin in product((.50,1.,1.10),(-1,1),(.04418,.07382,.091),
                       (False,True),('low','high'),(8.,10.,16.)):
        # Include joint and switch maxima independently of the divider and
        # charge levels. 91 mOhm plus the measured copper and returns stays
        # within the 98 mOhm AC screen for this geometry.
        tx=(z[t,t]-z[t,s]+z[u,a])*scale
        xy=(z[u,u]-z[u,a]+.00610+.01495)*scale
        high=mode=='high'
        q=trial('split',line=vin,sgn=sign,ref=.987 if sign<0 else 1.017,
              fs=.44 if sign<0 else .56,coil=14.08 if sign<0 else 26.4,
              leg=tx+(.04324 if high else .03666),xy=xy+(.182 if high else .141),
              pair=102.96 if cap else 13.2,poly=288 if cap else 128,arm=arm,
              local=68.64 if cap else 28,x=31.2 if cap else 6.65,y=564 if cap else 376,
              z=36.2232 if cap else 8.127,storage=34.32 if cap else 7.7,
              gps=15.6 if cap else 3.5,analog=9.516 if cap else 2.135,
              xf=(z[b,b]-z[b,c])*scale,gf=(z[a,a]-z[a,b]+.00472)*scale+(.05 if high else .001),
              ratio=(z[c,c]-z[c,b])*scale+(1.06 if high else .94),
              pe=.008 if high else .001,wire=scale,
              ff=36.66 if sign<0 else 41.34,n=3,dt=25)
        yield q


def run(dest,folder):
    jobs=list(cases())
    source=recorder.harness
    try:
        recorder.harness=lambda:harness(source)
        rows=solve(folder,jobs)
    finally:
        recorder.harness=source
    write(dest/'extracted-HOLD.csv',rows)


if __name__=='__main__':
    run(Path(sys.argv[1]),Path(sys.argv[2]))
