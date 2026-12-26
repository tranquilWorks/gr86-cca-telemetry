"""Independent gate charge and release solve for Q1401 and Q1402."""
from itertools import product
import sys
from pathlib import Path
import numpy as np
from inlet import require,write


def solve(rows,rpull,rinv,capdump,ce0,rfeed,dt=.002,top=180.,bottom=90.9,buf=False):
    X=np.array(rows).T
    v,x,cg,ce,ciss,cgd,c2,threshold,k,sign,vlow=X[:11]
    chi,pul,cal,down,egg,fb=([sign]*6 if len(X)==11 else X[11:])
    m=len(rows)
    C=np.zeros((m,4,4))
    # kOhm, pF, V, mA and us. C/dt in mS.
    C[:,0,0]=cg
    C[:,1,1]=ce*ce0/33.
    C[:,2,2]=ciss
    C[:,3,3]=c2+cgd+capdump*(1+cal*.06)
    C[:,2,3]=C[:,3,2]=-cgd
    A=C*(.001/dt)
    up=rpull*(1+pul*.0125)
    hi=top*(1-chi*.0125)
    lo=bottom*(1+chi*.0125)
    rin=rinv*(1+cal*.033)
    drive=rfeed*(1+down*.035)
    G=np.zeros_like(C)
    G[:,0,0]=1/up+1/hi+1/rin
    G[:,0,1]=G[:,1,0]=-1/hi
    if buf:
        G[:,0,0]-=1/rin
        rin=rin+.22
    else:G[:,0,2]=G[:,2,0]=-1/rin
    G[:,1,1]=1/hi+1/lo
    G[:,2,2]=1/rin
    G[:,3,3]=1/drive
    if buf==2:
        G[:,0,0]-=1/hi
        G[:,0,1]=G[:,1,0]=0.
    inv=np.linalg.inv(A+G)
    F=np.einsum('ijk,ikl->ijl',inv,A)
    J=np.column_stack(((v+sign*.030)/up+sign*.0006,fb*.0005,sign*.00005,x/drive+egg*.010))
    bL=np.full(m,.14)
    bH=v-.17
    if buf:
        J[:,0]+=sign*.00075
        J[:,2]+=bL/rin
        if buf==2:J[:,1]+=bL/hi
    c=np.einsum('ijk,ik->ij',inv,J)
    # Q1401 transconductance is a hypothesis. Calibrate 1mA at Vth.
    # Beyond threshold challenge 1-mA-only and faster current envelopes.
    def channel(a):
        d=a-threshold
        return np.minimum(50.,np.where(d>0,1.+k*d,np.maximum(0,1.+d/.20)**2))
    def advance(w,F,inv,c,drive):
        z=c+np.einsum('ijk,ik->ij',F,w)
        if buf:z+=inv[:,:,2]*drive[:,None]
        if buf==2:z+=inv[:,:,1]*(drive*rin/hi)[:,None]
        lim=channel(w[:,2])
        # Slope 1 / R at small VDS, flatten to the current cap.
        current=np.minimum(lim,z[:,3]*lim/(.20+inv[:,3,3]*lim))
        return z-current[:,None]*inv[:,:,3]
    w=np.column_stack((vlow,(vlow+fb*.0005*hi)*lo/(hi+lo),vlow,x))
    cross={name:np.full(m,1.e3) for name in ('EN','Q','MR','gate','firm','later')}
    if buf:w[:,2]=0.
    if buf==2:w[:,1]=(bL+fb*.0005*hi)*lo/(lo+hi)
    stage=np.full(m,1.e3)
    boost=(bH-bL)/rin
    peak_up=np.zeros(m)
    peak_down=np.zeros(m)
    max_rebound=np.zeros(m)
    for j in range(int(12./dt)):
        if buf:np.minimum(stage,j*dt+.035,out=stage,where=w[:,0]-.030>=.78*(v+.03))
        previous_gate=w[:,2]
        w=advance(w,F,inv,c,boost*(j*dt>=stage))
        g,e,a,h=w.T
        if buf:
            np.maximum(peak_up,np.abs((np.where(j*dt>=stage,bH,bL)-previous_gate)/rin),out=peak_up)
            np.maximum(max_rebound,h,out=max_rebound,where=cross['EN']<999.)
        for flag,p in (('EN',e+.030>=.77),('Q',h<=.15),('MR',g-.08>=.7*(v+.03)),
                       ('gate',a>=2.),('firm',e-.03>=.83),('later',h<=.30)):
            np.minimum(cross[flag],(j+1)*dt,out=cross[flag],where=p)
    e0=(v+sign*.03+up*sign*.00065+(hi+up)*fb*.0005)*lo/(lo+up+hi)
    g0=e0+(e0/lo-fb*.0005)*hi
    a0=g0+rin*sign*.00005
    if buf:
        a0=v-.17
        e0=(v+sign*.03+up*sign*.00135+(hi+up)*fb*.0005)*lo/(lo+up+hi)
        g0=e0+(e0/lo-fb*.0005)*hi
    if buf==2:
        g0=v+sign*.03+up*sign*.00135
        e0=(v+.03+fb*.0005*hi)*lo/(lo+hi)
    h0=(x/drive+egg*.010)/(1./drive+channel(a0)/.20)
    w=np.column_stack((g0,e0,a0,np.minimum(x,h0)))
    # Slow discharge of SENSOR_ENABLE, against earliest shunt actuation.
    # Current sink to the .4-V clamp with no better than 1mA of drive.
    lf,li,lc=F,inv,c-inv[:,:,0]*1.
    G[:,0,0]+=1./.1
    inv=np.linalg.inv(A+G)
    F=np.einsum('ijk,ikl->ijl',inv,A)
    J[:,0]+=np.maximum(0.,vlow-.10)/.1
    c=np.einsum('ijk,ik->ij',inv,J)
    release={name:np.full(m,1.e3) for name in ('EN','Q','MR','late')}
    stage[:]=1.e3
    for j in range(int(14./dt)):
        if buf:np.minimum(stage,j*dt,out=stage,where=w[:,0]-.030<=.415*(v+.03))
        level=np.where(j*dt<stage,boost,-bL/rin)
        previous_gate=w[:,2]
        limited=advance(w,lf,li,lc,level)
        fast=advance(w,F,inv,c,level)
        w=np.where((limited[:,0]>np.maximum(.10,vlow))[:,None],limited,fast)
        g,e,a,h=w.T
        if buf:
            np.maximum(peak_down,np.abs((np.where(j*dt<stage,bH,0.)-previous_gate)/rin),out=peak_down)
        for flag,p in (('EN',e+.03<.67),('MR',g+.08<.25*2.376),('Q',h>=.22),('late',h>=.3)):
            np.minimum(release[flag],(j+1)*dt,out=release[flag],where=p)
    return dict(early=cross['EN'],off=cross['Q'],separation=cross['EN']-cross['Q'],
           turn=release['Q']-release['EN'],enfall=release['EN'],enrise=cross['firm'],
           riseMr=cross['MR'],fallMr=release['MR'],qt=cross['later'],gg=cross['gate'],
           up_mA=peak_up,down_mA=peak_down,late_gate_V=max_rebound)

