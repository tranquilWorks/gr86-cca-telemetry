"""Attach each experimental Y network to selected 256 U121 loop witnesses."""
from itertools import product
import math, cmath
from dataclasses import replace
from overlay import sim,require,write,choice,network,sweep
from ports import source,select
import numpy as np
import responses
from responses import circuit,gps_loop,loop,installed

def plant(p,s):
    src=choice(s)
    m,c,r,l,meta=network(src,p,s)
    tape=source(src.arm,src.width,src.mode)
    xs=['U1401.12','R906.1','R401.1','R151.1']
    xm=select(tape['+5V'],xs)
    gps=tape['GPS_5V_IN'][1][0,0]
    def part(ff,b,esr,load,fs,tau,gain,delay):
        ct,poly,local,cx,cy,cer,scale,loss,gnss,analog,xn,gn,an,yn,cn,n175,r175,pr,tr,pl,tl,bulk,cr,lp=b
        # Preserve the 256 P/T/FB bucket and its copper scaling. The downstream
        # trial starts at R128.2. The stated power link + U152 switch are shared.
        pins='C140.1 C1401.1 C127.1 C128.1 C131.1 C136.1 R123.1 R128.1'.split()
        grounds='C140.2 C1401.2 C127.2 C128.2 R131.2 R136.2'.split()
        use=8+int(load!=0)
        d=10+use
        matrix=np.zeros((d,d),dtype=complex)
        ks=pins[:-1]+[pins[-1]]*(d-7)
        matrix[:,:]=scale*np.array([[p.r[i,k] for i in ks]for k in ks])
        matrix[:6,:6]+=scale*np.array([[p.plan[i,k]for i in grounds]for k in grounds])
        matrix[4,4]+=p.arm1*scale
        matrix[5,5]+=p.arm2*scale
        matrix[7:,7:]+=.04324 if loss else .03666
        ix=[0,1,2]+[3]*use
        matrix[7:,7:]+=xm[np.ix_(ix,ix)]
        matrix[9,9]+=gps
        matrix[10:,10:]+=p.d('U152.1')*scale+(.182 if loss else .141)
        matrix[10:,10:]+=m[:use,:use]
        diag=np.diag_indices(d)
        loads=[local/2,local/2,ct/2,ct/2,poly/2,poly/2,0.,cx,analog,gnss,*c,0.]
        inv=np.array([1.e6/u if u else 0. for u in loads[:d]])
        resist=[2*pr,2*pr,2*tr,2*tr,esr,esr,2505.8,.003,.003+(1.06 if loss else .94),
                  .003+(.05 if loss else .001),*r,1./load if load else 0.]
        matrix[diag]+=resist[:d]
        ns=[pl,pl,2*tl,2*tl,lp,lp,0.,xn,an,gn,2.,n175,.7,.7,.7,2.,2.,s.L411*1000.,0.]
        ind=np.diag(1.e-9*np.array(ns[:d]))
        ind[10:,10:]+=yn*1.e-9
        one=np.ones(d,dtype=complex)
        def block(z):
            b=matrix+ind*z
            b[diag]+=inv/z
            b[6,6]+=1./(1e-4+z*ff*1e-12)
            i=np.linalg.solve(b,one)
            trans=2*math.pi*15.46*gain*(1+1/(z*tau*1e-6))*cmath.exp(-z*delay/fs)/(1+z/(math.pi*fs))
            return sum(i),trans*i[6]*2505.8
        return block
    return part

def run(dest):
    rows=[]
    defs=list(gps_loop.probes('80'))
    require(len(defs)==4,'driver count')
    probes=[sweep(label,tag,n)for label in ('pair','solo','film','fine','single','upper')
            for tag,n in [('life',300),('aged',370)]]
    probes.extend([replace(sweep('pair','life',n),name='pair_bulk_'+str(int(v))+'_'+str(n),
                   bulkY=v,esrY=e) for n in (300,370) for v,e in [(376.,.04),(564.,.001)]])
    orig=loop.plant
    try:
        for s in probes:
            prefix=sim.prepare(s,dest/'comparison',False)
            p=sim.input_tps.ports(prefix,'hot')
            loop.plant=plant(p,s)
            for (driver,index),load in product(defs,(-.15,.0,.15)):
                tag,ff,b,leg,_,fs,tau,gain,delay=circuit.grid()[index]
                require(tag=='connected' and len(b)==24,'controller input')
                bank=list(b)
                bank[3:6]=[s.xcap,s.bulkY,s.ycer]
                bank[14]=s.c175
                bank[16]=.055
                args=(ff,tuple(bank),leg,load,fs,tau,gain,delay)
                row=loop.measure(*args)
                row['RHP_at_plus6dB']=loop.contour(loop.plant(*args),fs,scale=10**.3)[1]
                rows.append(dict(name=s.name,driver=driver,index=index,ESR162_mOhm=s.esrY*1000.,
                        upper_C175_nH=bank[15],R415_ohm=s.R415,C408_uF=s.C408,C411_uF=s.C411,
                        eps_G=load,within=installed.passes(row),**row))
    finally:loop.plant=orig
    write(dest/'loop-HOLD.csv',rows)
    return rows

if __name__=='__main__':
    import sys
    from pathlib import Path
    out=Path(sys.argv[1])
    out.mkdir(parents=True,exist_ok=True)
    data=run(out)
    print(len(data),sum(r['within']for r in data))
    print(min(r['PM_deg']for r in data),min(r['clockwise_dB']for r in data if r['clockwise_dB']),max(r['fc_over_fsw']for r in data))
