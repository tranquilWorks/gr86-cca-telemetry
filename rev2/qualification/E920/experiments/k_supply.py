"""Source-locked frequency, small-signal, time and charge challenges on four capacitor trials."""
import argparse
from hashlib import sha256
import csv
import math
import os
from itertools import product
from pathlib import Path
import k_model as Y
import b_model as B
import c_model as C
import d_model as D
TRIM=C.TRIM
FACET,LAST=D.PARTS

HERE=Y.HERE
ESL=HERE/'k-esl-HOLD.csv'
EXTRA=HERE/'d-esl-HOLD.csv'
ADDED=HERE/'c-esl-HOLD.csv'
TWO,FOUR,THREE,SIX=B.PARTS
TEN,OLD,SHORT,FLEX=Y.PARTS
SEALS=Y.SEALS|B.SEALS|C.SEALS|D.SEALS


def esl(root,versions=SEALS):
    for p,seal in versions.items():
        family=Y if p in Y.PARTS else C if p==TRIM else D if p in D.PARTS else B
        table,fingerprint=family.inspect(root,p)
        assert fingerprint==seal
        points=[]
        for t,h in product(Y.T,Y.H):
            branch=table['spice',t,3.5,h]
            # Sum of the fitted series-path inductors. The second capacitor
            # shunts one section, so this is not a broadband terminal fit.
            points.append((branch[3]+branch[4])*1.e9)
        assert len(points)==21 and 0<min(points)<=max(points)
        yield dict(MPN=p,model_digest=seal,min_nH=min(points),max_nH=max(points),status='HOLD')


def identity(simulate):
    esl_rows=list(Y.read(ESL.read_bytes()))
    assert len(esl_rows)==8 and len(SEALS)==11
    esl_rows.extend(Y.read(ADDED.read_bytes()))
    esl_rows.extend(Y.read(EXTRA.read_bytes()))
    for (p,d),row in zip(SEALS.items(),esl_rows,strict=True):
        assert row['MPN']==p and row['model_digest']==d and row['status']=='HOLD'
        assert 0<float(row['min_nH'])<=float(row['max_nH'])<2.
    if simulate:
        root=Path(os.environ['KEMET_YSIM']).resolve(strict=True)
        assert Y.render(esl(root,Y.SEALS|B.SEALS))==ESL.read_bytes()
        assert Y.render(esl(root,C.SEALS))==ADDED.read_bytes()
        assert Y.render(esl(root,D.SEALS))==EXTRA.read_bytes()

# Primary 1210, existing 0805, and two smaller 0805 devices.
# Keep the smaller and flexible 10 uF alternates as electrical screens only.
PRES={FACET:4.7,LAST:2.2,TRIM:4.7,TEN:10.,OLD:10.,SHORT:10.,FLEX:10.,**{p:r[1] for p,r in B.PARTS.items()}}
LIMITS=(53.,38.,12.)
SERVICE=('local','remote','card')
POPS={'retain':(TEN,(),(OLD,)),
      'balance':(TEN,(TWO,),(FOUR,FOUR)),
      'spread':(TEN,(TRIM,),(THREE,THREE)),
      'aged':(TEN,(FACET,),(LAST,FACET)),
      'alternate':(TEN,(THREE,),(SIX,)),
      'flex':(FLEX,(TWO,),(FOUR,FOUR)),
      'smaller':(SHORT,(TWO,),(FOUR,FOUR))}
TINY=(.1,6.4,.1)
BYPASS=.8*.85*.60
YEARS=87660.
AGE={'70pct':.70,'85pct':.85,'90pct':.90,'fresh':1.}
for start in (1,48,100,1000):
    AGE[str(start)+'h']=1.-.03*math.log10(YEARS/start)
METHODS=('ac1','small','to1MHz','separate','rated')

