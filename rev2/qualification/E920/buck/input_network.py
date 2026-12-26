"""Physical path limits and a multiport AC model without radial reduction."""
import cmath
import csv
from functools import lru_cache
from itertools import product
import math
import multiprocessing as mp
import os
from pathlib import Path
import sys
import numpy as np
from inlet import HERE,require,write
import installed
import loop
import terminal_ac


def table(folder,key):
    with (folder/('pwm-'+key+'-HOLD.csv')).open()as f:
        return list(csv.DictReader(f))


class Ports:
    def __init__(self,folder,label):
        # Refuse a scratch route extract from another PCB before
        # consuming its AC or time-domain terminal matrix.
        with (HERE.parent/'thermal/geometry-HOLD.csv').open()as f:
            geometry,=csv.DictReader(f)
        native,=table(folder,'native')
        require(native['geometry']==geometry['filled_K9_copper_sha256'],
                'terminal geometry differs from issued thermal copper')
        self.label=label
        volts=[q for q in table(folder,'terminals') if q['case']==label]
        self.r={(q['port1'],q['port2']):float(q['mOhm'])*.001 for q in volts}
        require(len(self.r)==len(volts)==176,'terminal count')
        # Run the transfer against the most distant VIN pin first.
        # Keep the other two independent through-port measurements.
        self.positive=('U151.1','U151.2','U151.16')
        self.vin=max(self.positive,key=self.d)
        # Retain the larger measured self-return between the two pitches.
        # For the AC network solve, use one complete matrix to preserve PSD.
        ground=table(folder,'returns')
        self.plan={(q['port1'],q['port2']):float(q['mOhm'])*.001 for q in ground
                   if float(q['pitch_mm'])==.10}
        self.high={q['port1']:max(float(a['mOhm'])*.001 for a in ground if
                a['port1']==a['port2']==q['port1'])for q in ground}
        require(len(self.plan)==137 and len(self.high)==17,'return probes')
        self.arm1=self.r['R131.1','R131.1']
        self.arm2=self.r['R136.1','R136.1']

    def d(self,a):
        return self.r[a,a]

    def distance(self,a,b):
        return self.d(a)+self.d(b)-2*self.r[a,b]

    def y(self,full=False):
        a,b,c,d,e='C162.1','C175.1','C151.1',self.vin,'R176.1'
        z=self.r
        return dict(common=z[a,d],toBulk=z[a,a]-z[a,d]+(self.high['C162.2'] if full else 0),
                toFork=z[b,d]-z[a,d],toRemote=z[b,b]-z[b,d]+z[e,e]+(self.high['R176.2'] if full else 0),
                toHF=z[c,d]-z[b,d],toLocal=z[c,c]-z[c,d]+(self.high['C151.2'] if full else 0),
                toLoad=z[d,d]-z[c,d])

    def values(self):
        r,d=self.r,self.d
        h=self.high
        path=self.distance
        def row(name,value,minimum,maximum,unit='mOhm'):
            return dict(matrix=self.label,path=name,value=value,unit=unit,minimum=minimum,maximum=maximum,
                      spare=min(value-minimum,maximum-value),within=minimum<=value<=maximum)
        t,p,q,s,a,f='R128.1 C140.1 C1401.1 C128.1 C127.1 R123.1'.split()
        x,gn,o,g='R151.1 R401.1 U1401.12 R906.1'.split()
        yield row('P to T',d(t)*1e3,0,2.5)
        yield row('P bypass 140',d(p)*1e3,0,1.1*1.29275)
        yield row('P bypass 1401',d(q)*1e3,0,1.1*1.22232)
        yield row('P bypass shared',r[p,q]*1e3,0,1.1*.8973)
        yield row('feedback feed',d(f)*1e3,0,1.1*98.07672)
        yield row('feedback at 400uA',d(f)*400,0,1.1*98.07672*.4,'uV')
        mutual=r[x,gn]
        tx=d(t)-r[t,s]+mutual
        yield row('T to X upper',43.24+tx*1e3,36.66,45.34)
        yield row('T to X lower',36.66+tx*1e3,36.66,45.34)
        yield row('X mutual',mutual*1e3,0,1.5)
        yield row('X sensor',d(o)*1e3,10,110)
        for analog in (.94,.96,1.06):
            yield row('analog plus '+str(analog),analog+d(g),.96,1.10,'ohm')
        route=d(gn)+d('U403.1')
        yield row('X to GPS',route*1e3,0,55.5)
        yield row('U403 to U401 feed',d('U401.1')*1e3,0,35)
        yield row('U403 to U401 loop',(d('U401.1')+h['U401.3'])*1e3,0,35)
        gps=4.90-.030-.93*(d(t)+.04324+mutual)-.055*(.05+route)
        yield row('U403 DC',gps,4.80,5.50,'V')
        feed=d(x)-mutual+d('U152.1')+d(self.vin)
        for riso in (141,182):
            yield row('X to Y plus '+str(riso),riso+feed*1e3,141,230)
        for cap,ret,link in (('C131.1','R131.2',self.arm1),('C136.1','R136.2',self.arm2)):
            arms=path(a,cap)+h[ret]+link
            for device in (44.18,73.82,91.):
                yield row(cap+' with '+str(device),device+arms*1e3,44.18,98)
            yield row(cap+' ESR+joints budget',98-49.82-arms*1e3,24,98)
        branch=path(self.vin,'C175.1')+d('R176.1')+h['R176.2']
        for device in (31.02,34.98,55.,59.):
            yield row('Y remote plus '+str(device),device+branch*1e3,35,65)
        yield row('C175 ESR+joints budget',65-34.98-branch*1e3,0,65)
        # A local diagnostic for the reservoir. Preserve the independent
        # 1..80 mOhm part sweep, without deducting the interconnect twice.
        yield row('C162 positive and return',(path(self.vin,'C162.1')+h['C162.2'])*1e3,0,20)

        for endpoint in ('C408','C411','U405'):
            probe=d('R415.1')+d(endpoint+'.1')+h[endpoint+'.2']
            yield row('R415 to '+endpoint,3.3*1.08+probe,3.,3.7,'ohm')
            yield row('R415 joints to '+endpoint,1.e3*(3.7-3.3*1.08-probe),0.,136.)
        yield row('C411 feed and distal return',(path('C408.1','C411.1')+
            h['C408.2']+h['C411.2'])*1.e3,0.,60.)
        for pin in self.positive:
            yield row('Y worst feed '+pin,1.e3*(feed-d(self.vin)+d(pin))+182.,141.,230.)

    def plant(self,ff,bank,esr,load,fs,tau,gain,delay):
        ct,poly,local,cx,cy,cer,scale,loss,gps,ana,xn,gn,an,yn,cn,n175,r175,pr,tr,pl,tl,bulk,cr,lp,c408,r415,esr408=bank
        # Optional independent distal GNSS parameters for the directed
        # challenge. Preserve the original common-cap grid.
        c411,esr411,l411=getattr(self,'extra_gps',(c408,esr408,16.))
        # Paths follow source to leaf. An unconnected stage has no leaf
        # and therefore no net port current. Maintain the exact FB probe.
        root='R128.1'
        xy='R151.1'
        names=[('C140.1',),('C1401.1',),('C127.1',),('C128.1',),('C131.1',),('C136.1',),('R123.1',),
               (root,'U1401.12'),(root,'R906.1'),(root,'R401.1')]
        gnd=['C140.2','C1401.2','C127.2','C128.2','R131.2','R136.2',None,None,None,None]
        if load is not None:
            names.extend([(root,xy,n) for n in ('C151.1','C175.1','C162.1')])
            names.extend([(root,xy,'R415.1',n)for n in ('C408.1','C411.1')])
            gnd.extend(['C151.2','R176.2','C162.2','C408.2','C411.2'])
            if load:
                names.append((root,xy,self.vin))
                gnd.append(None)
        count=len(names)
        copper=np.zeros((count,count))
        for i,a in enumerate(names):
            for j,b in enumerate(names):
                copper[i,j]=sum(self.r[p,q] for p,q in zip(a,b))+self.plan.get((gnd[i],gnd[j]),0.)
        copper[4,4]+=self.arm1
        copper[5,5]+=self.arm2
        copper[9,9]+=self.d('U403.1')
        if load is not None:
            copper[10:,10:]+=self.d('U152.1')
            copper[11,11]+=self.d('R176.1')
        require(np.linalg.eigvalsh(copper).min()>0,'nonpositive passive terminal matrix')
        R=(copper*scale).astype(complex)
        R[7:,7:]+=.04324 if loss else .03666
        R[10:,10:]+=.182 if loss else .141
        R[13:15,13:15]+=r415
        one=np.ones(count,dtype=complex)
        diag=np.diag_indices(count)
        c=[local/2,local/2,ct/2,ct/2,poly/2,poly/2,0.,cx,ana,gps,cer,cn,cy,c408,c411,0.]
        inv=np.array([1e6/u if u else 0. for u in c[:count]])
        r=[2*pr,2*pr,2*tr,2*tr,esr,esr,2505.8,.003,.003+(1.06 if loss else .94),
                 .003+(.05 if loss else .001),cr,r175,bulk,esr408,esr411,1/load if load else 0.]
        R[diag]+=r[:count]
        inductance=[pl,pl,2*tl,2*tl,lp,lp,0.,xn,an,gn,.7,n175,2.,2.,l411,0.]
        L=np.diag(np.array(inductance[:count])*1e-9)
        L[10:,10:]+=yn*1e-9
        def block(s):
            # Unit voltage at L121.2. Norton current sums to the driving
            # admittance. Physical divider current times 2505.8 gives FB.
            z=R+L*s
            z[diag]+=inv/s
            z[6,6]+=1/(1e-4+s*ff*1e-12)
            currents=np.linalg.solve(z,one)
            control=2*math.pi*15.46*gain*(1+1/(s*tau*1e-6))*cmath.exp(-s*delay/fs)/(1+s/(math.pi*fs))
            return sum(currents),control*currents[6]*2505.8
        return block


