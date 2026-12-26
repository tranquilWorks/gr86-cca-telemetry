"""Audit terminal arrays, recompute safety margins and keep adverse model results."""
from collections import Counter, defaultdict
import argparse
import json
import math
from pathlib import Path
import sys

from verify import HERE, SOURCES, PORTS, VARIANTS, compare
import gate_budget
import outlet
import passive as p
import transition
from readback import EXPECTED, ADDED, CHANGED

def read(name):
    return p.read(HERE/(name+'-HOLD.csv'))


def reject(fn,*args):
    try:
        fn(*args)
    except (AssertionError,ValueError,KeyError,IndexError):
        return 1
    raise AssertionError(('undetected corruption',fn.__name__))


def partinfo(kind,actual):
    digest,counts=EXPECTED[kind]
    keys='footprints tracks vias pads fill_layers nets components pin_keys'.split()
    assert actual['extracted']==digest
    assert dict(zip(keys,counts,strict=True))==actual['counts']
    assert actual['pins_added']=={r:list(v) for r,v in ADDED[kind].items()}
    assert {k:x['mpn'] for k,x in actual['trial_parts'].items()}==CHANGED[kind]


def observe(rows):
    for row in rows:
        ratio=float(row['ratio'])
        good=ratio<=.00130
        assert row['off']=='True' and int(row['verify'])==2*good
        assert row['result']==('sweep' if good else 'installed fit ratio exceeds 0.00130')
        assert float(row['after_droop_uV'])>0.
        assert 0<float(row['coarse_pair'])<=.006 and 0<float(row['transition_pair'])<=.006
        assert 0<float(row['transition'])<=.00130 and 0<float(row['coarse'])<=.00130
    counts=Counter(r['case'] for r in rows)
    assert counts==dict.fromkeys(('compact','compact470','extra_swing','split_top','higher_abs'),250)
    for label in counts:
        block=[r for r in rows if r['case']==label]
        accepted=sum(r['result']=='sweep' for r in block)
        assert 0<accepted<250 and all(int(r['accepted'])==accepted for r in block)
        if label=='compact':
            assert accepted==201
            assert {tuple(float(r[k]) for k in 'ABCD') for r in block}=={(20000.,499.,16000.,499.)}
            assert min(float(r['after_droop_uV']) for r in block)>787.
    return counts


def check_ramp(tag,items):
    issued=tag in ('issued','candidate')
    active=tag=='candidate'
    cases=list(transition.designs(issued,active))
    if active:
        cases.extend(transition.installed(HERE,cases))
    assert len(items)==len(cases)==(664 if active else 136),(tag,len(items),len(cases))
    numbers='min_V max_V pre_V post_V foot_min foot_max reg_min reg_max switch_peak switch_min peak_A sink_A guard_mV'.split()
    grouped=defaultdict(list)
    for r,(label,a) in zip(items,cases,strict=True):
        def get(k):return float(r[k])
        def close(k,v,tol=1e-8):
            assert math.isclose(get(k),v,rel_tol=2e-10,abs_tol=tol),(tag,label,k,get(k),v)
        assert r['case']==label and r['mode']==a['mode'] and r['board']==tag and r['port']==a['port']
        for k,x,default in (
            ('step','sign',None),('feed_nF','ff',None),('resistance','scale',None),
            ('C507_ESR','bank_R',None),('TCJ_ESR','chip_R',None),('drift_ohm','drift',None),
            ('off_uA','leak',None),('imposed_uV','host',None),('damping','zeta',.5),('bandwidth','bw',2500.),
            ('lead_nH_per_mm','wire',.2),('start_us','step_time',5.),('slew_us','jump',.1),
            ('harness_uF','stub',0.),('local_mA','load',.85 if a['sign']<0 else .55),
            ('wire_limit_ohm','wire_limit',0.),('foot_shift_uV','foot_shift',None),
            ('outlet_shift_uV','return_shift',None)):
            v=a.get(x,default)
            if v is None:
                assert r[k]==''
            else:
                close(k,v)
        close('installed_ohm',14.3 if active else 14. if issued else 14.1)
        close('step_ns',min(get('slew_us')/6.,.075)*1000./a.get('refine',1.))
        assert all(math.isfinite(get(k)) for k in numbers)
        assert 0<=get('kcl_nA')<100 and 0<=get('settled_uV')<2 and 0<=get('servo_uV')<2
        for k in ('pre_V','post_V'):
            assert get('min_V')-2e-5<=get(k)<=get('max_V')+2e-5
        assert get('peak_A')>0 and get('switch_peak')>=get('switch_min')
        close('guard_mV',1000*min(get('min_V')-4.905,5.095-get('max_V')),1.e-6)
        close('switch_spare_mA',1000*(.080-get('switch_peak')),1.e-6)
        close('source_spare_mA',1000*(.480-.005-get('reg_max')*get('peak_A')/(4.65*.70)),1.e-6)
        grouped[label].append(r)
    result=[]
    for label,block in grouped.items():
        mark=lambda name:min(float(x[name]) for x in block)
        bad=lambda name:sum(float(x[name])<0. for x in block)
        k='guard_mV'
        worst=min(block,key=lambda x:float(x[k]))
        result.append(dict(board=tag,case=label,total=len(block),voltage_misses=bad(k),
             current_misses=bad('switch_spare_mA'),source_misses=bad('source_spare_mA'),
             sink_demand=bad('sink_A'),min_mV=mark(k),
             switch_mA=mark('switch_spare_mA'),source_mA=mark('source_spare_mA'),
             min_drive_A=mark('sink_A'),port=worst['port'],case_mode=worst['mode'],
             step=worst['step'],feed_nF=worst['feed_nF'],bank_ESR=worst['C507_ESR'],
             chip_ESR=worst['TCJ_ESR'],status='HOLD'))
    return result