def metrics(source,p):
    ret={}
    # Vary temperature and frequency independently. The archived terminal
    # minimum within 100 Hz..1 MHz includes every point, not just twelve
    # report columns. Use the actual 3.5 V chart. No extrapolation at 125 C.
    ts=Y.dense(p) if p in Y.PARTS else Y.DENSE
    primary=[source[p,t,3.5,h] for t,h in product(ts,Y.F[:6])]
    val=min(primary,key=lambda x:float(x['C_uF']))
    broad=min(primary,key=lambda x:float(x['to_1MHz_floor_uF']))
    ac=1.+float(val['VCAC_min_pct'])*.01
    dc=1.+float(val['Vbias_pct'])*.01
    temp=1.+float(val['TCC_min_pct'])*.01
    base=min(float(source[p,25,0.,h]['C_uF']) for h in Y.F[:6])
    tol=.95 if p in Y.PARTS or p in (TRIM,FACET) else .90
    full=float(val['C_uF'])
    ret.update(ac1=full,small=full*ac,to1MHz=float(broad['to_1MHz_floor_uF'])*ac,
               separate=base*temp*dc*ac,rated=base*.85*dc*ac)
    row=dict(MPN=p,nominal=PRES[p],tolerance=tol,zero_25_min_uF=base,T_only=temp,
             bias_only=dc,small_signal=ac,joint_1kHz=min(float(source[p,t,3.5,1000]['C_uF']) for t in ts),
             joint_100kHz=min(float(source[p,t,3.5,100000]['C_uF']) for t in ts),
             limiting_degC=int(val['degC']),limiting_Hz=float(val['Hz']),
             broad_degC=int(broad['degC']),broad_Hz=float(broad['at_Hz']),
             joint_to_1MHz_uF=float(broad['to_1MHz_floor_uF']),
             **{method+'_uF_85':n*tol*.85 for method,n in ret.items()},status='HOLD')
    return {k:x*tol for k,x in ret.items()},row


def old801():
    with (Y.E/'auxiliary/bank-life-HOLD.csv').open() as f:
        z=[r for r in csv.DictReader(f) if all(float(r[k])==v for k,v in
               [('years',10),('reference_h',1),('bias22',1),('bias801',.4),('bias_small',.6)])]
    assert len(z)==4
    a,={float(r['C801_uF']) for r in z}
    assert 2.75104<a<2.75105
    return a


def counts(choice):
    p,l,r=POPS[choice]
    return (p,)*8+l,(p,)*5+r,(p,p)


def sums(m,age):
    for key in POPS:
        for mode in METHODS:
            x=counts(key)
            parts=[sum(m[p][mode] for p in g) for g in x]
            total=[v+u*BYPASS for v,u in zip(parts,TINY,strict=True)]
            needed=max(v/u for v,u in zip(LIMITS,total,strict=True))
            for name,f in age.items():
                values=[f*u for u in total]
                spare=[x-y for x,y in zip(values,LIMITS,strict=True)]
                yield dict(trial=key,case=mode,history=name,remaining=f,
                           **dict(zip(SERVICE,values,strict=True)),
                           **{k+'_margin_uF':v for k,v in zip(SERVICE,spare,strict=True)},
                           required_retention=needed,
                           max_10y_loss_pct_per_decade_from_48h=100*(1-needed)/math.log10(YEARS/48),
                           minimum_ok=int(min(spare)>=0),status='HOLD')


def integration(source):
    with (Y.E/'auxiliary/charge-integral-HOLD.csv').open() as f:
        slopes=sorted(float(r['t_rise_ms']) for r in csv.DictReader(f) if r['profile']=='flat')
    assert len(set(slopes))==7 and slopes[0]==1.
    for tag in ('retain','balance','spread','aged','alternate'):
        a,b,c=counts(tag)
        nominal=sum(PRES[p] for p in a+b)
        maximum=nominal*1.56+11.872+1.608
        sdmax=sum(PRES[p] for p in c)*1.56
        for t,h in product(Y.T,Y.F[:6]):
            grid=[v for v in Y.V if v<=3.5]
            # Include the full original 13.48 uF pressure for distributed,
            # driven and hidden charge even in the nominal-response rows.
            values=[sum(float(source[p,t,v,h]['C_uF'])*(1.05 if p in Y.PARTS or p in (TRIM,FACET) else 1.10)
                     for p in a+b)+13.48 for v in grid]
            bnd=min(len(grid)-1,grid.index(3.5))
            assert (grid[bnd-1],grid[bnd])==(3.4,3.5)
            v=grid[:-1]+[3.46]
            y=values[:-1]+[Y.lerp(list(zip(grid,values,strict=True)),3.46)]
            integral=sum((stop-start)*(lo+hi)*.5 for start,stop,lo,hi in zip(v,v[1:],y,y[1:]))
            step=sum((stop-start)*max(lo,hi) for start,stop,lo,hi in zip(v,v[1:],values,values[1:]))
            peak=max(values)
            assert 0<integral<=step+1.e-8 and step<=peak*3.46+1.e-8
            for ms in slopes:
                def spare(charge):
                    # Same trigger load allocation as ten.py. The 10 mA
                    # uncertainty is already in the 100.5 mA fixed term.
                    return 930-1000*(.1005+(.2543+charge*.001/ms)*3.46/(.80*4.55))
                yield dict(trial=tag,degC=t,Hz=h,t_rise_ms=ms,unswitched_nominal_uF=nominal,
                           linear_uC=integral,step_rectangles_uC=step,sampled_peak_uF=peak,
                           upper_factor=1.56,upper_uF=maximum,charge_margin_uF=235.-maximum,
                           card_ceramic_uF=sdmax,sample_peak_margin_mA=spare(peak*3.46),
                           incl_1_56_margin_mA=spare(maximum*3.46),
                           full_235_margin_mA=spare(235.*3.46),status='HOLD')