@lru_cache(maxsize=None)
def grid():
    return tuple(terminal_ac.cases())


@lru_cache(maxsize=12)
def ports(folder,label):
    return Ports(folder,label)


def ac_case(task):
    folder,label,index,stress=task
    p=ports(folder,label)
    tag,ff,b,esr,g,fs,tau,gain,delay=grid()[index]
    b=list(b)
    if label!='hot':b[6]=1.
    if stress=='old-C139':ff=68.
    if stress=='excess-ESR':esr=.130
    if stress=='remote-under':b[16]=.003
    # Separate C151+C152 from the old direct 1 uF. The C408 path is
    # now taken through an independent 3R3 resistor down to its actual
    # ground return. Cross both resistor/capacitance assignments.
    require(b[5] in (8.127,36.2232),'inherited direct ceramic')
    lo=b[5]==8.127
    b[5]=7.777 if lo else 34.6632
    other=stress=='swapped-C408'
    c408=7.7 if lo!=other else 34.32
    r415=3.036 if bool(b[7])!=other else 3.564
    esr408=.002 if lo==other else .120
    b=tuple(b)+(c408,r415,esr408)
    args=(ff,b,esr,g,fs,tau,gain,delay)
    prior=loop.plant
    try:
        loop.plant=p.plant
        row=loop.measure(*args)
        row['RHP_at_plus6dB']=loop.contour(p.plant(*args),fs,scale=10**.3)[1]
    finally:
        loop.plant=prior
    return dict(matrix=label,index=index,kind=tag,stress=stress,copper=b[6],high_leg=b[7],
                C175_R=b[16],direct_uF=b[5],C408_uF=c408,R415=r415,ESR408=esr408,**row,within=installed.passes(row))


