"""Conditional U801 loop fit. Includes constrained higher-C controls."""
from itertools import product
from pathlib import Path
from hashlib import sha256
import argparse
import csv
import os
import transfer as tr
import supply
from transfer import h

GRID=tuple(range(110,211,10))
FIXTURE=(8.,8.16)


def residual(n,b,kw):
    """Effective C801 to J801 loop, excluding the active channel."""
    if n==8:
        return 0.
    import routes as r
    z,_=r.combine(.04,'sheet',2.,kw['copper'],.146,0.,r.Assumptions(cpu=False))
    pick=r.I[r.INDEX['C801']]-r.I[r.INDEX['card']]
    return 1000.*float(pick@z@pick)


def families(data,n):
    import mixed
    from opening import selected
    seed=dict(selected())['V11960']
    for name,temp,scale,tol in (('room',25,.78,1.),('hot',125,1.1,1.10),('cold',-40,.542,1.10)):
        b=supply.common(data,n,temp,name,tol)
        for label,source in (('slower',4.70),('middle',4.84),('upper',5.10)):
            kw=seed|dict(temp=temp,copper=scale,v=source)
            if label=='middle':
                kw.update(f=750.,L=6.8,sg=0,esr=.005,esl=.0007)
            yield name+'-'+label,b,kw
    # For 256 use the issued 53+38 profile without redistributing the parts.
    # For the mixed plate use the lower effective bank and high-resistance path.
    low=None if n==8 else mixed.make(data,'minimum',temp=-55)
    for label,v in (('legacy',4.55),('steady',4.70),('high',5.10)):
        yield 'floor-'+label,low,seed|dict(v=v)


def scans(data,n):
    for label,b,kw in families(data,n):
        copper=residual(n,b,kw)
        target=.18367
        for case,cap in product(('edge','loaded'),FIXTURE):
            # Both endpoints retain the 1.01x release. The largest
            # requested socket draw crosses the combined 1% boundary.
            if case=='edge' and label not in ('room-middle','floor-legacy','floor-steady'):
                continue
            for loop in GRID:
                yield kw,b,dict(case=case,name=label,amp=1.01,ohm=.001*(loop-copper),
                    switch=cap,current=target*(1.01 if case=='loaded' else 1.)),loop,copper
        if label in ('room-middle','floor-steady'):
            for cap in (12.,34.788):
                for loop in GRID:
                    yield kw,b,dict(case='higher',name=label,amp=1.01,ohm=.001*(loop-copper),
                        switch=cap,current=target*1.01),loop,copper


def output(n,data):
    def schedule(n,unused):
        for kw,b,p,loop,wire in scans(data,n):
            yield 'V11960',kw,b,p
    jobs=scans(data,n)
    for x,(kw,b,p,loop,wire) in zip(tr.generate(n,data,schedule),jobs,strict=True):
        support=x['local_uF']>=53. and x['remote_uF']>=38.
        gap=x['margin50_mV']
        loss=x['margin244_mA']
        joint=min(gap,loss)>0.
        yield dict(**x,source_V=kw['v'],f_kHz=kw['f'],L_uH=kw['L'],
                   loop_mOhm=loop,wire_mOhm=wire,abs_increment_mA=457.93*x['step_fraction'],
                   small_controls=support,physical_pair=joint,
                   coupled_controls=joint and x['previous_guard_mV']>0.,
                   additional_errors=joint and gap>2. and loss>1.,
                   possible_series_mOhm=loop-wire-90.)



def read(key):
    with (h.HERE/(key+'-HOLD.csv')).open()as f:
        data=list(csv.DictReader(f))
    h.check(data and len(data)==len({d['id']for d in data}) and all(d['status']=='HOLD'
            and None not in d and len(d['stimulus'])==64 for d in data),key+' integrity')
    return data


