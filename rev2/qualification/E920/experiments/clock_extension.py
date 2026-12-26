"""Challenge the two U806 alternatives including shutdown, setup and current."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
from hashlib import sha256
import math
from pathlib import Path
import re
import clock_mbb as mb
import clock_logic as gate
import clock_ramp as ramp

HERE=Path(__file__).resolve().parent
PANELS=(('make',mb.setup,mb.timing,48),('overlap',mb.trip,mb.options,172),
        ('shunt',ramp.solve,ramp.options,204),('shunt-split',ramp.solve,ramp.split,288),
        ('shunt-din',ramp.receiver,ramp.timings,96))


def audit(name,d,size):
    assert len(d)==size==len({r['deck'] for r in d})
    for r in d:
        assert r['status']=='HOLD' and re.fullmatch('[0-9a-f]{64}',r['deck'])
        assert all(math.isfinite(v) for v in r.values() if isinstance(v,float))
    if name in ('make','shunt-din'):
        for r in d:
            assert r['check'] in ('setup','hold')
            k=1 if r['check']=='hold' else -1
            assert abs(r['spare_ns']-r['original_spare_ns']-k*(r['now_ns']-r['original_ns']))<1.e-7
            assert r['check']=='setup' or r['spare_ns']>0.
            if name=='shunt-din':
                assert abs(r['additional_uA']-20.1*3.49*(r['shunt_pF']+.32))<1.e-6
                assert r['additional_uA']>90.
        setup=[r for r in d if r['check']=='setup']
        assert len(setup)==size//2
        assert sum(r['spare_ns']<0. for r in setup)==(16 if name=='make' else 26)
        if name=='make':
            assert all(r['spare_ns']<-2.3 if r['trial']=='MBB' else
                  (r['spare_ns']>0.)==(r['load_pF']<=3.75) for r in setup)
        else:
            assert all(r['spare_ns']<0 for r in setup if r['shunt_pF']==4.)
        return
    for r in d:
        assert abs(r['low_spare_mV']-(.25*3.41-r['highest_post_V'])*1.e3)<1.e-5
        assert abs(r['to80_ns']+r['low_after_join_ns']-80.)<1.e-7
        assert r['to80_ns']>61.
        assert 0.<=r['post_rise_mV']<1279.
        assert r['post_rise_mV']==0. or r['low_spare_mV']<0.
        assert min(r['port_min_V'],r['receiver_min_V'])<0.
    if name=='overlap':
        assert sum(r['post_rise_mV']>0 for r in d)==30
        assert sum(r['post_rise_mV']>0 and r['trial']=='MBB' for r in d)==22
        assert all((r['injected_pC']==20)==(r['post_rise_mV']>0)
                      for r in d if r['trial']=='shunt')
        assert min(r['receiver_min_V'] for r in d)<-1.
    else:
        assert not any(r['post_rise_mV'] for r in d)
        assert min(r['low_spare_mV'] for r in d)>100.
        assert sum(r['stalled_ps']!='' for r in d)==(3 if name=='shunt' else 0)
        if name=='shunt-split':
            q=[r for r in d if r['position']=='near' and r['damp_ohm']==39.]
            assert len(q)==72 and min(r['receiver_min_V'] for r in q)>0.
            assert min(r['port_min_V'] for r in q)<-.012


def parse(path):
    with path.open() as f:
        return [{k:(v if k in ('check','move','position','deck','status','trial','stalled_ps')
                     else float(v)) for k,v in r.items()} for r in csv.DictReader(f)]


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--simulate',action='store_true')
    p.add_argument('--jobs',type=int,choices=range(1,9),default=2)
    a=p.parse_args()
    if not __debug__:
        p.error('Enable assertions')
    hi,lo,_=gate.permissive()
    assert hi<2. and lo<.4
    service=[r for r in gate.read('logic-demand') if r['running']=='True' and r['model']=='coherent'
        and r['tag']=='125C' and float(r['parasitic_pF'])<=2. and float(r['CAN_MHz'])<=4.02]
    spare=min(float(r['enabled_spare_uA']) for r in service)
    assert abs(spare-22.25190035)<1.e-6 and .5*3.49*20.1>spare
    for name,run,inputs,n in PANELS:
        path=HERE/('clock-'+name+'-HOLD.csv')
        rows=parse(path)
        audit(name,rows,n)
        total=0
        for k,v in [('deck',''),('status','measured'),('post_rise_mV',float('nan')),
                ('spare_ns',0.),('to80_ns',-1.),('port_min_V',.5),('additional_uA',0.)]:
            if k not in rows[0]:
                continue
            try:
                bad=dict(rows[0],**{k:v})
                if k=='port_min_V':
                    bad['receiver_min_V']=0.
                audit(name,[bad,*rows[1:]],n)
            except AssertionError:
                total+=1
            else:
                raise AssertionError((name,k))
        if a.simulate:
            with ThreadPoolExecutor(max_workers=a.jobs)as pool:
                fresh=list(pool.map(run,inputs()))
            assert mb.emit(fresh)==path.read_bytes(),name
        print(name,n,'rows',total,'rejections',sha256(path.read_bytes()).hexdigest()[:12],flush=True)
    print('808 timing and withdrawal screens including adverse results. HOLD')


if __name__=='__main__':
    main()
