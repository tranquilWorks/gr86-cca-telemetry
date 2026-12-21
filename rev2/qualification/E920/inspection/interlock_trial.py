"""Independent A08 exports, fail-closed evidence and edge boundaries."""
import csv
import json
import os
from pathlib import Path
import sys
import tempfile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'operator'))
import interlock as gate
import interlock_prepare as prep

count=0
PHASES='mount write sync rollover ble loss'.split()
PROFILE={'020':20000,'100':100000,'20225':202250,'250':250000,'plateau':250000,'pg':0}


def refuse(why,fn):
    global count
    try:
        fn()
    except ValueError as error:
        assert str(error)=='interlock '+why,(why,str(error))
        count+=1
    else:
        raise AssertionError(why)


def sample(mode,stim='actual',offset=0,opened=0):
    up=mode=='held'
    end=(1300 if up else 2200)-12
    return dict(od15_ns=0 if stim=='pg' else 113,trigger_err_uv=0 if stim=='pg' else 100,
        slew_floor_uv_us=PROFILE.get(stim,210000),start_ns=-180000000,core_ns=-200,clear_ns=-50,
        q_ns=124,on_ns=313,sel1_ns=312,sel4_ns=311,sel10_ns=310,bus_open_ns=end,
        last_pass_ns=end,edge_err_ns=5,origin_err_ns=6,skew_ns=1,
        through_ns=800000,valid_to_ns=end+13,logic_min_uv=3126051,logic_max_uv=3450000,
        level_err_uv=10000,on_max_uv=340000,sel_max_uv=440000,u803_low_uv=340000,
        logic_valid_ns=-170000000,arm_ns=-149999988,
        tap_abs_uv=7800,pwm_late_uv=39800,pwm_early_uv=41800,rail_err_uv=200,
        diff_a_uv=4900,diff_b_uv=4900,diff_err_uv=100,
        c810_ff=493400,ref_extra_ff=24900,ref_cap_err_ff=100,
        tau_low_ns=3610,tau_high_ns=4240,tau_err_ns=10,
        c811_ff=16270,mon_ff=24950,mon_err_ff=50,
        input_mid_ff=350,ref_mid_ff=1450,return_ff=1450,mid_err_ff=50,
        clear_low_uv=790000,gpio_offset_ps=5000000 if up else offset,gpio_err_ps=250,
        tx_busy_ns=781221,lost=0,slips=0,rearm=0,credited=0,open_before_q=opened,
        clk_open_high=0,host_rises=0,socket_extra=0,socket_unresolved=0)


def sweep(mode='release',stim='actual'):
    if mode=='held':return [sample(mode,stim)]
    return [sample(mode,stim,-500000,1)]+[sample(mode,stim,i*4000) for i in range(-26,27)]