def validate(n,key,rows,expected):
    h.check(len(rows)==expected,(key,len(rows)))
    for r in rows:
        val=lambda k:float(r[k])
        peak=max(val('peak_feed_mA'),-val('trough_mA'))
        h.check((val('branches')==n and val('step_fraction')==1.01 and val('samples')==27 and
                val('slew_us')==.09 and val('setpoint_mA') in (183.67,185.5067) and
                abs(val('loop_mOhm')-val('wire_mOhm')-val('U801_mOhm'))<1.e-6 and
                abs(244.-peak-val('margin244_mA'))<1.e-6 and
                abs(50.-.2065*peak-val('previous_guard_mV'))<1.e-6 and
                abs(50.-val('max_abs_mV')-val('margin50_mV'))<1.e-6 and
                peak>=val('sampled_mA')-1.e-7 and val('max_abs_mV')>=val('sampled_drop_mV')-1.e-7),
                'loop and direct margins')
        if key=='window':
            joint=min(val('margin50_mV'),val('margin244_mA'))>0.
            h.check(str(joint)==r['physical_pair'] and
                    str(joint and val('previous_guard_mV')>0.)==r['coupled_controls'] and
                    str(val('margin50_mV')>2. and val('margin244_mA')>1.)==r['additional_errors'],
                    'combined current and gap')
        if n==18:
            h.check(abs(2.*val('each_uF')+val('direct_uF')-val('socket_uF'))<1.e-7 and
                    val('R_per_leg_mOhm')==2*val('damping_mOhm'),'unrestricted branch')


def limits(n,coarse,fine):
    def floor(row):
        return float(row['local_uF'])>=53. and float(row['remote_uF'])>=38.
    def group(x):
        return (float(x['loop_mOhm']),float(x['socket_uF']))
    for name,rows in (
        ('full',[r for r in coarse if r['panel']=='loaded']),
        ('floor',[r for r in coarse if r['panel']=='loaded' and floor(r)]),
        ('rated',[r for r in coarse if r['panel']=='loaded' and floor(r) and float(r['source_V'])>=4.70]),
        ('nominal-draw',[r for r in coarse if r['panel']=='edge']),
        ('higher',[r for r in coarse if r['panel']=='higher']),
        ('fine',fine),
        ('fine-rated',[r for r in fine if float(r['source_V'])>=4.70])):
        h.check(rows,'nonempty selection')
        for loop,cap in sorted({group(r) for r in rows}):
            subset=[r for r in rows if group(r)==(loop,cap)]
            minrow=lambda k:min(subset,key=lambda r:float(r[k]))
            peak=minrow('margin244_mA')
            gap=minrow('margin50_mV')
            mr,mg,mh=(float(x[k])for x,k in ((peak,'margin244_mA'),(gap,'margin50_mV'),
                                               (peak,'previous_guard_mV')))
            yield dict(ports=n,scope=name,total_mOhm=loop,cap_uF=cap,tests=len(subset),
                       current_case=peak['id'],peak_mA=244.-mr,current_spare_mA=mr,
                       loss_case=gap['id'],direct_mV=50.-mg,direct_spare_mV=mg,
                       prior_spare_mV=mh,peak_error_limit_mA=min(mr,mh/.2065),
                       simple=mr>0. and mg>0.,historical=mr>0. and mg>0. and mh>0.,
                       plus1mA2mV=mr>1. and mg>2.,all_guards=mr>1. and mg>2. and mh>.2065)


def released():
    # Compare an additive spectral bound with a rank-one comparison that
    # keeps each new resistance on its own assigned storage only.
    from math import sqrt,exp
    import bleed
    paths=bleed.read('bleed-paths')
    extracted=bleed.limits_from(r for r in paths if r['via']!='C812.1')
    h.check(1.1*max(float(x['total_mOhm']) for x in paths if x['via']=='C812.1')<200.,
            'isolated spur comparison')
    for total,sd in (('installed',31.668),('maximum',34.788),('pressure',54.632)):
        for name,lim in (('allocation',(122.,44.,20.)),('extracted10',extracted)):
            for mode,coat in product(('common','all'),(0.,20.)):
                base=bleed.envelope(143.676,122.524,sd,lim,scale=sqrt(2.),spur=.156,extra=coat)
                logic=base['Rremote_ohm']
                card=base['Rcard_ohm']
                t=base['tau_us']
                store=31.2*card
                h.check(t>store and sd>=31.2+.156,'card part cap bound')

                def compute(r):
                    increment=31.2*r
                    t1=t+increment
                    t2=.5*(t+increment+sqrt((t-increment)**2+4.*store*increment))
                    h.check(t<=t2+1.e-9 and t2<=t1+1.e-9 and t1<3905.,'upper estimates')
                    worst=base['Rworst_ohm']
                    if mode=='all':
                        worst=max(worst,card+2.*r)
                    leakage=1.4905*sqrt(2.*logic*worst)
                    def discharge(tau):
                        return 3460.*sqrt((266.20+sd)*logic/tau)*exp(-3905./tau)
                    v1,v2=discharge(t1),discharge(t2)
                    if r==0.:
                        h.check(abs(v2+leakage-base['logic_at4200_mV'])<1.e-9,'undamped')
                    return dict(additive_us=t1,rank_us=t2,old_mV=v1+leakage,
                                charge_mV=v2,injection_mV=leakage,logic_mV=v2+leakage,
                                spare_mV=100.-v2-leakage)
                lo,hi=0.,20.
                h.check(compute(hi)['spare_mV']<0.,'upper bracket')
                if compute(lo)['spare_mV']>0.:
                    for _ in range(48):
                        x=(lo+hi)/2.
                        if compute(x)['spare_mV']>0.:lo=x
                        else:hi=x
                    threshold=lo*1000.
                else:
                    threshold=''
                for r in (0.,.10,.22,.33,.47,.60,.64,.68,.82,.91,1.,1.2):
                    yield dict(profile=total,switched_uF=sd,copper=name,leakage_port=mode,
                               additional_mOhm=coat,per_leg_mOhm=2000.*r,
                               equiv_mOhm=1000.*r,upper_equiv_mOhm=threshold,**compute(r))