def studies(folder):
    for n in range(len(grid())):
        yield folder,'hot',n,'base'
        if grid()[n][0]=='connected':
            yield folder,'hot',n,'swapped-C408'
    # Match extreme phase, gain and frequency in the prior AC study
    # and representative interior points to the independent meshes.
    probes=set(range(0,len(grid()),23))
    with (HERE/'terminal-ac-HOLD.csv').open()as f:
        reference=list(csv.DictReader(f))
    require(len(reference)==len(grid())==2752,'unchanged AC set')
    for tag in ('low','high','connected'):
        sample=[r for r in reference if r['case']==tag]
        for key,sign in (('PM_deg',1),('clockwise_dB',1),('fc_over_fsw',-1)):
            for r in sorted((q for q in sample if q[key]),key=lambda q:sign*float(q[key]))[:12]:
                probes.add(int(r['index']))
    for tag,stress in (('fine','base'),('shift','base'),('cold','base'),
                       ('hot','excess-ESR'),('hot','old-C139'),('hot','remote-under')):
        for n in sorted(probes):
            yield folder,tag,n,stress


def produce(folder):
    require(sys.version_info[:3]==(3,13,5)and np.__version__=='2.2.4','CAM versions')
    budgets=[]
    for tag in ('hot','fine','shift','cold'):
        budgets.extend(ports(folder,tag).values())
    write(folder/'pwm-budgets-HOLD.csv',budgets)
    print('terminal checks',len(budgets),'adverse',sum(not q['within']for q in budgets))
    tasks=list(studies(folder))
    with mp.get_context('fork').Pool(min(int(os.environ.get('SD_JOBS','2')),4))as pool:
        data=pool.map(ac_case,tasks,chunksize=8)
    write(folder/'pwm-network-HOLD.csv',data)
    for stress in sorted({row['stress'] for row in data}):
        q=[a for a in data if a['stress']==stress]
        print(stress,len(q),sum(not a['within'] for a in q),min(a['PM_deg'] for a in q),
              min(a['clockwise_dB'] for a in q if a['clockwise_dB'] is not None))


if __name__=='__main__':
    produce(Path(sys.argv[1]))