# VDD/X, C across SENSOR_GOOD and EN, Q1401 Ciss/Cgd, Q1402
# incremental C, Q1401 threshold/slope, VDD direction, held VOL.
# Followed by independent tilt of EN divider, R204, C1411,
# R1408, gate leakage and EN leakage. ±6% C1411 includes TCC,
# PCB and assembly, despite a 1% initial part.
def cases():
    for line in product((3.11605,3.46),(4.65,5.10),(5.,50.),
            (31.02,47.),((22.,2.),(60.,6.)),(130.,650.),(.8,2.),
            (15.,35.),(-1.,1.),(0.,.4)):
        yield (*line[:4],*line[4],*line[5:])


def trial():
    bases=list(cases())
    for mask in range(8):
        # Six independent binary stresses at every endpoint. Break into
        # deterministic batches for bounded memory use in the matrix solve.
        tails=list(product((-1.,1.),repeat=6))[8*mask:8*(mask+1)]
        yield f'guard-{mask}', [(*a,*z)for a in bases for z in tails], (12.,1.,1500.,33.,47.),1,.010,True
    # Diagnoses distinguish the required placement and signed timing
    # from the raw unbuffered and re-steered controls.
    for label,up,r,c,dc,feed,buf in (
            ('original',20.,4.7,2200.,33.,36.5,0),
            ('passive',14.7,1.,2200.,39.,36.5,0),
            ('prior',12.,1.,1500.,33.,47.,0),
            ('split',12.,1.,1500.,33.,47.,2),
            ('fastEN',12.,1.,1500.,6.,47.,1),
            ('slowEN',12.,1.,1500.,88.,47.,1),
            ('fastDump',12.,1.,220.,33.,18.,1),
            ('slowDump',12.,1.,8200.,33.,47.,1)):
        yield label,bases,(up,r,c,dc,feed),buf,.010,False
    for index,(v,theta,gain) in enumerate(product((3.,3.11605),(2.,2.3,2.6),(.0,5.,15.))):
        trials=[(v,*r[1:7],theta,gain,*r[9:])for r in bases if
                (r[0],r[7],r[8])==(3.46,.8,15.)]
        yield f'weak-{index}',trials,(12.,1.,1500.,33.,47.),1,.010,False


