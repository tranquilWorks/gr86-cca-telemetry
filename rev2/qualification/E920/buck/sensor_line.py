"""Excitation bypasses at their two physical nodes.

A driven converter current, separate local ceramics and an imposed source at
R128.2. Voltages and branch currents are significant diagnostics. This linear
model cannot predict U1401's internal switching or protect against a source
that violates the upstream floor. Use real waveforms before release.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
from itertools import product
import json,sys,csv,subprocess,os,math
from inlet import HERE,require
from run_filter import consume

PINS=('U1401.12','C1408.1','C1402.1')
BANK=((3.5,3.5),(4.7,3.5),(4.7,10.),(7.,3.5),(10.,10.),(14.7,14.7),(2.,2.),(3.5,14.7))
RC=((.001,.20),(.003,.10),(.012,.8),(.030,2.))
CMODE=('structural','direct','split','paired','penalty')


def read(tag):
    with (HERE/('sensor-line-'+tag+'-HOLD.csv')).open()as f:
        return list(csv.DictReader(f))


def mesh(b):
    import numpy as np
    import input_board as board
    with TemporaryDirectory()as work:
        solver=Path(work)/'matrix'
        subprocess.run([os.environ.get('CXX','g++'),'-O3','-std=c++17','-ffp-contract=off',
                        str(HERE.parent/'design'/'foil.cpp'),'-o',solver],check=True)
        for case,temp,corner,w,h,origin in (('cold',-40,False,1.,.04,0.),
                 ('hot',125,True,.8,.04,0.),('fine',125,True,.8,.032,.25)):
            stack='7628B' if corner else 'nominal'
            board.WIDTH=w
            matrix,info=board.resistance(solver,b,'+5V','R128.2',PINS,h=h,temp=temp,
                      corner=corner,stack=stack,offset=origin)
            roots=['R128.2',*PINS]
            routes={x:board.path_graph(b,stack,corner,'+5V',x)for x in roots}
            require(all(all(y in routes[x]for y in roots)for x in roots),'unconnected HF model')
            for i,x in enumerate(PINS):
                ref=routes[roots[0]][x]
                for j,y in enumerate(PINS):
                    dxy=routes[x][y]
                    # Transfer L from the three differences, positive paths
                    # only. Explicit additional package and return below.
                    mutual=(ref[0]+routes[roots[0]][y][0]-dxy[0])*.5
                    yield dict(case=case,from_pin=x,to_pin=y,temp_C=temp,h=h,offset=origin,
                        width=w,mOhm=float(matrix[i,j]),image_nH=mutual,r128_mm=ref[1],
                        path_mm=dxy[1],between_nH=dxy[0],residual_A=float(info[i,1]))
            print('Excitation line',case,matrix.diagonal().round(5),flush=True)


def coefficients(rows,case):
    import numpy as np
    def load(k):
        tab={(r['from_pin'],r['to_pin']):float(r[k])for r in rows if r['case']==case}
        mat=np.array([[tab[x,y]for y in PINS]for x in PINS])*.001
        require(abs(mat-mat.T).max()<1.e-5,'line reciprocity')
        return (mat+mat.T)*.5
    return load('mOhm'),load('image_nH')


class Network:
    # microseconds, microhenries, microfarads, ohms. Positive current
    # is from +5V into the IC or a charging capacitor, never both.
    def __init__(self,mat,caps,res,scale,local=None):
        import numpy as np
        r,l=mat
        # A second shared return term, independent loss and ESL on
        # each bypass. Source and ground ideal in structural control.
        i=np.array([0.,res[0],res[0]])
        j=np.array([0.,res[1],res[1]])*.001
        if local is not None:
            # Hypothetical local part with its own ESR/ESL, sharing the
            # entire upstream path to the regulator input terminal.
            a=np.ix_([0,1,2,0],[0,1,2,0])
            r,l=r[a],l[a]
            caps=(*caps,local[0])
            i=np.append(i,local[1])
            j=np.append(j,.001*local[2])
        self.n=len(caps)
        mult={'direct':.5,'structural':1.,'split':1.,'paired':1.5,'penalty':2.5}[scale]
        g=0. if scale in ('structural','direct')else .005
        m=0. if not g else .0005
        self.R=r+np.diag(i)+g
        self.L=mult*l+np.diag(j)+m
        for a in (self.R,self.L):require(np.linalg.eigvalsh(a).min()>0,'positive line matrices')
        self.c=np.array(caps)
        r,l=self.R,self.L
        self.d=np.linalg.inv(l[1:,1:])
        self.F=np.block([[-self.d@r[1:,1:],-self.d],[np.diag(1./self.c),np.zeros((self.n,self.n))]])
        self.z,self.B=np.linalg.eig(self.F)
        self.ib=np.linalg.inv(self.B)
        require(self.z.real.max()<0.,'network passivity')
        self.mode=scale
    def spectral(self,f):
        import numpy as np
        q=2j*np.pi*f[:,None,None]
        z=self.R+self.L*q
        den=z[:,1:,1:]+np.diag(1./self.c)/q
        ic=np.linalg.solve(den,z[:,1:,0:1])[:,:,0]
        zd=z[:,0,0]-np.sum(z[:,0,1:]*ic,axis=1)
        h=1.-ic.sum(axis=1)
        require(np.min(zd.real)>-1.e-9,'negative driving resistance')
        return np.abs(zd),np.abs(h)
    def segment(self,state,t,a,b,target):
        import numpy as np
        # Exact particular solution for an affine current ramp plus the
        # passive linear homogeneous solution. Local series C states
        # and branch currents are continuous at the piece boundaries.
        slope=(b-a)/t
        current=a+slope*target
        r,l=self.R,self.L
        p=-self.c*r[1:,0]*slope
        q=-r[1:,0]*a-l[1:,0]*slope-r[1:,1:]@p
        particular=np.r_[p,q]
        mode=self.ib@(state-particular)
        time=np.exp(self.z[:,None]*target)
        d=(self.B@(mode[:,None]*time)).real
        n=self.n
        d[n:]-=r[1:,0:1]*slope*target
        d+=particular[:,None]
        di=-self.d@(r[1:,1:]@d[:n]+d[n:]+r[1:,0:1]*current+l[1:,0:1]*slope)
        delta=-r[0,0]*current-l[0,0]*slope-r[0,1:]@d[:n]-l[0,1:]@di
        feed=current+d[0]+d[1]
        if n==3:feed=feed+d[2]
        return d[:,-1],delta,feed,current
    def step(self,points,cycle=False,fine=1):
        import numpy as np
        start=np.zeros(2*self.n)
        if cycle:
            for t,a,b in points:start,*_=self.segment(start,t,a,b,np.array([t]))
            transition=(self.B@np.diag(np.exp(self.z*sum(q[0]for q in points)))@self.ib).real
            start=np.linalg.solve(np.eye(2*self.n)-transition,start)
        baseline=start.copy()
        out=[]
        for t,a,b in points:
            times=np.linspace(0.,t,1+fine*(96 if cycle else min(5000,128+int(t*220))))
            start,*q=self.segment(start,t,a,b,times)
            out.append(np.array(q))
        if cycle:require(abs(start-baseline).max()<1.e-8,'phase closure')
        delta,feed,chip=np.hstack(out)
        return dict(low=4.84+delta.min(),high=5.10+delta.max(),
            ripple_mV=(delta.max()-delta.min())*1.e3,lead_A=feed.max(),
            reverse_A=min(0.,feed.min()),chip_A=chip.max())


def transients(net):
    # Abrupt 0.48 A stand-ins and longer plateaus compare input slew.
    # The literal 1-us threshold is a moving charge limit, independent
    # of any assumption that a period is an integer fraction thereof.
    for edge,width in ((.020,1.),(.020,5.),(.50,5.),(15.,20.)):
        peak=.480
        y=net.step(((edge,0.,peak),(width,peak,peak),(edge,peak,0.),(25.,0.,0.)))
        yield dict(exposure='pulse',rate=edge,duration_us=width,cycle_A=peak,
                  sliding_A=peak,step_guard=0.,**y)
    for freq,mean,duty,hyp in product((2.1,2.5,2.7),(.14,.476064),(.10,.36),(.70,)):
        # Triangular inductor ripple in a continuously supplied boost
        # interval. Exact worst sliding charge uses the residual p cycles
        # nearest the apex after discarding complete cycles.
        pp=4.65*duty/(freq*hyp)
        a=mean-.5*pp
        b=mean+.5*pp
        p=freq-int(freq)
        peak=mean+pp*p*(1.-p)/(2.*freq)
        q=net.step(((duty/freq,a,b),((1.-duty)/freq,b,a)),True)
        yield dict(exposure='boost',rate=freq,duration_us=duty/freq,cycle_A=mean,
              sliding_A=peak,step_guard=duty,**q)


def solve(rows):
    import numpy as np
    f=np.logspace(-3,2.3,2304)
    zlist=[];trials=[]
    for case in ('cold','hot','fine'):
        t=coefficients(rows,case)
        for caps,res,scale in product(BANK,RC,CMODE):
            net=Network(t,caps,res,scale)
            z,h=net.spectral(f)
            idx=np.where((z[1:-1]>z[2:])&(z[1:-1]>z[:-2]))[0]+1
            m=idx[z[idx].argmax()] if idx.size else 0
            hf=(f>=2.1)&(f<=2.7)
            base=dict(case=case,C1408=caps[0],C1402=caps[1],ESR=res[0],ESL=res[1],model=scale)
            zlist.append(dict(**base,HF_peak_ohm=z[hf].max(),HF_max=h[hf].max(),
               peak_ohm=z[m],peak_MHz=f[m],max_amp=h.max(),max_MHz=f[h.argmax()],
               near_spare_uF=caps[0]-4.7,total_spare_uF=sum(caps)-4.7,peaks=len(idx)))
            if scale in ('structural','paired') and case!='fine':continue
            for q in transients(net):
                v=q['low']-4.68
                g=.480-q['sliding_A']
                trials.append(dict(**base,**q,vin_guard_V=v,window_guard_A=g,vin_ok=v>=0.,
                                within=v>=0. and g>=0.))
        print('Excitation AC/transient',case,len(zlist),len(trials),flush=True)
    return zlist,trials


def inspect(rows,z,t):
    layouts={'cold':(-40.,.04,0.,1.),'hot':(125.,.04,0.,.8),'fine':(125.,.032,.25,.8)}
    meshset={(x['case'],x['from_pin'],x['to_pin']):x for x in rows}
    require(len(rows)==len(meshset)==27 and set(meshset)==set(product(layouts,PINS,PINS)),
            'line transfer grid')
    for k,x in meshset.items():
        a,b,c=k
        f=lambda u:float(x[u])
        require(tuple(f(u) for u in ('temp_C','h','offset','width'))==layouts[a] and
                abs(f('residual_A'))<1.e-8 and 0.<f('mOhm')<100. and
                abs(f('mOhm')-float(meshset[a,c,b]['mOhm']))<.01 and
                min(f('r128_mm'),f('path_mm'),f('between_nH'))>=0.,'line extraction')
        if b==PINS[0] and c!=b:
            require((f('path_mm')<4.)==(c==PINS[1]),'near vs far pad')
    def design(x):
        return x['case'],(float(x['C1408']),float(x['C1402'])), \
             (float(x['ESR']),float(x['ESL'])),x['model']
    configs=set(product(layouts,BANK,RC,CMODE))
    require(len(z)==len(configs)and {design(q)for q in z}==configs,'line AC grid')
    for x in z:
        f=lambda k:float(x[k])
        require(abs(f('total_spare_uF')+4.7-f('C1408')-f('C1402'))<1.e-6 and
           abs(f('near_spare_uF')+4.7-f('C1408'))<1.e-6 and
           .001<=f('peak_MHz')<200. and f('peak_ohm')>0. and
           f('HF_peak_ohm')>0.,'line response')
    keys=set()
    for x in t:
        f=lambda k:float(x[k])
        k=design(x)
        require(k in configs and (k[3]not in ('structural','paired')or k[0]=='fine'),
              'transient scope')
        a=f('cycle_A')
        if x['exposure']=='boost':
            h=f('rate')
            d=f('step_guard')
            phase=h-int(h)
            a+=4.65*d*phase*(1.-phase)/(1.40*h*h)
        else:require(x['exposure']=='pulse' and a==.48,'pulse')
        v=f('low')-4.68
        keys.add((k,x['exposure'],f('rate'),f('duration_us'),f('cycle_A')))
        require(abs(a-f('sliding_A'))<1.e-7 and abs(.480-a-f('window_guard_A'))<1.e-7
           and abs(v-f('vin_guard_V'))<1.e-7 and x['vin_ok']==str(v>=0.) and
           x['within']==str(v>=0. and a<=.48)and 0.<f('low')<f('high')and
           abs((f('high')-f('low')-.26)*1000.-f('ripple_mV'))<2.e-5,
           'rail and charge guards')
    require(len(t)==len(keys)==5632 and all(q['vin_ok']=='True'for q in t)
          and sum(q['within']=='False'for q in t)==2112,'coupled controls')


def check():
    m,z,t=map(read,('matrix','impedance','activity'))
    inspect(m,z,t)
    for row,col,flip in ((m[0],'width','.95'),(z[0],'total_spare_uF','9.'),
                (t[0],'vin_ok','False'),(t[0],'sliding_A','.479')):
        old=row[col]
        row[col]=flip
        try:inspect(m,z,t)
        except ValueError:pass
        else:require(False,'accepted line mutation '+col)
        finally:row[col]=old
    print('Excitation bypasses',len(z),'impedances',len(t),'waveforms with retained misses')


def run(geom,update=False):
    import input_board as board
    board.artwork.toolcheck()
    rows=list(mesh(json.loads(geom.read_bytes())))
    consume('line-matrix',rows,update)
    z,t=solve(read('matrix'))
    consume('line-impedance',z,update)
    consume('line-activity',t,update)
    check()


if __name__=='__main__':
    require(len(sys.argv)in(2,3) and (len(sys.argv)==2 or sys.argv[2]=='--write'),'usage')
    run(Path(sys.argv[1]),len(sys.argv)==3)
