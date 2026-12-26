"""Keep C801 and C216 independently variable on the extracted eighteen-port circuit."""

from keeper import cfg,h,CHECK
import catalog

# Reserve the response and step modules for the electrical replay so
# the stored checks work with isolated, standard-library Python.
def plan(data):
    unit,k,j,w=cfg.RATED
    yield 'paired',k,w,j
    for n,dry in enumerate(cfg.DRY):
        CHECK(k+w-dry<=min(catalog.HOST,catalog.LAST),'receiver rating')
        yield 'starvedIn'+str(n),dry,k+w-dry,j
        yield 'starvedOut'+str(n),k+w-dry,dry,j
    yield 'topIn',catalog.HOST,w,j
    yield 'topOut',k,catalog.LAST,j
    yield 'smallLocal',k,w,.50
    _,x,y,z=catalog.split_values(data)
    yield 'separate',x,z,y
    if cfg.DUAL:
        _,x,y,z=catalog.split_values(data,catalog.AGE,True)
        yield 'shared48',x,z,y


def banks(data):
    import plate as cap
    unit,k,j,w=cfg.RATED
    for name,near,far,local in plan(data):
        if name=='separate':
            b=cap.make(name,*catalog.split_values(data),source='separate')
        elif name=='shared48':
            b=cap.make(name,*catalog.split_values(data,catalog.AGE,True),source='shared48')
        else:
            # Redistribute the small capacitor's deficit among the
            # eight local 10 uF units while keeping the total fixed.
            scale=1.+(j-local)/(8.*unit)
            b=cap.make(name,unit,near,local,far,scales=(scale,1.))
        s=b.t.cap[7]
        legs=cap.parts(b,s)
        CHECK(all(abs(legs[i]-x)<1.e-10 for i,x in ((3,near),(15,far),(17,local))),'split sites')
        yield b


def swings(data,jobs):
    import responses as q
    from basis import ac,profiles,r,tens as t,m,compiled
    with m.TemporaryDirectory()as tmp,m.ProcessPoolExecutor(jobs)as pool:
        exe=m.s.build(tmp,compiled('switch'))
        for i,b in enumerate(banks(data)):
            shots=profiles.cases(b.t,True)
            output=[ac.case(data,b,row,line,t.BASE,600,r.STOCK)for row,line in shots]
            controls=ac.ac.summary(b.t,t.BASE.label,'selected',600,[v for v,_ in output])
            args=b,t.BASE,'selected',r.STOCK,'hf'
            rows=m.run_steps(pool,exe,q.obs.step_cmd(data,*args))
            row,_,power=q.common.records(data,*args,rows,i)
            CHECK(len(power)==18,'branch loading')
            yield row|dict(ac_cases=controls['cases'],ac_misses=controls['misses'],
                           phase_reserve_deg=controls['phase_reserve_deg'],
                           gain_reserve_dB=controls['gain_reserve_dB'],
                           ac_residual=max(x for v,x in output),
                           C801_A=power[3]['peak_A'],C216_A=power[15]['peak_A'],
                           C185_A=power[17]['peak_A'])


def connected(data):
    import card_history as c

    def jobs():
        # Unchanged simultaneous high-side unload pressure. V11960
        # was selected in the independent 17-site study.
        kw=dict(c.op.selected())['V11960']
        for b in banks(data):
            for u in (8.,8.16,b.t.cap[7],31.668):
                for rho in (.125,.2065):
                    yield 'V11960',kw,b,dict(case='independent',name=b.name,
                            amp=1.01,ohm=rho,switch=u)
    for i,row in enumerate(c.services(data,jobs())):
        name,x,y,j=tuple(plan(data))[i//8]
        yield row|dict(split=name,C801_uF=x,C216_uF=y,C185_uF=j)


def generate(data,n,write=False):
    h.emit('site-steps',swings(data,n),write)
    h.emit('site-feed',connected(data),write)


def review(data,read,near):
    steps=read('site-steps')
    feed=read('site-feed')
    expected=tuple(plan(data))
    CHECK(len(steps)==11+int(cfg.DUAL) and len(feed)==8*len(steps),'uneven distribution count')
    for i,(name,x,y,j)in enumerate(expected):
        v=steps[i]
        CHECK(v['test']==name and int(v['steps'])==int(v['placed_ok'])+
              int(v['placed_misses'])==33 and int(v['ac_cases'])==4 and
              float(v['ac_residual'])<1.e-10,'site controls')
        if name in ('separate','shared48'):
            values=catalog.split_values(data,catalog.AGE,True) if name=='shared48' else catalog.split_values(data)
            local,remote,sd=catalog.aggregate(*values,.85)
            near(v['local_uF'],local)
            near(v['remote_uF'],remote)
            near(v['C803_bank_uF'],sd)
        else:
            near(v['local_uF'],float(steps[0]['local_uF']))
            near(v['remote_uF'],float(steps[0]['remote_uF'])+x+y-cfg.RATED[1]-cfg.RATED[3])
        group=feed[8*i:8*i+8]
        for r in [v]+group:
            for cell,target in [('C801_uF',x),('C216_uF',y),('C185_uF',j)]:
                near(r[cell],target)
        for row in group:
            CHECK(row['split']==name and int(row['samples'])==27,'independent connected command')
            near(row['margin50_mV'],50.-float(row['max_abs_mV']))
            near(row['margin244_mA'],244.-max(float(row['peak_feed_mA']),-float(row['trough_mA'])))
    print('Independent allocation worst 50 mV guard',min(float(row['margin50_mV'])for row in feed))

