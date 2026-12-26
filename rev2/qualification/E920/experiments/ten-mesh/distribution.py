"""Independent DC and Kelvin reconstructions, before the switching experiments."""
import routes as r
from routes import h,m,np
from types import FunctionType
import consumer as c
import parasitic

def comp(board):
    # Replace only the geometry provider and the identity readback.
    restored=FunctionType(parasitic.sample_board.__code__,vars(parasitic)|dict(
          native=lambda:board,board=lambda:h.FINGER))
    current=restored()
    for row,installed in zip(current,parasitic.tracks(),strict=True):
        h.check(abs(row['screen_pF']-installed)<1e-7,'compensation changed')
        yield row|dict(issued_pF=installed,scope_pF=5.,loaded_pF=installed+5.)


def readback():
    # Run the issued consumer algorithm in an isolated read-only namespace.
    # It also needs the unrelated GPS regulator controls as inputs. Omit
    # them from the matched results because its routes are outside this trial.
    pos=c.mesh().copy()
    neg=c.ground().copy()
    revised={}
    for key in h.groups():
        for rec in m.read(h.HERE/f'matrix-{key}-HOLD.csv'):
            net=rec['net']
            a,b,d=rec['port1'],rec['port2'],float(rec['mesh_mm'])
            if net=='GND':
                neg[rec['source'],a,b,d]=float(rec['mOhm'])
            else:
                pos[net,a,b,d]=rec
    def collect(name,rows,write):
        h.check(not write and name not in revised,'read-only rerun')
        revised[name]=rows
    player=FunctionType(c.dc.__code__,vars(c)|dict(mesh=lambda:pos,ground=lambda:neg,table=collect))
    player(False)
    return revised


def compare():
    prior_pos=c.mesh()
    prior_ret=c.ground()
    for group in h.groups():
        ids,Z,T=r.matrix(group)
        net,src,ports,grid,ac,_=h.groups()[group]
        coarse=dict(load='diag',local40='local',card40='card').get(group)
        for name in ports:
            k=ids[name]
            R=Z[k,k]
            H=T[k,k]
            issuer=prior_pos.get((net,name,name,grid))
            prevR=prior_ret.get((src,name,name,grid)) if not ac else (float(issuer['mOhm']) if issuer else None)
            prevL=float(issuer['sheet_nH']) if issuer else None
            step=bool(coarse and name in r.matrix(coarse)[0])
            yield dict(group=group,net=net,port=name,step_mm=grid,R_mOhm=R,
                    H_nH=H if ac else '',issued_mOhm=prevR if prevR is not None else '',
                    change_uOhm=(R-prevR)*1e3 if prevR is not None else '',
                    change_pH=(H-prevL)*1e3 if prevL is not None else '',
                    last_step_mm=h.groups()[coarse][3] if step else '',
                    step_delta_uOhm=(R-r.bare(coarse,name))*1e3 if step else '',
                    step_delta_pH=(H-r.bare(coarse,name,kind=2))*1e3 if step else '')


def dist(rows):
    # Compare all original observations first. Keep one worst record per
    # frame, style, hot factor, return and load class. Every class carries
    # a hash over all of the new numerical rows it summarizes.
    old=m.read(h.AUX/'terminals-HOLD.csv')
    by={}
    new={}
    for x,y in zip(rows,old,strict=True):
        key=('phase','style','hot_factor','return_to','load','sink','overload')
        h.check(all(str(x[k])==y[k] if k!='hot_factor' else x[k]==float(y[k])
                    for k in key),'terminal ordering')
        h.check(abs(x['draw_mA']-float(y['draw_mA']))<1e-5,'current')
        bucket=x['phase'],x['style'],x['hot_factor'],x['return_to'],x['overload']
        q=x['spare_mV']
        by.setdefault(bucket,[]).append(y)
        new.setdefault(bucket,[]).append(x)
        h.check(abs((x['terminal_V']-x['limit_V'])*1e3-q)<1e-10,'drop')
    h.check(len(rows)==3234,'issued grid')
    for key,group in new.items():
        a=min(group,key=lambda row:row['spare_mV'])
        b=min(by[key],key=lambda row:float(row['spare_mV']))
        card=[v['J801_spare_mV'] for v in group if v['J801_spare_mV']!='']
        yield a|dict(J801_spare_mV=min(card) if card else '',count=len(group),
                      failed=sum(v['spare_mV']<0 for v in group),
                      prior_tap=b['load'],prior_spare_mV=b['spare_mV'],
                      spare_delta_mV=a['spare_mV']-float(b['spare_mV']),
                      records_sha256=m.b_sweep.digest(group))