# For the 10 uF remnant, retain the original independent service floor as
# another challenge. Its older data sheet does not give the revised age
# origin. The new trims must use the exact MPN, not just dielectric class.
FITTED_SHEETS={TEN:48,TWO:48,FOUR:48,TRIM:48,THREE:1000,FACET:1000,LAST:1000}
HARDWARE=('retain','balance','spread','aged')
LOTS={'retain':'k','balance':'b','spread':'c','aged':'d'}


def profile(m,choice,method,small,life=YEARS,rate=.03,unify=0):
    data=[]
    for group,u in zip(counts(choice),TINY,strict=True):
        q=u*BYPASS*small
        for p in group:
            if p==OLD:
                q+=old801()
                continue
            basis=unify or FITTED_SHEETS[p]
            multiplier=1.-rate*math.log10(life/basis)
            assert 0<multiplier<=1.
            q+=m[p][method]*multiplier
        data.append(q)
    return data


def service(m):
    for key,method,small,y,percent,base in product(HARDWARE,METHODS,
            (.70,.85,AGE['48h']), (5.,10.,12.), (3.,3.5), (0,1,48)):
        data=profile(m,key,method,small,y*8766,percent/100,base)
        spare=[x-y for x,y in zip(data,LIMITS,strict=True)]
        yield dict(trial=key,case=method,small_retained=small,years=y,
                   loss_pct_decade=percent,reference_h=base or 'per part',
                   **dict(zip(SERVICE,data,strict=True)),
                   **{k+'_margin_uF':v for k,v in zip(SERVICE,spare,strict=True)},
                   minimum_ok=int(min(spare)>=0),status='HOLD')


def population(choice):
    import b_native as T
    import json
    key=LOTS[choice]
    doc=json.loads((HERE/(key+'-layout-HOLD.json')).read_bytes())
    codes=doc.get('additional_codes',{})
    present={'C801':('+3V3',codes.get('C801',(OLD,))[0])}
    for sheet,net,prior,extras,x,y in T.SECTIONS:
        for ref in prior+extras:
            if choice=='retain' and ref in ('C185','C216'):
                continue
            assert ref not in present
            present[ref]=(net,codes.get(ref,(OLD if ref=='C801' else TEN,))[0])
    return present


def placement(choice,actual):
    from collections import Counter
    table={k:[] for k in ('3V3_SOURCE','+3V3','SD_3V3')}
    local='C155 C156 C157 C179 C180 C181 C182 C183'.split()
    remote='C201 C204 C213 C214 C215 C801'.split()
    if choice!='retain':
        local+=['C185']
        remote+=['C216']
    if choice=='aged':
        assert actual['C185'][1]==actual['C801'][1]==FACET and actual['C216'][1]==LAST
    for (k,g),seq,want in zip(table.items(),(local,remote,['C803','C817']),counts(choice),strict=True):
        for ref in seq:
            n,p=actual[ref]
            assert n==k,(ref,n,k)
            g.append(p)
        assert Counter(g)==Counter(want),(k,g,want)
    assert len(actual)==sum(map(len,table.values()))


