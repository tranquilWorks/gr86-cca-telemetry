"""Form resistance matrices at individual capacitor and supply pads."""
from functools import lru_cache
from pathlib import Path
from dataclasses import dataclass
import csv
import numpy as np

HERE=Path(__file__).resolve().parent
PORTS='C162 C175 C151 C184 C152 C408 C412 C411 U151 U405 C409'.split()
PINS='U151.1 U151.2 U151.16'.split()
GPS=[5,6,7,9,10]
YLIST=[1,2,3,4,8]
DRIVES={'+5V':'R128.2','GPS_5V_IN':'R401.2','3V3_VIN':'U152.9','GPS_VIN':'R415.2',
        'GPS_CHARGE_3V6':'U405.5','C175_RETURN':'C175.2','GND':'U151.17'}

def check(a,b):
    if not a:raise ValueError(b)

@dataclass(frozen=True)
class Choice:
    arm:str
    mode:str='hot'
    pins:str='all'
    ret:str='C409'
    term:str='installed'
    width:float=.8
    esl:bool=False
    keep_agg:bool=False

@lru_cache(maxsize=None)
def source(arm,width,mode):
    rows={}
    with (HERE.parent/(arm+'-paths-HOLD.csv')).open() as f:
        for r in csv.DictReader(f):
            net=r['net']
            tag=('fine' if mode=='shift' else mode) if net=='GND' else mode
            if r['case']!=tag or float(r['width'])!=width:continue
            check(r['trial']==arm and r['drive']==DRIVES[net],net)
            a,b=r['port1'],r['port2']
            p=rows.setdefault(net,{})
            check((a,b) not in p,'duplicate port')
            p[a,b]=float(r['mOhm'])*.001
    check(set(rows)==set(DRIVES),'missing network')
    result={}
    for net,d in rows.items():
        k=sorted({a for a,b in d})
        r=np.array([[d[a,b] for b in k] for a in k])
        check(np.abs(r-r.T).max()<1e-8,'nonreciprocal '+net)
        r=(r+r.T)/2.
        check(np.linalg.eigvalsh(r).min()>0,'grounded terminal '+net)
        result[net]=k,r
    return result

def select(net,labels,short=False):
    keys,m=net
    if short:
        ids=[keys.index(t) for t in PINS]
        g=np.linalg.inv(m[np.ix_(ids,ids)])
        d=g.sum(axis=0)
        # Circulating currents that impose equal voltages and sum to zero.
        m=m-m[:,ids]@(g-np.outer(d,d)/d.sum())@m[ids,:]
        check(np.max(np.ptp(m[ids,:],axis=0))<1.e-12,'pad short')
    n=[keys.index(t) for t in labels]
    return m[np.ix_(n,n)]

def collapsed(p,installed):
    # Exact radial tree before the update, referenced downstream of 'common'.
    a=p.y(True)
    m=np.zeros((11,11))
    def plus(ids,r):m[np.ix_(ids,ids)]+=r
    plus([0],a['toBulk'])
    plus(YLIST,a['toFork'])
    plus([1],a['toRemote'])
    plus([2,3,4,8],a['toHF'])
    plus([2,3,4],a['toLocal'])
    plus([8],a['toLoad'])
    plus(GPS,installed)
    return m

def network(opt,p,s):
    pair=opt.arm=='paired'
    one,two=('C184','C412') if pair else ('C151','C408')
    obs='U151.1' if opt.pins=='all' else 'U151.16'
    data=source(opt.arm,opt.width,'hot' if opt.mode=='radial' else opt.mode)
    pos=['C162.1','C175.1','C151.1',one+'.1','C152.1']+['R415.1']*3+[obs]+['R415.1']*2
    neg=['C162.2','R176.2','C151.2',one+'.2','C152.2','C408.2',two+'.2','C411.2',
         None,'U405.2',opt.ret+'.2']
    ids=[i for i,g in enumerate(neg) if g]
    ground=np.zeros((11,11))
    ground[np.ix_(ids,ids)]=select(data['GND'],[neg[i] for i in ids])
    m=select(data['3V3_VIN'],pos,opt.pins=='all')+ground
    m[1,1]+=data['C175_RETURN'][1][0,0]
    m[np.ix_(GPS,GPS)]+=select(data['GPS_VIN'],['C408.1',two+'.1','C411.1','U405.1','U405.1'])
    feed=m[9,9]
    g=select(data['GND'],['U405.2','C409.2'])
    out=data['GPS_CHARGE_3V6'][1][0,0]+g[0,0]+g[1,1]-2*g[0,1]
    body=s.R415-(feed if opt.term=='installed' else 0.)
    m[np.ix_(GPS,GPS)]+=body
    # The printed 256 X tree already contains the first Y path 'common'.
    # Remove it in full when the new matrix starts at U152.9.
    dx=-p.y(True)['common']
    rx=select(data['+5V'],['R151.1','R401.1','U1401.12','R906.1'])
    dxy=rx[0,0]-p.d('R151.1')
    # Preserve 256 common X transfers. Apply only changes in branch losses.
    dop=rx[2,2]-p.d('U1401.12')
    dana=rx[3,3]-p.d('R906.1')
    dg=rx[1,1]-p.d('R401.1')+data['GPS_5V_IN'][1][0,0]-p.d('U403.1')
    cc=np.array([s.bulkY,s.c175,(s.ycer-.077)/2,(s.ycer-.077)/2,.077,
                 s.C408/2,s.C408/2,s.C411])
    rr=np.array([s.esrY,.055,.020,.020,.010,2*s.ESR408,2*s.ESR408,s.ESR411])
    ll=np.array([0.,.016,0.,0.,0.,0.,0.,s.L411])
    if opt.esl:
        ll[[0,2,3,4,5,6]]=[.002,.0007,.0007,.0007,.002,.002]
    if opt.keep_agg or opt.mode=='radial':
        rr[2:5]=.010*s.ycer/cc[2:5]
    check(abs(cc[2:5].sum()-s.ycer)<1e-12,'split ceramic')
    totals=dict(route_mOhm=feed*1e3,feedpart_ohm=body,pin_mOhm=m[8,8]*1e3,
                C409_mOhm=out*1e3,common_mOhm=-dx*1e3,dx_mOhm=(dx+dxy)*1e3,
                gps_mOhm=dg*1e3,um_mOhm=dop*1e3,ana_mOhm=dana*1e3)
    if opt.mode=='radial':
        m=collapsed(p,s.R415)
        totals={k:0. for k in totals}
        totals['feedpart_ohm']=s.R415
    check(np.linalg.eigvalsh(m[:8,:8]+np.diag(rr)).min()>.0001 and
            np.linalg.eigvalsh(m).min()>-1.e-12,'nonpassive matrix')
    return m,cc,rr,ll,totals