def replay(job):
    n,table=job
    import routes as r,tens,aperture,damping,edge,veto,practical
    data=r.m.load_bias(table/'bias-HOLD.csv')|tens.read_ten(table)
    if n==0:
        h.emit('window-veto',veto.output(data),False)
    elif n==1:
        h.emit('window-extra',practical.opened(data),False)
        h.emit('window-opposed',practical.crossings(data),False)
    elif n==18:
        h.emit('bypass18',aperture.output(n,data),False)
        h.emit('window-higher',practical.high(data),False)
        h.emit('window-linked',practical.correlated(data),False)
    else:
        for name,fn in (('window',output),('edge',edge.output),('damp',damping.output)):
            h.emit(name+str(n),fn(n,data),False)


LIVE=('window8','window17','edge8','edge17','damp8','damp17',
      'bypass18','window-higher','window-linked')
CUT=('window-veto','window-extra','window-opposed')


def timing(groups):
    import veto
    for name,rows in groups:
        h.check(len(rows)%5==0 and len({r['stimulus']for r in rows})*5==len(rows),'cut traces')
        for i in range(0,len(rows),5):
            part=rows[i:i+5]
            h.check(len({r['stimulus']for r in part})==1 and
                    tuple(float(r['post_mA'])for r in part)==tuple(v*1000 for v in veto.DRAWS),'sink cases')
            for r in part:
                num=lambda k:float(r[k])
                a,b=num('min_local_slope_mV_us'),num('max_local_slope_mV_us')
                c=num('post_mA')
                lo,hi=num('cap_inferred_min_uF'),num('cap_inferred_max_uF')
                h.check(num('step_fraction')==1.01 and num('setpoint_mA')==185.5067 and
                        num('cases')==2610 and num('R816_ohm')==40700 and num('slew_us')==.09 and
                        abs(num('socket_uF')-2*num('each_uF')-num('direct_uF'))<1.e-6 and
                        abs(num('ideal_slope_mV_us')*num('socket_uF')-c)<1.e-6 and
                        abs(lo*b-c)<1.e-6 and abs(hi*a-c)<1.e-6,'charge')
                late=num('latest_298_ns')
                h.check(num('min_lag_us')>0. and num('residual_A')<1.e-7 and
                        1<=num('min_triggers')<=num('max_triggers') and late<=num('latest_300_ns') and
                        -20.<=num('allow2000_ns')<=num('allow1000_ns')<=num('allow500_ns') and
                        num('allow500_ns')<=max(late-20.,-20.)+1.e-5,'comparator order')
                for x in (500,1000,2000):
                    h.check((num(f'allow{x}_ns')>=800.)==(num('err820_uV')>=x),'last passage')
                slope=(min(a-10.,11.-b) if c==88. else
                       min(a-30.,31.-b) if c>=244. else '')
                yield dict(plate=name,id=r['id'],total_uF=num('socket_uF'),direct_uF=num('direct_uF'),
                           U801_mOhm=num('U801_mOhm'),R_each_mOhm=num('R_per_leg_mOhm'),
                           post_mA=c,window_clear_uF=min(lo-8.,8.16-hi),
                           slew_clear_mV_us=slope,guarded_delay_ns=late-20.,
                           direct_spare_mV=num('spare300_mV'),pre_margin_mV=50.-num('gap_before_mV'),
                           pre_margin_mA=244.-num('max_open_mA'),extra_error_mV=num('err820_uV')*.001,
                           monotone_crossings=num('max_triggers')==1 and num('peak_rebound_mV')==0.,
                           compare_ns=num('allow1000_ns'))


