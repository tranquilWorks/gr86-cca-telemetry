"""Second assembly of the pad equations and small-signal driving-point tests."""
from io import StringIO
from pathlib import Path
import subprocess,os
import numpy as np
from overlay import (HERE,plan,sim,choice,network,require,write,PORTS)

def states(z,c,r,l,rs,g):
    # With drive held still, a falling input voltage increases converter draw.
    # Solve i_8 = -g v_8, D*di/dt = -vc - (Z+diag(r))i, C*dvc/dt = i.
    m=z+rs
    denom=1.-g*m[8,8]
    require(denom>0.,'singular constant power port')
    a=m[:8,:8]+np.diag(r)+g*np.outer(m[:8,8],m[8,:8])/denom
    fast=np.where(l>0)[0]
    dc=np.where(l==0)[0]
    x=np.eye(8+len(fast))
    i=np.empty_like(x[:8])
    i[fast]=x[8:]
    i[dc]=-np.linalg.solve(a[np.ix_(dc,dc)], x[dc]+a[np.ix_(dc,fast)]@i[fast])
    vdot=i/c[:,None]
    didt=-(a[fast]@i+x[fast])/l[fast,None]
    poles=np.linalg.eigvals(np.vstack((vdot,didt)))
    require(np.max(poles.real)<-1e-7,'unstable passive network')
    return -1./max(poles.real),max(abs(poles.imag))/2./np.pi

def ac(s,model):
    z,c,r,l,a=model
    # Preserve copper and C ESR independently. The 256 switching-voltage
    # source is held still only for this local driving-point experiment.
    f=np.r_[np.geomspace(.0001,20.,665),.44,.56,.57,1.09]
    p=2j*np.pi*f[:,None]
    for rs in (.142,.211245768,.26):
        m=z+rs
        v=r+1./(p*c)+p*l
        net=m[None,:8,:8]+v[:,:,None]*np.eye(8)[None,:,:]
        j=-np.linalg.solve(net,np.broadcast_to(m[:8,8,None],(len(f),8,1)))[:,:,0]
        z151=m[8,8]+j@m[8,:8]
        z405=m[9,8]+j@m[9,:8]
        # Independent active power from board, ESR and upstream loss.
        curr=np.column_stack((j,np.ones(len(f)),np.zeros((len(f),2))))
        watts=(curr.conj()*(curr@m)).sum(axis=1)+np.abs(j)**2@r
        require(abs(watts-z151.real).max()<1e-11,'driving impedance loss')
        g=.662*3.46/(.8*4.55**2)
        loop=z151*g
        t0,peak=states(z,c,r,l,rs,0.)
        t1,peak1=states(z,c,r,l,rs,g)
        domain=(f>=.10) & (f<=2.0)
        ik=np.where(domain)[0][np.argmax(np.abs(z151[domain]))]
        yield dict(name=s.name,source_ohm=rs,load_siemens=g,dc_limit=m[8,8],
             loss_error=abs(watts-z151.real).max(),maximum_return=abs(loop).max(),
             min_distance=abs(1.-loop).min(),tau_us=t0,tau_load_us=t1,
             mode_MHz=peak,mode_load_MHz=peak1,local_peak_Hz=f[ik]*1e6,
             local_peak_mOhm=abs(z151[ik])*1e3,remote_at_peak_mOhm=abs(z405[ik])*1e3,
             **{'kHz_'+str(int(round(x*1e3)))+'_mOhm':1000.*abs(zi)
                for x,zi in zip(f[-4:],z151[-4:],strict=True)})