def checks():
    for mode in ('held','release'):
        edge=sample(mode)
        gate.trial(edge,mode,'actual')
        boundary=dict(edge,through_ns=edge["bus_open_ns"]+10012,tx_busy_ns=0)
        gate.trial(boundary,mode,'actual')
        gate.trial(dict(boundary,through_ns=boundary["through_ns"]+1),mode,'actual')
        refuse('short clock tail',lambda:gate.trial(
            dict(boundary,through_ns=boundary["through_ns"]-1),mode,'actual'))
        for key in gate.TIMES:
            refuse('isolation deadline',lambda:gate.trial(
                dict(edge,**{key:edge['bus_open_ns']+1}),mode,'actual'))
        for delay in (2450,3000):
            refuse('isolation deadline',lambda:gate.trial(dict(edge,last_pass_ns=delay),mode,'actual'))
        for key,val,why in [('edge_err_ns',0,'timing uncertainty'),('skew_ns',0,'timing uncertainty'),
             ('origin_err_ns',0,'timing uncertainty'),('level_err_uv',0,'monitor supply'),
             ('valid_to_ns',edge['valid_to_ns']-1,'nonpositive rail slack'),
             ('through_ns',3011,'nonpositive rail slack'),
             ('through_ns',3012,'short clock tail'),('socket_extra',1,'late socket clock'),
             ('socket_unresolved',1,'late socket clock'),('clk_open_high',2,'late socket clock'),
             ('host_rises',-1,'late socket clock'),
             ('bus_open_ns',edge['last_pass_ns']-13,'transfer after isolation'),
             ('tx_busy_ns',799989,'capture loss, rearm or credit'),
             ('gpio_offset_ps',800000000,'request trace span'),
             ('gpio_offset_ps',-180000120000,'request trace span'),
             ('logic_valid_ns',-169999999,'logic dwell'),('arm_ns',-149999989,'logic dwell'),
             ('tap_abs_uv',7801,'rail distortion'),('pwm_late_uv',39801,'rail distortion'),
             ('pwm_early_uv',41801,'rail distortion'),('rail_err_uv',0,'rail distortion'),
             ('diff_a_uv',4901,'comparator margins'),('diff_b_uv',4901,'comparator margins'),
             ('diff_err_uv',0,'comparator margins'),
             ('c810_ff',493401,'reference capacitance'),('c810_ff',446599,'reference capacitance'),
             ('ref_extra_ff',5099,'reference capacitance'),('ref_extra_ff',24901,'reference capacitance'),
             ('ref_cap_err_ff',0,'reference capacitance'),('tau_low_ns',3609,'reference pole'),
             ('tau_high_ns',4241,'reference pole'),('tau_err_ns',0,'reference pole'),
             ('c811_ff',15729,'loaded input capacitance'),('c811_ff',16271,'loaded input capacitance'),
             ('mon_ff',24951,'loaded input capacitance'),('mon_ff',16369,'loaded input capacitance'),
             ('mon_err_ff',0,'loaded input capacitance'),('input_mid_ff',349,'divider capacitance'),
             ('ref_mid_ff',1451,'divider capacitance'),('return_ff',1451,'divider capacitance'),
             ('mid_err_ff',0,'divider capacitance'),('logic_min_uv',3126050,'monitor supply'),
             ('logic_max_uv',3450001,'monitor supply'),('clear_low_uv',790001,'disable levels'),
             ('on_max_uv',340001,'disable levels'),('sel_max_uv',440001,'disable levels'),
             ('u803_low_uv',340001,'disable levels'),('gpio_err_ps',0,'GPIO42 uncertainty'),
             ('lost',1,'capture loss, rearm or credit'),('rearm',1,'capture loss, rearm or credit'),
             ('credited',1,'capture loss, rearm or credit'),('slips',1,'capture loss, rearm or credit'),
             ('tx_busy_ns',800001,'capture loss, rearm or credit'),('edge_err_ns',True,'event fields'),
             ('start_ns',-203,'prehistory'),('od15_ns',800000,'comparator coverage')]:
            refuse(why,lambda:gate.trial(dict(edge,**{key:val}),mode,'actual'))
        refuse('request trace span',lambda:gate.trial(
            dict(edge,start_ns=-9600000,gpio_offset_ps=-9600120000),mode,'actual'))
        gate.trial(dict(edge,c810_ff=446600,ref_extra_ff=5100,c811_ff=15730,mon_ff=16050),mode,'actual')
    early=dict(sample('held'),gpio_offset_ps=1000*(1288-124+12)+250)
    refuse('early request withdrawal',lambda:gate.trial(early,'held','actual'))
    gate.trial(dict(early,gpio_offset_ps=early['gpio_offset_ps']+1),'held','actual')
    refuse('false PG voltage origin',lambda:gate.trial(sample('held'),'held','pg'))
    refuse('trigger uncertainty',lambda:gate.trial(dict(sample('held','020'),trigger_err_uv=121),'held','020'))
    def case(events):
        return dict(stimulus='250',mode='release',trigger_nv=6780109980,events=events)
    raw=sweep(stim='250')
    gate.measure(case(raw))
    for bad,why in [(raw[1:],'fully open control'),(raw[:1]+raw[2:],'early sweep coverage'),
        (raw[:-1],'late sweep coverage'),
        ([dict(raw[0],gpio_offset_ps=-104500)]+raw[1:],'open control overlaps sweep'),
        (raw[:-1]+[dict(raw[-1],open_before_q=1)],'inconsistent open control'),(raw[:4]+raw[5:],'phase gap or duplicate'),
        (raw[:4]+raw[3:],'phase gap or duplicate'),(raw[:27]+[dict(raw[27],last_pass_ns=2189)]
          +raw[28:],'isolation deadline')]:
        refuse(why,lambda:gate.measure(case(bad)))
    for obsolete in (6748322504,6786341671,6775723093,6732109980,6765113119,6780109979):
        refuse('late trigger',lambda:gate.measure(dict(case(raw),trigger_nv=obsolete)))


def rows(path):
    with path.open('w') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow(prep.HEAD)
        for j,phase in enumerate(PHASES):
            rates=(10000,20000)
            plan=[(rates[j%2],'actual',m)for m in ('held','release')]
            if phase=='mount':
                plan.extend((hz,wave,mode)for hz in rates for wave in PROFILE for mode in ('held','release'))
            for i,(hz,stim,mode) in enumerate(plan):
                name=f'{phase}-{i}.raw'
                (path.parent/name).write_text('synthetic '+name)
                for r in sweep(mode,stim):
                    if stim=='100':
                        r.update(clk_open_high=1,host_rises=99 if hz==10000 else 198)
                    w.writerow([phase,i,name,hz,stim,mode,0 if stim=='pg' else 6780109980,
                                *[r[k]for k in prep.HEAD[7:]]])