def summarize(tag,rows,args,buf,dt,design):
    q=solve(rows,*args,dt=dt,buf=buf)
    winners={}
    data=[]
    output=[]
    for key,a in q.items():
        j=int((np.argmin if key in ('separation','turn')else np.argmax)(a))
        winners[key]=j
        output.append(rows[j])
    limits=dict(separation=0.,turn=0.,enfall=20.,enrise=10.,riseMr=4.,
                fallMr=.4,up_mA=4.,down_mA=4.,late_gate_V=.15)
    for key,lim in limits.items():
        values=q[key]
        ix=winners[key]
        x=float(values[ix])
        # Penalize timing by a full step at each edge. Check both the
        # first discharge and that it stays discharged at sensor rise.
        guard=x-lim if key in ('separation','turn')else lim-x
        if key in ('separation','turn'):guard-=2*dt
        if key in ('enrise','enfall','riseMr','fallMr'):guard-=dt
        y=rows[ix]
        vals=(*y,*([y[9]]*6)) if len(y)==11 else y
        data.append(dict(test=tag,cases=len(rows),dt_us=dt,location=key,bound=lim,
             worst=x,margin=guard,design=design,within=guard>0.,index=ix,buffer=buf,
             R204_k=args[0],R1407_k=args[1],C1411_pF=args[2],nominal_EN_pF=args[3],
             R1408_k=args[4],**dict(zip(('vdd','X','CG_pF','CE_pF','Q1_Ciss_pF',
             'Q1_Cgd_pF','Q2_Ceq_pF','threshold','g_mS','rail_sign','VOL','tilt_sign',
             'pull_sign','cap_sign','bleed_sign','gate_sign','en_sign'),vals,strict=True))))
    return data,output


def run(dest):
    out=[]
    critical=[]
    for trial_row in trial():
        z,w=summarize(*trial_row)
        out.extend(z)
        if trial_row[-1]:critical.extend(w)
        print(z[0]['test'],len(w),z[0]['cases'],min(r['margin']for r in z))
    critical=list(dict.fromkeys(critical))
    fine=[]
    for step in (.002,.001):
        z,w=summarize(f'refine-{step:g}',critical,(12.,1.,1500.,33.,47.),1,step,True)
        out.extend(z)
        fine.append(z)
    for a,b in zip(*fine,strict=True):
        require(abs(a['worst']-b['worst'])<.015,'step convergence '+a['location'])
    write(dest/'watch-shunt-HOLD.csv',out)
    require(all(i['within']for i in out if i['design']),'gate handoff')
    require(any(not i['within']for i in out if not i['design']),'missing gate aggression')


if __name__=='__main__':run(Path(sys.argv[1]))

