"""A separately placed undamped input at the J801 socket."""
from itertools import product
from tempfile import TemporaryDirectory
from pathlib import Path
from hashlib import sha256
import csv
import subprocess
import transfer as tr
import window as w
from transfer import h

PRE=.18367*1.01


def extend(code):
    # Apply the switch constraint to the sum of the three independent
    # branch currents. The extra branch has a zero static external load.
    def patch(a,b,count=1):
        nonlocal code
        h.check(code.count(a)==count,'source marker '+a)
        code=code.replace(a,b)
    patch('N=17','N=18')
    patch('j==4||j==16','j==4||j==16||j==17')
    patch('base[4]+base[16]','base[4]+base[16]+base[17]')
    if 'void constrain' in code:
        patch('if(n!=17','if(n!=18')
        patch('inv[j][4]+inv[j][16]','inv[j][4]+inv[j][16]+inv[j][17]')
        patch('normal[4]+normal[16]','normal[4]+normal[16]+normal[17]')
        patch('c[4]+c[16]','c[4]+c[16]+c[17]',3)
        patch('x.i[4]+x.i[16]','x.i[4]+x.i[16]+x.i[17]',3)
        patch('base[4]+delta[4]-.18367','base[4]+delta[4]-'+str(PRE))
        patch('current-.18367','current-'+str(PRE),2)
    else:
        patch('x.i[4]+x.i[16]','x.i[4]+x.i[16]+x.i[17]')
    patch('next.i[4]+next.i[16]','next.i[4]+next.i[16]+next.i[17]')
    return code


def insert(data,cmd,meta,kw,esr,direct,pinR,pinL):
    import routes as r
    from routes import np
    # Preserve all original 17 capacitor ports. The extra basis vector is
    # a real two-terminal port built from J801.4 and J801.6. It receives
    # varying shares of total effective capacitance, never extra charge.
    a=cmd.split()
    old=np.array(list(map(float,a[28:])))
    ct=0
    def get(*dims):
        nonlocal ct
        k=ct
        ct+=int(np.prod(dims))
        return old[k:ct].reshape(dims)
    cap=get(17)
    draw=get(2,17)
    M=get(2,17,17)
    fb=get(2)
    select=get(4,2,17)
    bias=get(5)
    Zin=get(2,17)
    force=get(17,5)
    obs=get(18,5)
    P=np.concatenate((select,get(14,2,17)))
    h.check(ct==len(old),'basis layout')
    # Keep each branch positive on the two directly loaded ceramic sites.
    total=cap[4]+cap[16]
    h.check(0.<direct<total,'socket bypass')
    cap[4]=cap[16]=.5*(total-direct)
    cap=np.r_[cap,direct]
    # The two branch resistors each receive the same extra resistance.
    # R, L units in the packed file are ohms and microhenries.
    Zin[0,[4,16]]+=2.*esr*.001
    Zin=np.column_stack((Zin,[.001*pinR,.001*pinL]))
    K=np.zeros((18,18))
    K[:17,:17]=r.K
    K[3,17],K[17,17]=-1.,1.
    idx=list(range(17))+[r.INDEX['card']]
    B=r.I[idx].T@K
    placed=r.Assumptions(cpu=False)
    row,_=r.m.s.sample('basis',**kw)
    row['series_SD_ohm']=float(a[24])
    Z,T=r.terminals(row,placed)
    basis=r.I[[0]]-r.selector(row)
    y0,y1=(r.move(v,placed) for v in draw)
    one=r.move(np.eye(17)[4],placed)
    y=np.stack((Z@y0,Z@y1,T@y1,Z@one,T@one),axis=1)
    M1=np.array([B.T@j@B for j in (Z,T)])
    F1=B.T@y
    P1=np.stack([basis@j@B for j in (Z,T)],axis=1)
    for x,z in ((M,M1[:,:17,:17]),(P,P1[:,:,:17]),(force,F1[:17]),(obs,basis@y)):
        h.check(np.max(np.abs(x-z))<1e-10,'17-port submatrix')
    for k in range(2):
        J=M1[k]+K.T@np.diag(Zin[k])@K
        h.check(np.linalg.eigvalsh(J).min()>1.e-10,'energy')
    draw=np.column_stack((draw,[0.,0.]))
    tail=[*cap,*draw.ravel(),*M1.ravel(),*fb,*P1[:4].ravel(),*bias,*Zin.ravel(),
          *F1.ravel(),*obs.ravel(),*P1[4:].ravel()]
    text=' '.join([*a[:28],*map(str,tail)])
    return text,meta|dict(branches=18,damping_mOhm=esr,R_per_leg_mOhm=2.*esr,
                           each_uF=cap[4],direct_uF=direct,direct_mOhm=pinR,direct_nH=pinL,
                           stimulus=sha256(text.encode()).hexdigest())


def setup(data,tag,b,kw,cap,loop,esr,direct,dt=.005,pinR=2.,pinL=.25):
    wire=w.residual(17,b,kw)
    kw=kw|dict(step=dt)
    options=dict(case='bypass',name=b.name,amp=1.01,ohm=.001*(loop-wire),
                 switch=cap,current=PRE)
    cmd,meta=tr.command(17,data,'V11960',kw,b,options,tag)
    meta.update(source_V=kw['v'],dt_us=dt,loop_mOhm=loop,wire_mOhm=wire)
    return insert(data,cmd,meta,kw,esr,direct,pinR,pinL)


CAPS=((8.16,.312),(8.16,3.432),(12.62458478208,.03468),
      (15.74458478208,3.15468),(34.788,3.588))
CHANNELS=(90.,160.,200.)
LADDER=(0.,220.,330.,470.,680.)


def paths(data):
    from opening import selected
    import mixed
    b=mixed.make(data,'minimum',temp=-55)
    kw=dict(selected())['V11960']|dict(v=4.70)
    wire=w.residual(17,b,kw)
    for (cap,direct),channel,esr in product(CAPS,CHANNELS,LADDER):
        yield b,kw,cap,channel+wire,esr,direct,.005
    # Higher effective storage at all pads. Compare the same socket load.
    b=mixed.make(data,'upper',delta=1.608)
    for channel,esr in product(CHANNELS,LADDER):
        yield b,kw,34.788,channel+wire,esr,3.588,.005


def output(n,data,plans=paths,prefix="B"):
    import mixed
    h.check(n==18,'aperture')
    with TemporaryDirectory() as home:
        exe=mixed.m.s.build(home,extend(tr.code(17)))
        for j,args in enumerate(plans(data)):
            cmd,meta=setup(data,f'{prefix}{j:03d}',*args)
            (Path(home)/'input').write_text(cmd+'\n')
            subprocess.run([exe,'input','result'],cwd=home,check=True,timeout=75)
            with (Path(home)/'result').open() as f:
                row,=csv.DictReader(f,fieldnames=tr.FIELDS)
            h.check(row['id']==cmd.split()[0] and row['samples']=='27','bypass result')
            out={k:float(v)for k,v in row.items()if k!='id'}
            peak=max(-out['trough_mA'],out['peak_feed_mA'])
            yield dict(id=row['id'],**meta,**out,margin244_mA=244.-peak,
                       margin50_mV=50.-out['max_abs_mV'],previous_guard_mV=50.-peak*.2065)