def physical(root):
    src=root/'instrument'
    src.mkdir()
    run=src/'run.json'
    meta=dict({k:'dry-'+k for k in gate.BIND},artifacts=dict(interruption_review=dict(
        acquisition_id='a'*32)))
    run.write_text(json.dumps(meta))
    dest=root/'vault'
    table=src/'events.csv'
    rows(table)
    result=prep.stage(run,table,dest)
    assert len(list(dest.glob('*.scope')))==36
    assert len(list(dest.glob('*.owner.json')))==36
    indices=json.loads((dest/'indices.json').read_text())
    assert result==indices
    rows_in=[dict(phase=k,t_us='0',interlock_index=result[k])for k in PHASES]
    os.environ['GR86_A08_RAW']=str(dest)
    os.environ['GR86_I05_CUSTODY']=str(root/'ledger')
    gate.verify(meta,src,rows_in)
    refuse('fresh directory required',lambda:prep.stage(run,table,dest))
    for key in gate.BIND:
        refuse('unit or acquisition',lambda:gate.verify(dict(meta,**{key:'other'}),src,rows_in))
    refuse('phase order',lambda:gate.verify(meta,src,rows_in[:1]*2))
    refuse('phase coverage',lambda:gate.verify(meta,src,rows_in[:1]))
    index=indices['mount']
    witness=dest/(index+'.json')
    data=witness.read_bytes()
    doc=json.loads(data)
    first=doc['cases'][0]['raw_sha256']
    scope=dest/(first+'.scope')
    owner=dest/(first+'.owner.json')
    def test():
        gate.verify(meta,src,rows_in)
    for path,why in ((witness,'index digest'),(scope,'waveform digest')):
        old=path.read_bytes()
        path.write_bytes(old+b' ')
        refuse(why,test)
        path.write_bytes(old)
    old=owner.read_bytes()
    owner.write_text(json.dumps(dict(index=index,slot=1)))
    refuse('scope owner',test)
    owner.write_text('{"index":"a","index":"b"}')
    refuse('duplicate property',test)
    owner.write_bytes(old)
    linked=scope.with_suffix('.alias')
    os.link(scope,linked)
    refuse('empty or linked raw data',test)
    scope.unlink()
    scope.symlink_to(linked)
    refuse('raw file missing or linked',test)
    scope.unlink()
    refuse('raw file missing or linked',test)
    linked.rename(scope)
    test()
    original=table.read_text()
    for case,why in [(original.replace('mount-1.raw','mount-0.raw'),'slot or file'),
                     (original.replace('mount-1.raw','../mount.raw'),'slot or file'),
                     (original.replace('mount,0,','mount,1,',1),'slot or file'),
                     (original.replace('mount,0,','sync,0,',1),'phase order'),
                     (original.replace('10000,020','10000,100'),'case order'),
                     (original.replace('mount,0,mount-0.raw,10000','mount,0,mount-0.raw,20000'),'case order')]:
        table.write_text(case)
        refuse(why,lambda:prep.stage(run,table,root/'failed'))
        assert not (root/'failed').exists()
    # Recreate authentic index, per-slot ownership and waveform digests.
    # Stopped-host and high-CLK records on separate rows are insufficient.
    for speed,minimum,over in (('10000',99,102),('20000',198,202)):
        for mode in ('held','release'):
            for update,why in [
                (dict(host_rises=minimum-1),'no high clock opening under drive'),
                (dict(clk_open_high=0),'no high clock opening under drive'),
                (dict(host_rises=over),'host clock count'),
                (dict(socket_extra=1),'late socket clock'),
                (dict(socket_unresolved=1),'late socket clock')]:
                with table.open('w') as f:
                    w=csv.DictWriter(f,prep.HEAD,lineterminator='\n')
                    w.writeheader()
                    for row in csv.DictReader(original.splitlines()):
                        if row['speed_khz']==speed and row['mode']==mode and row['stimulus']=='100':
                            row.update(update)
                        w.writerow(row)
                refuse(why,lambda:prep.stage(run,table,root/'failed'))
                assert not (root/'failed').exists()
    table.write_text(original)
    (src/'mount-1.raw').write_bytes((src/'mount-0.raw').read_bytes())
    refuse('repeated capture',lambda:prep.stage(run,table,root/'failed'))
    print('PASS 24 isolation profiles and 12 actual phase records, scope provenance and terminal clearance')


if __name__=='__main__':
    if not __debug__:raise SystemExit('Assertions required')
    checks()
    with tempfile.TemporaryDirectory() as tmp:physical(Path(tmp).resolve())
    print('PASS',count,'independent interlock refusals. Synthetic HOLD.')