def proofs():
    broken=0
    for kind in VARIANTS:
        original=json.loads((HERE/(kind+'-HOLD.json')).read_bytes())
        partinfo(kind,original)
        broken+=reject(partinfo,kind,dict(original,extracted='0'*64))
        broken+=reject(partinfo,kind,dict(original,pins_added={}))
    crops=read('meter')
    observe(crops)
    broken+=reject(observe,crops[:-1])
    broken+=reject(observe,[dict(crops[0],off='False'),*crops[1:]])
    heat=read('temperature')
    assert len(heat)==6 and any(int(r['refused'])>0 for r in heat)
    assert all(int(r['admitted'])+int(r['refused'])==340 for r in heat)
    for tag in ('oil','film'):
        rows=read(tag+'-return')
        assert len(rows)==10 and {r['scope']for r in rows}=={'primary','overload'}
        assert all(float(r['combined_ppm'])>0. for r in rows)
        assert all((r['mesh_mm']=='envelope')==(int(r['cases'])>1260)for r in rows)
    for tag,issued,array,candidate in zip(SOURCES,(True,False,False,True),
            (False,False,True,False),(False,False,False,True),strict=True):
        sample=read(tag+'-fine')
        copper=[r for r in sample if r['net']=='GND']
        assert len(copper)==441
        for values in (copper[:-1],copper[1:]+[copper[-1]],
            [dict(copper[0],err_A='1e-6'),*copper[1:]],
            [dict(copper[0],transfer_mOhm='-1.'),*copper[1:]]):
            broken+=reject(p.reduce_net,'GND',values,'fine')
        p.unpack(HERE,issued,'fine',array,candidate)
    return broken


def reports():
    results={k:p.render(v) for k,v in p.summarize(HERE).items()}
    results.update(host=p.render(gate_budget.output(HERE)),outlet=outlet.render(HERE))
    failures=proofs()
    records=[]
    for board in PORTS:
        step=read(board+'-step')
        summary=check_ramp(board,step)
        records.extend(summary)
        for data in (step[1:],step+[step[-1]],list(reversed(step))):
            failures+=reject(check_ramp,board,data)
        for change in ({'board':'bad'},{'source_spare_mA':'480'},{'kcl_nA':'100'},
                       {'guard_mV':'250.'},{'switch_spare_mA':'80'},{'feed_nF':'0'}):
            failures+=reject(check_ramp,board,[dict(step[0],**change),*step[1:]])
    assert failures==62
    results['response']=p.render(records)
    print('Independent step cases',sum(r['total'] for r in records),'mutations',failures,flush=True)
    return results


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--graph',type=Path,nargs='+')
    ap.add_argument('--write',action='store_true')
    a=ap.parse_args()
    if not __debug__ or a.graph and a.write:
        ap.error('require assertions and independent modes')
    if a.graph:
        for file in a.graph:
            p.check_graph(file)
        return
    for k,t in reports().items():
        filename=k+'-HOLD.csv'
        if a.write:
            (HERE/filename).write_bytes(t.encode())
        compare(filename,t.encode())


if __name__=='__main__':
    main()
