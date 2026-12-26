"""Conditional NC7SV08 delay screen with the existing high and low returns."""
import argparse
import csv
from concurrent.futures import ThreadPoolExecutor
from itertools import product
from pathlib import Path
import clock_logic as test

HERE=Path(__file__).resolve().parent
FILE=HERE/'clock-fast-HOLD.csv'
# Worst published rising/falling maximum at 30 pF, 500 ohm from 2.7 to
# 3.6 V. Use zero as a limiting sensitivity, since tpd min is absent.
test.GATES=(('NC7SV08',85,30,500.,2.,8.,0.,3.,2.,.8),)


def panel():
    for a,b,o,dt,k in product((0,10,22,33,47),(0,10,15,22,33,47),
            ((10.,.75),(24.,1.5),(42.,3.),(50.,5.)),(2.5,1.25),(0,1)):
        yield (k,0,a,b,*o,dt)


def run(workers):
    tasks=list(panel())
    with ThreadPoolExecutor(max_workers=workers) as pool:
        data=pool.map(lambda q:test.solve(*q),tasks)
        return test.output([test.compare(q,v) for q,v in zip(tasks,data,strict=True)])


def check(rows):
    tasks=list(panel())
    assert len(rows)==len(tasks)==480
    for n,(r,item) in enumerate(zip(rows,tasks,strict=True)):
        q={k:float(v)for k,v in r.items() if k not in ('model','check','deck','status')}
        assert all(abs(v)<1.e7 for v in q.values())
        # Derive every other column again from the six edge measurements.
        col=test.rx.originals()[item[0]][3].removesuffix('_ns')
        readings={col:(1.+q['socket_ns'])*1.e-9,
                  'gate_in':(1.+q['input_cross_ns'])*1.e-9,
                  'gate_ref':(1.+q['reference_ns'])*1.e-9,
                  'in_peak':q['input_Vmax'],'gate_peak':q['socket_Vmax'],
                  'gate_low':q['socket_Vmin']}
        expected=test.compare(item,readings)
        for key,value in expected.items():
            if key in q:
                assert abs(value-q[key])<1.e-8,(key,item,value)
            else:
                assert r[key]==value
        if item[-1]==1.25:
            assert abs(float(rows[n-2]['spare_ns'])-q['spare_ns'])<.00041
        if item[0]==1:
            # With tpd minimum missing, subtracting the whole reference
            # response from a zero-delay transfer even predicts acausal
            # arrivals. Do not classify this sensitivity as a physical edge.
            assert abs(q['bound_ns']+.9436254726368)<1.e-8 and q['table_ns']==0.
        assert q['bus_hi_spare_mV']<0 and q['bare_slew_ns_V']>10
    d=[q for q in rows if q['check']=='setup']
    assert sum(float(r['spare_ns'])<0 for r in d)==32
    example=[r for r in d if float(r['source_ohm'])==float(r['series_ohm'])==22.]
    assert len(example)==8 and .185<min(float(r['spare_ns'])for r in example)<.186
    hold=[r for r in rows if r['check']=='hold']
    assert len(hold)==240 and sum(float(r['arrival_ns'])<0 for r in hold)==120
    pair=[r for r in rows if float(r['source_ohm'])==float(r['series_ohm'])==22.]
    assert -.3555<min(float(r['spare_ns']) for r in d)<-.3553
    assert 3.529<max(float(r['input_Vmax']) for r in pair)<3.530
    assert 3.645<max(float(r['socket_Vmax']) for r in pair)<3.646
    assert any(float(r['input_Vmax'])>3.6 for r in rows)
    assert any(float(r['socket_Vmax'])>4.68 for r in rows)
    assert sum(float(r['spare_ns'])<0 and r['check']=='hold' for r in rows)==60


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--jobs',type=int,default=1)
    cli.add_argument('--simulate',action='store_true')
    args=cli.parse_args()
    assert __debug__ and 1<=args.jobs<=4
    with FILE.open() as f:
        rows=list(csv.DictReader(f))
    check(rows)
    for col,value in (('model','other'),('table_ns','1'),('bus_hi_spare_mV','0'),
                      ('arrival_ns','nan'),('max_C','125'),('deck','stale')):
        try:
            check([dict(rows[0],**{col:value}),*rows[1:]])
        except (ValueError,AssertionError):
            continue
        raise ValueError(col+' slipped through')
    if args.simulate:
        assert run(args.jobs)==FILE.read_bytes()
    print('480 NC7SV08 transfers, 32 setup screens short, six rejected mutations. HOLD')


if __name__=='__main__':
    main()
