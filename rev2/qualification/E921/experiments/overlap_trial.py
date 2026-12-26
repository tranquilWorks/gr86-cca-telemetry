"""Offline adverse controls for the separate A08 warm PG check."""
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import json

import overlap as p


def write(root,value,suffix):
    key=sha256(value).hexdigest()
    (root/(key+'.'+suffix)).write_bytes(value)
    return key


def specimen(root,tag):
    trace=write(root,b'SYNTHETIC-A08-PG-'+tag.encode(),'bin')
    # Exactly at each inclusive limit. Use the lower measured 38.5 mOhm.
    drop=929600*38500//1000-100000
    def period(a,b,j,s=12000):
        return dict(begin_ns=a,end_ns=b,tx_peak_nv=drop,demand_peak_ua=920000,
                    winding_peak_ua=1245000,u801_peak_ua=j,u405_peak_ua=s,
                    r415_peak_ua=100000,c409_min_uv=3450000,c409_max_uv=3700000,
                    past_min_uv=4905500,past_max_uv=5094500)
    return dict(raw_sha256=trace,unresolved=False,arm_ns=500000,
                on_ns=14000040,core75_ns=14000000,clock_open_ns=None,bus_open_ns=None,
                recovery_ns=14000400,edge_error_ns=50,switch_error_ns=50,
                switch_idle_ns=14024900,sg_low_ns=13900000,sg_high_ns=13999600,
                sg_low_uv=2511000,sg_high_uv=2535000,sg_error_uv=1000,rise_error_uv=1000,
                u801_pre_min_ua=15000,tx_uohm=39000,tx_error_uohm=500,
                shunt_upper_uohm=39000,tx_error_nv=100000,winding_error_ua=5000,
                divider_upper_ua=400,demand_error_ua=10000,u801_error_ua=10,
                u405_error_ua=1000,r415_error_ua=1000,c409_error_uv=10000,rail_error_uv=5000,
                intervals=[period(0,14010000,198000),
                           period(14010000,14024850,198000,499000),
                           period(14024850,154000140,90)])


