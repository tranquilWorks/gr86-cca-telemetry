"""Resolve the switched load, remote Y storage and U151 bypass as separate nodes."""
import csv
from itertools import product
from pathlib import Path
import sys
from inlet import HERE,write,require
from physical import solve
import extracted
import recorder


def resistances():
    with (HERE/'y-copper-HOLD.csv').open() as f:
        raw=list(csv.DictReader(f))
    z={(r['port1'],r['port2']):float(r['mOhm'])*.001 for r in raw}
    require(len(raw)==len(z)==37 and all(z[i,j]==z[j,i] and
            0<=z[i,j]<=min(z[i,i],z[j,j]) for i,j in z),'Y matrix')
    # 3V3_VIN rooted at U152.9. Co-locate C152 and the smaller members
    # with the dominant C151 effective ceramic. R160 is part of local DC
    # bias. Its path remains an independent low current qualification.
    a,b,c,d,e='C162.1 C175.1 C151.1 U151.12 R176.1'.split()
    require(max(abs(z[a,p]-z[a,d])for p in (b,c))<.00000025 and
            abs(z[b,c]-z[b,d])<.000041,'Y radial error')
    return dict(common=z[a,d],toBulk=z[a,a]-z[a,d],toFork=z[b,d]-z[a,d],
                toRemote=z[b,b]-z[b,d]+z[e,e],toHF=z[c,d]-z[b,d],
                toLocal=z[c,c]-z[c,d],toLoad=z[d,d]-z[c,d])


def harness(original):
    r=resistances()
    code=extracted.harness(original)
    def edit(anchor,new):
        nonlocal code
        require(code.count(anchor)==1,'Y anchor '+anchor)
        code=code.replace(anchor,new)
    edit('y.cap(vy,cy,bulkESR,h);',f'''Source fork,hf,load;
        const double rbulk=bulkESR+{r['toBulk']}*rwire,
          rremote=r175+{r['toRemote']}*rwire,rhf=rY+{r['toLocal']}*rwire,
          rload={r['toLoad']}*rwire,rfork={r['toFork']}*rwire,rlocal={r['toHF']}*rwire;
        y.cap(vy,cy,rbulk,h);''')
    edit('y.cap(vyC,cerY,rY,h);','hf.cap(vyC,cerY,rhf,h);')
    edit('y.cap(v175-l175*i175/h,c175,r175+l175/h,h);',
         'fork.cap(v175-l175*i175/h,c175,rremote+l175/h,h);')
    edit('y.b-=iy;','load.b-=iy;hf.join(load,rload);fork.join(hf,rlocal);y.join(fork,rfork);')
    edit('advance(vy,Y,cy,bulkESR);','''advance(vy,Y,cy,rbulk);
        const double remoteY=fork.node(Y,rfork),localY=hf.node(remoteY,rlocal);
        Y=load.node(localY,rload);''')
    edit('advance(vyC,Y,cerY,rY);','advance(vyC,localY,cerY,rhf);')
    edit('i175=(Y-v175+l175*i175/h)/(r175+l175/h+h/c175);',
         'i175=(remoteY-v175+l175*i175/h)/(rremote+l175/h+h/c175);')
    return code


def cases():
    r=resistances()
    q=list(extracted.cases())
    for scale,leg,clock,phase,model in product((.5,1.1),('low','high'),
            (450.,460.,575.55,700.),(0.,.5),('guarded','fixed','loss')):
        # Select the same 16 V winding, low storage, high loss polymer
        # conditions studied independently in damping.py. Challenge the
        # fastest socket ramp and current draw in each combination.
        base=q[(26 if scale==.5 else 170)+(3 if leg=='high' else 0)]
        net=base['network']
        require(base['changes']['route_scale']==scale and
                (net['rxy']>.20)==(leg=='high'),'route selection')
        low=leg=='low'
        yield dict(base,group=model,attempts=1,edge=.75,
           changes=dict(base['changes'],maxstep_us=.025,pwm_kHz=clock,phase_cycles=phase),
           network=dict(net,rxy=net['rxy']+scale*(r['common']-.01495),
                yv=4.55 if model=='fixed' else 4.67,eff=.78 if model=='loss' else .80,
                ohm175=.033 if low else .059,nH175=2 if low else 16,
                by=.001 if low else .010,ye=.001 if low else .072))


def run(dest,folder):
    base=recorder.harness
    try:
        recorder.harness=lambda:harness(base)
        rows=solve(folder,list(cases()))
    finally:
        recorder.harness=base
    write(dest/'y-route-HOLD.csv',rows)


if __name__=='__main__':
    run(Path(sys.argv[1]),Path(sys.argv[2]))