def probes(m,s):
    z,c,r,l,_=m
    # Alternating signs, h changes, the same h twice, open and clamped sources.
    v=np.array([4.025,4.06,4.025,4.08,4.03,3.66,3.68,3.71])
    j=np.array([-.05,-.09,-.21,-.12,-.02,.02,.01,-.14])
    sequence=[(.01,.405,.024,4.12,-.1,.930),(.01,.92,.500,4.15,-.1,.930),
              (.0075,.021,.000,4.855,-.1,.930),(.00375,.601,.005,2.6,-.10,.625),
              (.002,-.13,0.,4.5,-.01,.065),(.002,.23,.525,5.1,-.100,.480),
              (.025,.82,.500,3.8,0.,0.),(.025,.73,.525,4.,-.01,.930),
              (.0075,.13,.012,4.08,-.100,.93),(.025,-.16,0.,3.93,-.02,.93),
              (.1,.58,.036,4.30,-.10,.93),(.025,.031,.005,3.93,-.10,.930)]
    inputs=[str(len(sequence))]
    for arr in (z,c,r,l,v,j):
        inputs.append(' '.join(format(float(x),'.17g') for x in arr.flat))
    inputs.append(str(s.quiescent))
    answers=[]
    clamp=[0,0,0]
    for h,d,gps,src,lo,hi in sequence:
        rs=.212
        total=d+gps
        inputs.append(' '.join(map(str,(h,total,gps,rs,src,lo,hi))))
        q=np.array([d,min(gps,s.quiescent),max(0.,gps-s.quiescent)])
        a=np.empty((9,9))
        a[:8,:8]=z[:8,:8]+np.diag(r+h/c+l/h)
        a[:8,8]=-1.
        a[8,:8]=1.
        a[8,8]=1./rs
        rhs=np.r_[-v+l*j/h-z[:8,8:]@q,src/rs-total]
        u=np.linalg.solve(a,rhs)
        demand=(src-u[-1])/rs
        current=np.clip(demand,lo,hi)
        if demand!=current:
            a[8,8]=0.
            rhs[8]=current-total
            u=np.linalg.solve(a,rhs)
            clamp[0 if demand<lo else 2]+=1
        else:clamp[1]+=1
        j=u[:8]
        load=np.r_[j,q]
        v=v+h*j/c
        answers.append(np.r_[u[-1],current,j.sum(),u[-1]-z[8:]@load,v,load])
    return '\n'.join(inputs),np.array(answers),clamp

def run(dest):
    test=dest/'compare'
    subprocess.run([os.environ.get('CXX','g++'),'-O3','-std=c++17','-ffp-contract=off','-Wall','-Wextra','-Werror',
                    HERE/'testbridge.cpp','-o',test],check=True)
    choices=[]
    seen=set()
    freq=[]
    groups=[]
    for s in plan():
        prefix=sim.prepare(s,dest/'comparison',False)
        p=sim.input_tps.ports(prefix,s.foil)
        m=network(choice(s),p,s)
        key=tuple(a.tobytes() for a in m[:4])+(s.quiescent,)
        if key in seen:continue
        seen.add(key)
        groups.append((s.name,*probes(m,s)))
        freq.extend(ac(s,m))
    payload=str(len(groups))+'\n'+'\n'.join(g[1]for g in groups)+'\n'
    result=subprocess.run([test],input=payload,capture_output=True,text=True,check=True)
    measured=np.loadtxt(StringIO(result.stdout))
    i=0
    for name,_,expected,clamp in groups:
        actual=measured[i:i+len(expected)]
        i+=len(expected)
        err=abs(actual-expected)
        kcl=abs(actual[:,1]-actual[:,-11:].sum(axis=1))
        require(err.max()<1e-9 and kcl.max()<1e-9 and min(clamp)>0,'MNA agreement')
        choices.append(dict(name=name,states=len(expected),lower=clamp[0],linear=clamp[1],upper=clamp[2],
                    max_V=float(err[:,[0,*range(3,14)]].max()),max_A=float(err[:,[1,2,*range(14,25)]].max()),
                    KCL_A=kcl.max()))
    require(i==len(measured),'bridge size')
    write(dest/'bridges-HOLD.csv',choices)
    write(dest/'ac-HOLD.csv',freq)
    return choices,freq