def bypass():
    """Shunt quadrature as a diagnostic, separate from series C or total stored charge."""
    from math import pi,sqrt
    for total,direct in ((8.08,.312),(8.08,3.432),(12.62458478208,.03468),
                         (15.74458478208,3.15468),(34.788,3.588)):
        bulk=total-direct
        for extra,f in product((0.,.22,.33,.47,.64,.68,.91,1.,1.2),(100.,1000.,10000.,100000.)):
            q=2.*pi*f*1.e-6*bulk
            limit=(sqrt(bulk/(12.-direct)-1.)/q if total>=12. else '')
            yield dict(total_uF=total,direct_uF=direct,bulk_uF=bulk,Hz=f,equiv_mOhm=1000*extra,
                       dc_tau_us=bulk*extra,branch_mV_248=extra*248.,
                       parallel_uF=direct+bulk/(1.+(extra*q)**2),
                       max_equiv_if_parallel12_mOhm=limit*1000. if limit!='' else '')


def receipt(write):
    keys=('window.py','damping.py','aperture.py','veto.py','edge.py','practical.py',
          'transfer-record-HOLD.csv','bleed-record-HOLD.csv')
    results=(*LIVE,*CUT,'window-limits','window-release','window-timing','window-bypass')
    h.emit('window-record',(dict(file=k,sha256=sha256((h.HERE/k).read_bytes()).hexdigest())
                            for k in keys+tuple(k+'-HOLD.csv'for k in results)),write)


def check(write=False):
    import bleed
    tr.receipt(False)
    bleed.receipt(False)
    results={x:read(x) for x in LIVE+CUT}
    for key,n,q in zip(LIVE,(8,17,8,17,8,17,18,18,18),(374,374,160,160,81,81,90,39,60),strict=True):
        validate(n,'window' if key in ('window8','window17') else key,results[key],q)
    control=[]
    for n in (8,17):
        group=list(limits(n,results['window'+str(n)],results['edge'+str(n)]))
        control.extend(group)
        selected=[row for row in group if row['scope']=='fine']
        h.check(len(group)==150 and not any(r['simple'] for r in group if r['scope']=='higher'),
                'higher service pressure')
        direct=[r['total_mOhm'] for r in selected if r['simple']]
        all_errors=[r['total_mOhm'] for r in selected if r['all_guards']]
        h.check((bool(all_errors)==(n==17)) and len(direct)>len(all_errors),'window comparisons')
        print(n,'ports, tested direct range',min(direct),max(direct),'mΩ, all guards',all_errors)
    high=results['window-higher']
    for x,y in zip(high[23:35:4],high[33:36],strict=True):
        h.check(float(x['dt_us'])==.005 and float(y['dt_us'])==.0025 and
                x['U801_mOhm']==y['U801_mOhm'] and
                all(abs(float(x[k])-float(y[k]))<.02 for k in ('max_abs_mV','peak_feed_mA')),
                'integrator refinement')
    for key,num in zip(CUT,(85,35,30),strict=True):
        h.check(len(results[key])==num,key)
    clock=list(timing([(k,results[k])for k in CUT]))
    h.check(any(x['direct_spare_mV']<0. and x['slew_clear_mV_us']<0.
                for x in clock if x['post_mA']==248.) and
            all(x['direct_spare_mV']>0. for x in clock if x['post_mA']==88.),'opposing loads')
    h.emit('window-limits',control,write)
    h.emit('window-release',released(),write)
    h.emit('window-timing',clock,write)
    h.emit('window-bypass',bypass(),write)
    receipt(write)


def main():
    from concurrent.futures import ProcessPoolExecutor
    import verify as base
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--full',action='store_true')
    p.add_argument('--table',type=Path,default=h.HERE.parent)
    p.add_argument('--jobs',type=int,choices=(1,2,3),default=2)
    args=p.parse_args()
    if hasattr(os,'nice'):
        os.nice(max(0,6-os.nice(0)))
    base.receipt(args.table,False)
    check()
    if args.full:
        with ProcessPoolExecutor(args.jobs)as pool:
            list(pool.map(replay,[(n,args.table)for n in (17,0,8,1,18)]))
    print('U801 circuit and isolated-bank study reproduced, engineering HOLD.')


if __name__=='__main__':
    main()