def endpoints(rows):
    old=m.read(h.AUX/'terminals-HOLD.csv')
    for x,y in zip(rows,old,strict=True):
        if x['load'] not in ('C801.1','R814.1') or x['hot_factor']!=1.1:
            continue
        before=float(y['spare_mV'])
        yield x|dict(prior_terminal_V=y['terminal_V'],prior_spare_mV=before,
                     delta_uV=1000.*(x['spare_mV']-before))


def returns():
    # Per-ampere differential sensitivity from a common return to any
    # single sink. Feedback and monitor ratio changes are intentionally
    # rounded outward. Apply both signs in the time-domain studies.
    for label in ('ground','localG','cardG'):
        _,src,keys,hmm,_,_=h.groups()[label]
        anchors=['U804.4'] if label=='cardG' else ['U151.3','U151.4','U151.17']
        if label=='ground':
            paths=[x for x in keys if x not in ('R156.2','R174.1','R815.2','R817.2','R821.2') and x not in anchors]
        else:
            paths=[x for x in keys if x.startswith(('C','J','U801'))]
        for end,anchor,current in m.product(paths,anchors,(.18367,.244,.6616,.717,.7183,.720,1.,3.18)):
            def g(contact):
                return 1.10*current*(r.bare(label,contact,end)-r.bare(label,contact,anchor))
            fb=abs(3.19*g('R156.2')+.0165*g('R174.1')) if label!='cardG' else None
            selfdrop=None
            if label!='cardG':
                selfdrop=0.
                # 2000 ohm arm at .811 V and upper ±.00235, plus the
                # 400k trim. Keep both 12k7 top-pad contributions.
                for tap,factor in (('R156.2',3.19),('R174.1',.0165)):
                    for wire,amps in (('R156.2',.000410),('R174.1',.0000022)):
                        selfdrop+=factor*amps*abs(r.bare(label,tap,wire)-r.bare(label,tap,anchor))
                selfdrop+=.00021*max(
                    abs(r.bare('local40',t,'R155.1'))+abs(r.bare('local40',t,'R157.1'))
                    for t in ('R155.1','R157.1'))
                selfdrop*=1.10
            warn=veto=None
            if label!='localG':
                def differential(u):
                    return g(u)-g('U804.4')
                ref=abs(differential('R815.2'))*.815+.0001*r.bare('load','R814.1')/5.25
                veto=ref+.807*abs(differential('R817.2'))+.0001*r.bare('card','R816.1')/4.99
                warn=ref+.920*abs(differential('R821.2'))
            yield dict(grid=label,mesh_mm=hmm,reference=src,contact=end,return_to=anchor,I_A=current,
                       ground_factor=1.1,FB_mV=fb if fb is not None else '',
                       self_mV=selfdrop if selfdrop is not None else '',
                       FB_spare_mV=.350-fb-selfdrop if fb is not None else '',
                       warning_mV=warn if warn is not None else '',
                       veto_mV=veto if veto is not None else '',
                       common_spare_mV=3.-max(warn,veto) if warn is not None else '')


def loads():
    label='cpuG'
    ports=h.groups()[label][2]
    for a,b,current in m.product(ports,('U201.40','U201.41'),(.240,.400,.720)):
        lo=r.bare(label,a,b)
        wide=r.bare('ground',b)+r.bare('ground','U201.1')-2.*r.bare('ground',b,'U201.1')
        rr=r.bare(label,b)
        z=r.bare(label,a)+rr-2.*lo
        h.check(z>=-1e-12 and abs(lo)<=rr+1e-7,'processor return')
        yield dict(positive='U201.1',contact=a,remote=b,applied_A=current,
                   monitor_mOhm=lo,alternative_mOhm=rr,opposed_mOhm=z,
                   max_shift_mV=current*rr*1.1,wide_mOhm=wide,wide_shift_mV=current*wide*1.1)


def execute(board,write):
    h.emit('compensation',comp(board),write)
    h.emit('perturbation',compare(),write)
    projected=readback()
    h.emit('delivery',dist(projected['terminals']),write)
    h.emit('endpoints',endpoints(projected['terminals']),write)
    h.emit('kelvin',returns(),write)
    h.emit('processor-grounds',loads(),write)