def main():
    assert __debug__
    with TemporaryDirectory() as tmp:
        root=Path(tmp)
        run=root/'metadata.json'
        meta=json.loads(p.TEMPLATE.read_bytes())
        meta.update(serial='fixture',unit='test',instrument_record='test',lot='L1')
        meta['artifacts']['interruption_review']['acquisition_id']='test'
        run.write_text(json.dumps(meta))
        base=dict(identity=p.archive.identify(meta,'test','socket-ramp'),
                  events=[specimen(root,'A'),specimen(root,'B')])
        b=base['events'][1]
        b.update(clock_open_ns=14000010,bus_open_ns=14000110)
        def check(doc):
            key=write(root,json.dumps(doc).encode(),'json')
            return p.load(run,root,key)
        result=check(base)
        assert len(result)==2 and result[0]==result[1]
        assert all(result[0][k]==0 for k in ('r128_spare_ua','coil_spare_ua',
                   'tail_spare_ns','demand_spare_ua','quiet_spare_ua'))
        count=0
        def reject(action):
            nonlocal count
            try:
                action()
            except (ValueError,KeyError,TypeError):
                count+=1
                return
            raise AssertionError('accepted damaged PG evidence')
        def event(change=None,at=None):
            doc=deepcopy(base)
            row=doc['events'][1]
            if at is not None:
                row=row['intervals'][at]
            row.update(change)
            reject(lambda:check(doc))
        # Retain the original issue-257 nominal ordering as a negative.
        event(dict(clock_open_ns=14000010,bus_open_ns=14000020))
        event(dict(clock_open_ns=14000010,bus_open_ns=14000109))
        event(dict(sg_low_ns=600000,sg_high_ns=699600))
        event(dict(sg_low_ns=13899699))
        event(dict(sg_high_ns=13999099))
        for slot in (0,1):
            for peak in (243991,350000):
                event(dict(u801_peak_ua=peak),slot)
        inclusive=deepcopy(base)
        row=inclusive['events'][1]
        row.update(sg_low_ns=13899200,sg_high_ns=13999100)
        row['intervals'][0]['u801_peak_ua']=243990
        assert check(inclusive)==result
        for name,v in dict(arm_ns=0,core75_ns=13999999,clock_open_ns=13999999,
                           bus_open_ns=13999999,switch_idle_ns=14024901,switch_error_ns=51,
                           recovery_ns=14000099,sg_low_uv=2532000,sg_low_ns=13999600,
                           sg_high_ns=14000000,u801_pre_min_ua=110,tx_uohm=38999,
                           tx_error_uohm=501,shunt_upper_uohm=43241,divider_upper_ua=401,
                           tx_error_nv=100001,demand_error_ua=10001,unresolved=True,
                           u801_error_ua=11,unknown=2,edge_error_ns=True,intervals=[]).items():
            event({name:v})
        # These damaged PG-only records used to pass with the same
        # shunt and switch extinction margins as a real capture.
        event(dict(clock_open_ns=14000020,bus_open_ns=14000010))
        event(dict(clock_open_ns=14001201,bus_open_ns=14001450))
        event(dict(clock_open_ns=160000000,bus_open_ns=170000000))
        event(dict(on_ns=14001201,intervals=b['intervals'][:2]+[
            dict(b['intervals'][2],end_ns=154100000)]))
        event(dict(bus_open_ns=14001201))
        event(dict(clock_open_ns=14001201,bus_open_ns=None))
        event(dict(switch_idle_ns=14000500,on_ns=14000601,intervals=[
            dict(b['intervals'][0],end_ns=14000450),
            dict(b['intervals'][2],begin_ns=14000450,end_ns=154100000)]))
        event(dict(intervals=[dict(b['intervals'][0],end_ns=13950000,u801_peak_ua=50),
                               dict(b['intervals'][0],begin_ns=13950000)]+b['intervals'][1:]))
        for loss in (510000,13500000,13999949):
            head=b['intervals'][0]
            event(dict(intervals=[dict(head,end_ns=loss),
                                  dict(head,begin_ns=loss,end_ns=loss+1,c409_min_uv=3429999),
                                  dict(head,begin_ns=loss+1)]+b['intervals'][1:]))
        edge=deepcopy(base)
        edge['events'][1]['bus_open_ns']=14001200
        assert check(edge)==result
        for name in p.FIELDS:
            if '_error_' in name:
                event({name:0})
        exact=b['intervals'][1]['tx_peak_nv']
        for name,v in dict(begin_ns=14010001,end_ns=14024851,tx_peak_nv=exact+1,
                           winding_peak_ua=1245001,demand_peak_ua=920001,u405_peak_ua=499001,
                           past_min_uv=4905499,past_max_uv=5094501,c409_max_uv=3770001,
                           r415_peak_ua=931001,tx_peak_fake=1).items():
            event({name:v},1)
        # Both known R128 counterexamples, even if the independent
        # demand and period-averaged current appear acceptable.
        for apparent in (930473,932815):
            event(dict(tx_peak_nv=(apparent-400)*38500//1000-100000),1)
        event(dict(u801_peak_ua=91),2)
        event(dict(end_ns=154000139),2)
        event(dict(c409_min_uv=3429999),0)
        event(dict(u801_peak_ua=14999),0)
        event(dict(u405_peak_ua=30000),0)
        event(dict(raw_sha256=base['events'][0]['raw_sha256']))
        event(dict(raw_sha256='a'*64))
        reject(lambda:check(dict(base,identity=dict(base['identity'],unit='wrong'))))
        reject(lambda:check(dict(base,events=[])))
        ref=write(root,json.dumps(base).encode(),'json')
        reject(lambda:p.load(run,root,'e'*64))
        run.write_text(json.dumps(dict(meta,board_sha='0'*64)))
        reject(lambda:p.load(run,root,ref))
        run.write_text(json.dumps(meta))
        blob=root/(b['raw_sha256']+'.bin')
        blob.write_bytes(b'altered')
        reject(lambda:p.load(run,root,ref))
        blob.unlink()
        blob.symlink_to(root/(base['events'][0]['raw_sha256']+'.bin'))
        reject(lambda:p.load(run,root,ref))
        blob.unlink()
        blob.hardlink_to(root/(base['events'][0]['raw_sha256']+'.bin'))
        reject(lambda:p.load(run,root,ref))
        print('Warm PG supplement. Both positive controls,',count,'refusals. HOLD')


if __name__=='__main__':
    main()