def audit(m,floor,lifetime,charges):
    assert len(floor)==280 and len(lifetime)==1080 and len(charges)==1470
    def pick(rows,**kwargs):
        q,=[r for r in rows if all(r[k]==v for k,v in kwargs.items())]
        return q
    f=lambda key,mode:pick(floor,trial=key,case=mode,history='85pct')
    for name,want in [('retain',-1.150206),('balance',.141),('spread',.698356),('aged',.988448)]:
        placement(name,population(name))
        p=f(name,'to1MHz')
        assert abs(min(p[j+'_margin_uF'] for j in SERVICE)-want)<.00006
        assert not f(name,'rated')['minimum_ok']
        assert all(not r['minimum_ok'] for r in floor if
                   r['trial']==name and r['history']=='70pct')
    assert not f('balance','separate')['minimum_ok']
    assert f('spread','separate')['minimum_ok'] and f('aged','separate')['minimum_ok']
    match=dict(trial='aged',case='rated',years=10.,small_retained=.85,loss_pct_decade=3.,reference_h='per part')
    primary=pick(lifetime,**match)
    for j,x in zip(SERVICE,(53.28771317,38.06938726,12.56252389)):
        assert abs(primary[j]-x)<1.e-7
    for update in [dict(small_retained=.7),dict(reference_h=48),dict(loss_pct_decade=3.5),
                   dict(years=12),dict(trial='spread'),dict(trial='balance')]:
        assert not pick(lifetime,**(match|update))['minimum_ok'],update
    for key in HARDWARE:
        group=[r for r in charges if r['trial']==key]
        assert min(r['charge_margin_uF'] for r in group)>.62399
        assert min(r['incl_1_56_margin_mA']for r in group)<-170
        assert max(r['sampled_peak_uF']for r in group)<235
        assert max(r['card_ceramic_uF']for r in group)<=31.2+1e-7
        assert min(r['full_235_margin_mA'] for r in group if r['t_rise_ms']>=1.5)>0
    assert len(m)==11 and abs(m[TEN]['ac1']/.95-8.65165)<.00001
    return primary


def controls(m,floor,lifetime,charges):
    tests=[]
    groups=['C155','C801','C185','C216','C803','C817']
    for ref in groups:
        for err in ('wrong code','wrong node','absent'):
            p=population('aged')
            n,x=p[ref]
            if err=='wrong code':
                p[ref]=(n,OLD)
            elif err=='wrong node':
                p[ref]=('GND',x)
            else:
                del p[ref]
            tests.append((placement,('aged',p)))
    p=population('spread')
    q=population('aged')
    q['C801'],q['C216']=q['C216'],q['C801']
    tests.append((placement,('aged',q)))
    tests.append((placement,('spread',p|{'C999':p['C216']})))
    for i,records in enumerate([floor,lifetime,charges]):
        for altered in (records[:-1],records+[records[0]]):
            v=[m,floor,lifetime,charges]
            v[i+1]=altered
            tests.append((audit,v))
    for fn,args in tests:
        try:
            fn(*args)
        except (AssertionError,KeyError,ValueError):
            continue
        raise AssertionError('mutated population or history accepted')
    assert len(tests)==26


def run(simulate=False,write=False):
    if not __debug__ or write and not simulate:
        raise ValueError('Enable assertions. Only a full model check may regenerate tables.')
    identity(simulate)
    x={}
    for module in [Y,B,C,D]:
        data=module.report(simulate=simulate)
        assert not set(x)&set(data)
        x.update(data)
    assert len(x)==14592 and set(PRES)==set(SEALS)=={q[0]for q in x}
    bank={}
    timing=[]
    for p in PRES:
        m,row=metrics(x,p)
        bank[p]=m
        timing.append(row)
    lower=list(sums(bank,AGE))
    bounds=list(service(bank))
    charge=list(integration(x))
    primary=audit(bank,lower,bounds,charge)
    controls(bank,lower,bounds,charge)
    for tag,records in (('responses',timing),('floors',lower),('history',bounds),('integral',charge)):
        f=HERE/('k-'+tag+'-HOLD.csv')
        b=Y.render(records)
        if write:
            f.write_bytes(b)
        assert b==f.read_bytes(),tag
    print('Model rows',len(x),'independent AC checks',11*21,'controls',26,
          'per-part lifetime pressure',*[round(primary[k],6) for k in SERVICE],'HOLD')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write',action='store_true')
    parser.add_argument('--simulate',action='store_true')
    args=parser.parse_args()
    run(args.simulate,args.write)
