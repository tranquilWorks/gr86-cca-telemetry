"""Time-domain control using the two inductors from each passive network."""
import csv
from dataclasses import replace
from pathlib import Path
from keeper import CHECK,h
from catalog import PART,OTHER,independent

LABELS=('rated','life85','upper','lowLoss','floor','separate')


def choose(data):
    import responses as q
    banks=q.sets(data)
    banks['separate']=q.cap.make('separate',independent(data,PART,.85),independent(data,OTHER,.85),
                                 age=.85,source='separate')
    return banks


def swings(data,jobs):
    import responses as q
    from basis import r,tens as t,m,compiled
    banks=choose(data)
    with m.TemporaryDirectory()as tmp,m.ProcessPoolExecutor(jobs)as pool:
        exe=m.s.build(tmp,compiled('switch'))
        for i,label in enumerate(LABELS):
            b=replace(banks[label],passive_l=True)
            loss=t.CROSS if label=='lowLoss' else t.BASE
            args=b,loss,'selected',r.STOCK,'hf'
            rows=m.run_steps(pool,exe,q.obs.step_cmd(data,*args))
            out,_,currents=q.records(data,*args,rows,i)
            Z=q.cap.package(data,b,loss,None)
            CHECK(len(currents)==16 and abs(Z[1,3]-Z[1,0]+.00037)<1.e-12,'ESL distinction')
            yield out|dict(L1210_nH=1.e3*Z[1,0],L801_nH=1.e3*Z[1,3],
                           C801_A=currents[3]['peak_A'],C803_A=currents[4]['peak_A'])


def connected(data):
    import card_history as c
    banks=choose(data)
    def options():
        kw=dict(c.op.selected())['V11960']
        for label in LABELS:
            b=replace(banks[label],passive_l=True)
            for u in (8.,8.16,b.t.cap[7],31.668):
                for rho in (.125,.2065):
                    yield 'V11960',kw,b,dict(case='series',name=label,
                                             amp=1.01,ohm=rho,switch=u)
    yield from c.services(data,options())


def generate(data,n,write=False):
    h.emit('esl-steps',swings(data,n),write)
    h.emit('esl-feed',connected(data),write)


def review(table,data,read,near):
    with (Path(table)/'k-esl-HOLD.csv').open()as stream:
        sensors={s['MPN']:s for s in csv.DictReader(stream)}
    for key,L in ((PART,.85),(OTHER,.48)):
        entry=sensors[key]
        CHECK(entry['model_digest']==data[key,25,3.5,100000]['model_digest'] and entry['status']=='HOLD'
              and max(abs(L-float(entry[k]))for k in ('min_nH','max_nH'))<1.e-6,
              'series inductances')
    steps,feed=map(read,('esl-steps','esl-feed'))
    CHECK(len(steps)==6 and len(feed)==48,'passive inductance exposure')
    near(steps[-1]['unit_uF'],independent(data,PART,.85))
    near(steps[-1]['C801_uF'],independent(data,OTHER,.85))
    for i,row in enumerate(steps):
        CHECK(row['test']==LABELS[i] and int(row['steps'])==int(row['placed_ok'])+
              int(row['placed_misses'])==33,'passive steps')
        added=float(row['element_added_nH'])+float(row['cluster_L_nH'])
        near(row['L1210_nH'],.85+added)
        near(row['L801_nH'],.48+added)
    for j,row in enumerate(feed):
        CHECK(row['scene']==LABELS[j//8] and int(row['samples'])==27,'inductance link')
        near(row['margin50_mV'],50.-float(row['max_abs_mV']))
        near(row['margin244_mA'],244.-max(float(row['peak_feed_mA']),-float(row['trough_mA'])))

