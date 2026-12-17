import argparse,copy,datetime,sys,tempfile
from pathlib import Path
from inspect_run import *
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'procurement'))
import quote

parser=argparse.ArgumentParser(description='Disposable first-article inspection controls. No equipment.')
mode=parser.add_mutually_exclusive_group()
mode.add_argument('--template',action='store_true',help='regenerate the blank draft and run the full suite')
mode.add_argument('--challenge',action='store_true',help='original independent E9.9 cases only')
mode.add_argument('--challenge-910',action='store_true',help='independent SD, display, review and UTC cases')
mode.add_argument('--challenge-911',action='store_true',help='independent E9.11 power, SD and retest challenges')
mode.add_argument('--only',choices=['outage','backoff','setup','sd','box','review','routine','utc'],help='one focused group')
options=parser.parse_args()
def reject(call):
    try:call()
    except (ValueError,KeyError):return
    raise AssertionError('accepted bad input')
def artificial(mode):
    charge,off=(2,10) if mode=='first' else (300,1800)
    n=-charge*100
    yield dict(start_s=-charge-.01,end_s=-charge,vin_min_V=0,vin_max_V=.01,backup_min_V=0,backup_max_V=.01)
    while n<off*100:
        step=1 if mode=='first' or -100<=n<=100 or n==-charge*100 else min(100,(-100-n if n<-100 else off*100-n))
        power=3.3 if n<0 else 0
        volts=.01 if n==-charge*100 else 2.15
        yield dict(start_s=n/100,end_s=(n+step)/100,vin_min_V=power,vin_max_V=power,backup_min_V=volts,backup_max_V=volts+.01)
        n+=step
for mode in ('first','retained'):
    rows=list(artificial(mode))
    assert retention(rows,mode,.01)==2.14
    for change in [dict(backup_min_V=-.3),dict(backup_min_V=float('nan')),dict(vin_max_V=3.3),dict(end_s=0)]:
        fail=rows.copy()
        fail[-1]=dict(fail[-1],**change)
        reject(lambda:retention(fail,mode,.01))
    reject(lambda:retention(rows[1:],mode,.01))
    reject(lambda:retention(rows[:-1],mode,.01))
    rows[-1].update(backup_min_V=.088,backup_max_V=.09)
    if mode=='first':assert retention(rows,mode,.01)==.078
    else:reject(lambda:retention(rows,mode,.01))
print('PASS first crank characterized, 30-minute floor enforced, 13 rejected faults')
with tempfile.TemporaryDirectory() as d:
    assert inspect(Path(d))['status']=='BLOCKED'
    (Path(d)/'run.json').write_text('{"kind":"synthetic"}')
    reject(lambda:inspect(Path(d)))
m=dict(c206_case_upper_C=75,installed_error_psi=.4,installed_limit_psi=1,max_visible_gap_ms=50.008,manual_restarts=0,unmarked_reboots=0,loaded_j401=0,sd_during_bulk_ramp=0,
       reset_delay_min_ms=190,reset_delay_max_ms=395,c206_settle_ms=110.02,bulk_at_write_mA=3.75,
       bleed_upper_mA=3.3,leak_upper_mA=.15,charge_upper_mA=.2,branch_error_mA=.1,
       dwell_ms=20,time_uncertainty_ms=.01,sense_release_margin_mV=8,sense_run_margin_mV=13,
       sd_peak_mA=175,esp_ble_peak_mA=230,
       F1_combined_peak_A=1.62,display_recovery_s=3,can_s=1,oil_s=2,sd_s=2.07802,ble_s=2,cold_fix_s=50,hot_fix_s=4,can1_tx=0,can1_ack=0,can1_active_errors=0,
       steady_resets=0,crank_resets=1,hidden_loss=0,stale_healthy=0,junction_upper_C=119,oil_board_min_V=4.999,
       oil_board_max_V=5.001,remote_min_V=4.979,remote_max_V=4.981,harness_drop_mV=22,sensor_load_mA=74,
       combined_drain_upper_uA=75,rs485_min_guard_us=220,rs485_wire_Hz=20,visible_Hz=20,presentation_latency_ms=30.008,
       u121_total_peak_A=.92,main_fuse_A=.75,screen_peak_A=.90,u151_efficiency=.83,u1401_efficiency=.81,
       enclosure_ambient_C=59,thermal_resistance_C_per_W=43,usb_min_ohm=84,usb_max_ohm=98,ratio_error=.000394)
limits(m)
for key in m:reject(lambda:limits(dict(m,**{key:0 if key in ('combined_drain_upper_uA','presentation_latency_ms','display_recovery_s') else 99999})))
for key in ('logger_sha','display_sha'):assert key not in m
print('PASS empty and synthetic evidence blocked and all',len(m),'limit breaches rejected')
limits(dict(m,main_fuse_A=.71,screen_peak_A=.9,F1_combined_peak_A=1.61))
for change in [dict(c206_settle_ms=195,reset_delay_min_ms=300),dict(c206_settle_ms=180),dict(c206_settle_ms=179.99),
               dict(visible_Hz=30),dict(bulk_at_write_mA=3.44),dict(charge_upper_mA=.501)]:
    reject(lambda:limits(dict(m,**change)))
a=list(artificial('retained'))
i=next(i for i,r in enumerate(a) if r['start_s']==0)
for tick in (-.0000001,.0000001):
    reject(lambda:retention(a[:i]+[dict(a[i],start_s=tick)]+a[i+1:],'retained',.01))
reject(lambda:retention(a[:i]+a[i-1:],'retained',.01))
reject(lambda:retention(a[:i-100]+[dict(a[i-100],end_s=-.1)]+a[i-10:],'retained',.01))
cross=a[:i-100]+a[i-10:]
cross[-len(a[i-10:])-1]=dict(a[i-101],end_s=-1.1)
cross.insert(i-100,dict(a[i-100],start_s=-1.1,end_s=-.1))
reject(lambda:retention(cross,'retained',.01))
assert retention(a[:-1]+[dict(a[-1],backup_min_V=2.01)],'retained',.01)==2
reject(lambda:retention(a[:-1]+[dict(a[-1],backup_min_V=2.0099999)],'retained',.01))
print('PASS exact limits, 100 ns gaps, coarse crossing, retention boundary, design versus unit guard')
template=dict(display_epoch_us=None,bus_edge_error_us=None,installed_boot='',calibration_sha256='',parent_run=None,parent_sha256=None,owner_refs='U401',cycle_ids=[],concurrent_load=False,serial='',board_sha=digest(root/'cad/GR86_Rev1.kicad_pcb'),lot='',run_id='',reviewer_id='',qualification_lead='',time_error_us=None,window_us=[None,None],
              channels=dict.fromkeys('analyzer power_peaks branch_currents loom display_wire presentation first retained reset_and_bulk receiver bus_turns ble_events'.split(),''),
              kind='physical',display_sku='28141',logger_board='B3-E9',backup_part='FMR0H104ZF',unit='',harness='',operator='',calibration_crc='',
              media='',environment='',decoder='E9.9',inspection='E9.11',utc_date='',instrument_record='',uncertainty_V=None,
              logger_sha=digest(root/'checks/images/cca_telemetry.ino.bin'),display_sha=digest(root/'checks/images/dash.ino.bin'),
              measured_bounds=dict.fromkeys(m),artifacts={k:dict(file='',sha256='') for k in required})
template['artifacts']['record.csv']['file']='record.csv'
for keys in acquisitions.SOURCES.values():template['artifacts'][keys[0]]['acquisition_id']=''
template['artifacts']['presentation']['acquisition_id']=''
if options.template:Path(__file__).with_name('run-template.json').write_text(json.dumps(template,indent=2)+'\n')
for n in (25,50):
    r=quote.requests(n)
    t=datetime.date(2026,12,14)
    reject(lambda:quote.audit(r,n,t))
    for a in r:
        a.update(issuer='SIM',quote_id='S',quote_date=t.isoformat(),valid_through=t.isoformat(),lifecycle='active',
                 allocated=a['required'],moq=1,loss=0,buy=a['required'],unit_usd='1',lead_days=14,approved_route=quote.physical(a['refs'],{'U401'}))
    for change in [dict(mpn='wrong'),dict(allocated=0),dict(valid_through='2025-01-01'),dict(loss=1),dict(unit_usd='NaN')]:
        reject(lambda:quote.audit([dict(r[0],**change)]+r[1:],n,t))
    import io,contextlib
    with contextlib.redirect_stdout(io.StringIO()):assert quote.audit(r,n,t)==367*n+len(quote.services)
print('PASS synthetic 25 and 50 quote checks and 12 rejected incomplete or invalid returns')

for bad in [['U401'],['U152'],['C407','C407'],['C407','R122','R123']]:
    reject(lambda:quote.selection(bad))
reject(lambda:quote.audit(r,n,t,quote.selection(['R122'])))
print('PASS owner cap, restricted exceptions, duplicate and wrong quote rejected')

# Exercise the actual manifest path in scratch space. Never persist mock measurements.
with tempfile.TemporaryDirectory() as d:
    folder=Path(d)/'TEST'
    folder.mkdir()
    run=copy.deepcopy(template)
    for key,v in run.items():
        if v=='':run[key]='TEST'
    run.update(cycle_ids=['A','B'],concurrent_load=True,unit='02:00:00:00:00:09',calibration_crc='ABCDEF12',instrument_record='instruments',reviewer_id='independent',qualification_lead='qualifier',time_error_us=4,window_us=[0,60000000],
               channels={k:'test_'+k for k in template['channels']},utc_date='2026-01-01',uncertainty_V=.01,measured_bounds=m)
    evidence=root/'checks/82e'
    import subprocess
    sys.path.insert(0,str(root/'firmware-source/firmware/rev1/tests'))
    from test_storage_worker import StorageWorker
    StorageWorker.setUpClass()
    with tempfile.TemporaryDirectory() as scratch:
        (Path(scratch)/'AABBCCDD.GR1').write_text('old')
        worker=subprocess.check_output([StorageWorker.e9,'normal'],cwd=scratch,text=True)
    StorageWorker.tmp.cleanup()
    assert (evidence/'worker.csv').read_text()==worker
    stamps,=csv.DictReader(worker.splitlines())
    def history(lag=993):
        attempts={}
        for key,offset in [('A',0),('B',3205000)]:
            item={k:int(v)+offset for k,v in stamps.items()}
            if key=='B':item['sync']=item['write']+lag*1000
            attempts[key]=[dict(item,attempt=1,lost=0)]
        return json.dumps(attempts)
    print('Compiled clock fixture us',stamps)
    evidence=root/'checks/019'
    sim=json.loads((evidence/'host-station.json').read_text())
    run.update(utc_date=sim['date'],calibration_crc=sim['crc'],decoder='E9.9',inspection='E9.11')
    readback=(evidence/'host-station.json.post_cycle.uart').read_bytes().decode('ascii')
    def raw_adc(channel,v):
        a,b,c,d=sim['fits'][channel]
        return f'{a+(v-c)*(b-a)/(d-c):.10f}'
    run['calibration_sha256']=hashlib.sha256(readback.encode()).hexdigest()
    from phase_test import proof_for
    from link_test import link, check_link, stimulus, ORIGIN
    link_rows=link()
    run.update(display_epoch_us=ORIGIN,bus_edge_error_us=14)
    sim['installed_boot']=run['installed_boot']='0000000000000003'
    arch={k:v for k,v in dict(sim,mode='fixture',power_trace='power_cycle').items() if k!='installed_boot'}
    (folder/'station').write_text(json.dumps(arch))
    from retest_test import observation, receipt, fresh_a01, separate_boot
    primary={v[0]:k for k,v in acquisitions.SOURCES.items()}
    for key,meta in run['artifacts'].items():
        if key in primary:
            meta['acquisition_id']=receipt(run,primary[key])['acquisition_id']
        path=folder/key
        if primary.get(key) in acquisitions.TOPICS:
            path.write_text(observation(run,primary[key]))
        elif key in ('first','retained'):
            rows=list(artificial(key))
            if key=='first':rows[-1].update(backup_min_V=.088,backup_max_V=.09)
            with path.open('w',newline='') as f:
                w=csv.DictWriter(f,fieldnames=list(rows[0]))
                w.writeheader()
                w.writerows(rows)
        elif key=='record.csv':
            with Path(__file__).with_name('record.csv').open() as f:records=list(csv.DictReader(f))
            for r in records:
                r.update({k:run[k] for k in ('lot','unit','serial','run_id','operator','board_sha','logger_sha','display_sha','instrument_record','utc_date')})
                r.update(population(run),boot_before=sim['before_boot'],boot_after=sim['after_boot'],installed_boot=run['installed_boot'])
                if r['test_id']=='A09':r['result']='PENDING'
                else:r.update(result='PASS',measured='test',uncertainty='test',scope='test',
                    evidence=' '.join(acquisitions.SOURCES[r['test_id']]),**receipt(run,r['test_id']))
                if r['test_id']=='I06':r.update(reviewer=run['qualification_lead'],sign_date=run['utc_date'])
                if r['test_id']=='I07':r.update(reviewer=run['reviewer_id'],sign_date=run['utc_date'],operator_minutes=25,owner_minutes=10,rework_minutes=0,first_pass='yes',rework_cause='none')
            def write_record(target,items):
                with target.open('w',newline='') as f:
                    writer=csv.DictWriter(f,list(items[0]))
                    writer.writeheader()
                    writer.writerows(items)
            write_record(path,records)
        elif key=='calibration_readback':path.write_bytes(readback.encode())
        elif key=='configuration':
            from routine import fields
            cfg={k:run.get(k,'TEST') for k in fields}
            cfg.update(stencil=digest(root/'checks/plots-HOLD.zip'),calibration_due='2027-01-01')
            path.write_text(json.dumps(cfg))
        elif key=='instruments':
            path.write_text(json.dumps(dict(power=dict(probe='PROBE1',certificate='synthetic',
                clock='test_power_peaks',cal='2026-01-01',due='2027-01-01',bandwidth_Hz=40000,
                required_Hz=30000,sample_Hz=100000,range_mA=200,floor_mA=3))))
        elif key=='probe_zero':
            path.write_text('t_us,probe,clock,clipped,offset_mA,offset_u\n'
                            '-20,PROBE1,test_power_peaks,0,0.1,3\n'
                            '70120,PROBE1,test_power_peaks,0,-0.2,3\n')
            (evidence.parent/'f45'/'synthetic-probe_zero.csv').write_bytes(path.read_bytes())
        elif key in ('power_peaks','sd_activity'):
            phases=('boot','mount','write','sync','retry','reconnect','droop','steady')
            if key=='power_peaks':
                path.write_text('t_us,phase,load,media,rf_dBm,esp_mA,esp_u,sd_mA,sd_u,u121_mA,u121_u,c206_C,c206_u,tj_C,tj_u,bulk_upper_mA,v3_floor_V,v3_peak_V,v3_ripple_mV,probe,clock,clipped,charge_upper_mA,sd_enabled,sd_traffic\n'+
                    ''.join(f'{j*10000+t},{phase},CAN+BLE+SD+display,TEST,0,225,5,{170 if j else 0},5,910,10,73,2,116,3,{4 if j else 80},3.29,3.43,25,PROBE1,test_power_peaks,0,{.2 if j else 76},{int(j>0)},{int(j>0 and t==50)}\n'
                            for j,phase in enumerate(phases) for t in range(0,101,10)))
            else:
                path.write_text('t_us,phase,end_us,event_us,clock,media,enabled,traffic,bytes\n'+
                    ''.join(f'{j*10000},{phase},{j*10000+100},{j*10000+50},test_power_peaks,TEST,{int(j>0)},{action},{512 if j else 0}\n'
                            for j,(phase,action) in enumerate(zip(phases,['none','init','write','fsync','retry','write','write','write']))))
            assert (evidence.parent/'f45'/('synthetic-'+key+'.csv')).read_bytes()==path.read_bytes()
        elif key=='ble_events':
            path.write_text('t_us,cycle,automatic\n1000000,A,1\n4998980,B,1\n')
        elif key=='attempts':path.write_text(history())
        elif key=='reset_and_bulk':
            def trace(sd=int(stamps['enable'])//1000,wr=int(stamps['write'])//1000,detect=100,
                      bs=int(stamps['enable'])//1000+205,bw=int(stamps['write'])//1000+205,lag=993,ready=25,slow=0,extend=0):
                yield 't_us,cycle,sense,reset_n,worker,detect,sd,write,bleed_mA,leak_mA,residual_mA,error_mA,total_mA,kind,input_good,F1_lower_V,card_ready,recording_ready,D101_upper_V,U121_lower_V,ignition,gate,io_seen'
                for cycle,base,reset,start,end in [('A',0,190,sd,wr),('B',3000,395,bs,bw)]:
                    limit=lag if cycle=='B' else (int(stamps['sync'])-int(stamps['write']))//1000
                    crossing=slow if slow and cycle=='B' else -1
                    for i in range(-3,end+limit+2+(extend if cycle=='B' else 0)):
                        levels=','.join(str(int(i>=x)) for x in (0,reset,reset+10,detect,start,end))
                        currents='3.3,.15,.2,.1,3.65' if i>=90 else '3.3,.15,10,.1,13.45'
                        kind='cold' if cycle=='A' else 'restored'
                        yield f'{(base+i)*1000},{cycle},{levels},{currents},{kind},{int(i>=crossing)},{12 if i>=crossing else 12-.006*(crossing-i) if crossing>0 else 0},{int(i>=start+ready)},{int(i>=end+limit)},.70,{10 if i>=0 else 0},{int(i>=-2)},{int(i>=-1)},{int(i>=start+ready)}'
            path.write_text('\n'.join(trace())+'\n')
        elif key=='branch_currents':
            path.write_text('t_us,main_A,screen_A,main_error_A,screen_error_A\n0,.74,.86,.01,.01\n10,.71,.89,.01,.01\n')
        elif key=='pressure_plan':
            path.write_text(json.dumps(dict(serial=run['serial'],harness=run['harness'],approved_by=run['reviewer_id'],
                approved_on=run['utc_date'],limit_psi=1,bands=[2,2,2],calibration_sha256=run['calibration_sha256'],loads_mA=[15,73],temperatures_C=[0,60],pressures_psi=[0,150])))
        elif key in ('loom','pressure'):
            from pressure_test import grid,encode,recording
            points=grid(sim,run)
            if key=='loom':path.write_text(encode(points))
            else:path.write_bytes(recording(sim,points))
        elif key in link_rows:
            from pressure_test import encode
            path.write_text(encode(link_rows[key]))
        elif key=='presentation':
            path.write_text('t_us,frame,id,glyph_psi\n'+''.join(f'{i*50000+30000+j*10000},{5*(i+1)+j},{i},{stimulus(i)/6894.757:.1f}\n'
                for i in range(-1,1200) for j in range(5)))
        elif key=='phase':
            path.write_text(proof_for(folder,run,'installed',3))
        elif key=='station':pass
        elif key=='calibration_pre':
            path.write_bytes((evidence/'host-station.json.pre_cycle.uart').read_bytes())
        else:path.write_text('synthetic test '+key)
        meta.update(file=key,sha256=digest(path))
    from sd_test import refresh
    refresh(folder,run)
    from box_test import setup as setup_box
    setup_box(folder,run,link_rows)
    from review_test import reviews, retime
    reviews(folder,run)
    def review():
        (folder/'run.json').write_text(json.dumps(run))
        return inspect(folder)
    result=review()
    assert result['status']=='MANUAL REVIEW REQUIRED' and not result['automatic_release']
    assert result['results']['first_lower_V']==.078
    import subprocess
    def cli(accepted,why=''):
        if accepted and not run['parent_run']:
            reviews(folder,run)
        (folder/'run.json').write_text(json.dumps(run))
        p=subprocess.run([sys.executable,str(Path(__file__).with_name('inspect_run.py')),str(folder)],capture_output=True,text=True)
        report=json.loads(p.stdout)
        assert not report['automatic_release'] and report['status']==('MANUAL REVIEW REQUIRED' if accepted else 'REJECT'),(p.stdout,p.stderr)
        assert p.returncode==int(not accepted) and why in (report['status'] if accepted else report['reason']),(p.stdout,p.stderr)
        return report
    cli(True,'MANUAL REVIEW REQUIRED')
    sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'tools'))
    from fixture99 import Trial
    from phase_test import check_phase
    trial=Trial(folder,run,cli)
    if options.template:
        # A schema illustration only. No unit manifest, raw files or signature.
        examples=dict(kind='synthetic',automatic_release=False,
                      note='Abbreviated software fixtures. Never submit as evidence.',
                      startup_uart=trial.doc('startup_uart'),display_runs=trial.doc('display_runs'),
                      issued_recovery=trial.doc('issued_recovery'),phase=trial.doc('phase'),
                      qualification=trial.doc('qualification'),reviewer=trial.doc('reviewer'),
                      csv_first_rows={k:trial.rows(k)[0] for k in
                          ('display_wire','issued_analyzer','analyzer','trace_oil','bus_turns','receiver','presentation')})
        from outage_test import synthetic
        native=synthetic(examples['display_runs'],run)
        examples['first_interruption']={k:v for k,v in native.items()
            if k.startswith('retained-at_hello/') and k.endswith('.json')}
        camera=examples['first_interruption']['retained-at_hello/camera.json']['data']
        camera['frames']=camera['frames'][:2]+camera['frames'][-2:]
        (root/'checks/240/examples.json').write_text(json.dumps(examples,indent=2)+'\n')
    if options.challenge:
        from challenge99 import challenge
        challenge(trial,trace)
        sys.exit(0)
    if options.challenge_911 or (not options.challenge_910 and options.only in (None,'outage','backoff')):
        if options.only!='backoff':
            from outage_test import checks as check_outages
            check_outages(trial,options.challenge_911)
            if options.challenge_911:
                from review_test import review_checks
                review_checks(trial,link_rows,False,outage=True)
        if options.only!='outage':
            from backoff_test import checks as check_backoff
            check_backoff(trial,trace,options.challenge_911)
        if options.challenge_911 or options.only:sys.exit(0)
    extra=options.challenge_910
    if options.only in (None,'sd'):
        from sd_test import sd_checks
        sd_checks(trial,trace,extra)
    if options.only in (None,'box'):
        from box_test import box_checks
        box_checks(trial,extra)
    if options.only in (None,'review'):
        from review_test import review_checks
        review_checks(trial,link_rows,extra)
    if options.only in (None,'utc'):
        from utc_test import checks
        checks(extra)
    if options.only=='routine':
        from routine_test import exercise
        exercise(folder,run,cli)
    if options.only or extra:sys.exit(0)
    from retest_test import late_stop
    late_stop(trial)
    from isolation_test import check_isolation
    check_isolation(trial)
    from loaded_test import check_loaded
    check_loaded(trial)
    check_link(trial)
    check_phase(trial)
    from recovery_test import check_recovery
    check_recovery(trial,trace)
    import challenge98
    challenge98.article(folder,run,sim, baseline=False)
    def bad_file(k,transform,why):
        path=folder/k
        raw=path.read_text()
        changed=transform(raw)
        assert raw!=changed
        path.write_text(changed)
        run['artifacts'][k]['sha256']=digest(path)
        cli(False,why)
        path.write_text(raw)
        run['artifacts'][k]['sha256']=digest(path)
    bad_file('reset_and_bulk',lambda _: '\n'.join(trace(bs=7045,bw=7085))+'\n','late recording')
    bad_file('reset_and_bulk',lambda _: '\n'.join(trace(lag=3915))+'\n','late recording')
    # Both limits include two independent edge errors. Reaching 180 or
    # 420 on an uncorrected trace must fail before inspecting a summary.
    def reset_change(raw,cycle,edge):
        lines=raw.splitlines()
        for i in range(1,len(lines)):
            fields=lines[i].split(',')
            if fields[1]==cycle:
                t=int(fields[0])//1000-(3000 if cycle=='B' else 0)
                fields[3]=str(int(t>=edge))
                if cycle=='B' and t<edge:fields[4]='0'
                lines[i]=','.join(fields)
        return '\n'.join(lines)+'\n'
    bad_file('reset_and_bulk',lambda x:reset_change(x,'A',180),'reset release')
    bad_file('reset_and_bulk',lambda x:reset_change(x,'B',420),'reset release')
    bad_file('reset_and_bulk',lambda x:x.replace('-1000,A,0,0,0,0,0,0,3.3,.15,10,.1,13.45,cold,1,12,0,0,.70,0,1,1',
                       '-1000,A,0,0,0,0,0,0,3.3,.15,10,.1,13.45,cold,1,12,0,0,.70,0,1,0'),'missing gate')
    bad_file('reset_and_bulk',lambda x:x.replace('880000,A,1,1,1,1,1,1,3.3,.15,.2,.1,3.65',
        '880000,A,1,1,1,1,1,1,3.3,.15,10,.1,13.45'),'renewed charging')
    bad_file('reset_and_bulk',lambda x:x.replace('3.3,.15,.2,.1,3.65','3.3,.15,10,.1,13.45'),'missing edge')
    print('PASS reset uncertainty at both limits, missing prehistory, missing dwell, post-write recharge')
    def replace_file(k,raw):
        (folder/k).write_text(raw)
        run['artifacts'][k]['sha256']=digest(folder/k)
        if k=='attempts':refresh(folder,run)
    # A short contact bounce that the worker saw must be corroborated by
    # an open interval. A powered retry must show an off edge and discharge.
    saved_trace=(folder/'reset_and_bulk').read_text()
    raw=list(csv.DictReader(io.StringIO(saved_trace)))
    entries=loads(history())
    good=entries['A'][0]
    bounce=dict(good,detect=801000,enable=None,access=None,mount=None,write=None,sync=None,abort=802000)
    entries['A']=[bounce,dict(good,attempt=2)]
    replace_file('attempts',json.dumps(entries))
    replace_file('reset_and_bulk',encode([dict(r,detect=0) if r['t_us']=='802000' else r for r in raw]))
    cli(True,'MANUAL REVIEW')
    entries['A']=[dict(good,mount=None,write=None,sync=None,abort=870000),
                  dict(good,attempt=2,detect=1024000,enable=1059000,access=1084000,mount=1084000,write=1099000,sync=2092000)]
    replace_file('attempts',json.dumps(entries))
    raw=list(csv.DictReader(trace(sd=1059,wr=1099)))
    m['sd_s']=2.09302
    for row in raw:
        if row['cycle']=='A':
            t=int(row['t_us'])
            row.update(sd=int(839000<=t<870000 or t>=1059000),card_ready=int(t>=1084000),write=int(t>=1099000),
                       io_seen=int(864000<=t<870000 or t>=1084000))
    replace_file('reset_and_bulk',encode(raw))
    cli(True,'MANUAL REVIEW')
    bad_file('attempts',lambda s:s.replace('870000','871000'),'unmatched failed SD pulse')
    entries['A']=[dict(entries['A'][1],attempt=1)]
    replace_file('attempts',json.dumps(entries))
    cli(False,'missing attempt')
    replace_file('attempts',history())
    m['sd_s']=2.07802
    replace_file('reset_and_bulk',saved_trace)
    print('PASS seated bounce and failed powered retry, missing attempt and wrong off edge rejected')
    def change_row(text,index=0,**values):
        data=list(csv.DictReader(io.StringIO(text)))
        data[index].update(values)
        return encode(data)
    for key,value,reason in [('accepted',0,'unaccepted'),('validity',0,'unaccepted'),('boot','F'*16,'mismatched'),
              ('hello_us',-1900000,'HELLO expiry'),('t_us',30001,'frame before'),
              ('pressure_Pa',20,'unaccepted'),('oil_gap_upper_us',5001,'oil service gap')]:
        bad_file('receiver',lambda s:change_row(s,1,**{key:value}),reason)
    for values,reason in [(dict(start_us=25207),'guard'),(dict(end_us=36793),'guard'),
                          (dict(resume_us=27207),'during bus turnaround'),
                          (dict(resume_us=60000),'logger resume'),(dict(poll=8),'poll order')]:
        bad_file('bus_turns',lambda s:change_row(s,1,**values),reason)
    # At 248 us raw turnaround, subtract both analyzer edge errors.
    run['bus_edge_error_us']=24
    m['rs485_min_guard_us']=200
    cli(True,'MANUAL REVIEW')
    run['bus_edge_error_us']=24.5
    cli(False,'guard')
    run['bus_edge_error_us']=14
    m['rs485_min_guard_us']=220
    radio=(folder/'ble_events').read_text()
    replace_file('reset_and_bulk','\n'.join(trace(extend=2922))+'\n')
    replace_file('ble_events',change_row(radio,1,t_us=7998980))
    m['ble_s']=5
    cli(True,'MANUAL REVIEW')
    bad_file('ble_events',lambda s:change_row(s,1,t_us=7998981),'late or unsupported BLE')
    bad_file('ble_events',lambda s:change_row(s,1,automatic=0),'late or unsupported BLE')
    replace_file('ble_events',radio)
    replace_file('reset_and_bulk',saved_trace)
    m['ble_s']=2
    bad_file('power_peaks',lambda s:change_row(s,27,charge_upper_mA='.500001'),'renewed charging')
    bad_file('power_peaks',lambda s:change_row(s,27,sd_mA='5'),'unresolved load')
    print('PASS actual guard at 200 us, receiver acceptance, age, oil gap 5000/5001, BLE 5 s and 1 us late, residual charge and SD uncertainty')
    from startup_test import check_startup
    check_startup((folder/'reset_and_bulk').read_text(),replace_file,cli)
    replace_file('attempts',history(3914))
    bad_file('reset_and_bulk',lambda _: '\n'.join(trace(lag=3914))+'\n','unreconciled sd_s')
    profile=(folder/'reset_and_bulk')
    before=profile.read_bytes()
    profile.write_text('\n'.join(trace(lag=3914))+'\n')
    run['artifacts']['reset_and_bulk']['sha256']=digest(profile)
    run['measured_bounds']['sd_s']=4.99902
    cli(True,'MANUAL REVIEW REQUIRED')
    profile.write_bytes(before)
    run['artifacts']['reset_and_bulk']['sha256']=digest(profile)
    replace_file('attempts',history())
    run['measured_bounds'].update(sd_s=2.01702,ble_s=1.939)
    replace_file('reset_and_bulk','\n'.join(trace(slow=60))+'\n')
    cli(True,'MANUAL REVIEW REQUIRED')
    profile.write_bytes(before)
    run['artifacts']['reset_and_bulk']['sha256']=digest(profile)
    run['measured_bounds'].update(sd_s=2.07802,ble_s=2)
    bad_file('reset_and_bulk',lambda _: '\n'.join(trace(sd=831,ready=20))+'\n','early card ready')
    bad_file('reset_and_bulk',lambda x:x.replace('50000,A,1,','50000,A,0,',1),'early pulse')
    bad_file('reset_and_bulk',lambda x:x.replace('838000,A,1,1,1,1','838000,A,1,1,1,0',1),'early SD')
    bad_file('attempts',lambda x:x.replace('1872000','1800000'),'stale retry stamps')
    bad_file('attempts',lambda x:x.replace('"lost": 0','"lost": 1'),'worker history')
    bad_file('reset_and_bulk',lambda x:x.replace('restored,1,12,1,0,.70,10','restored,0,11,1,0,.70,10',1),'early pulse')
    bad_file('attempts',lambda x:x.replace('864000','859000',1),'attempt access')
    print('PASS cold worker, restored worker + delayed sync, early stable SENSE, 630/20 ms negatives, stale retry and lost attempt rejection')
    bad_file('display_wire',lambda x:x.replace('2010000,40,'+str(stimulus(40))+',2000000','1999000,40,'+str(stimulus(40))+',1989000'),'sustained wire rate')
    for field in ('commands','readings','residuals','retest','open_signal','calibrated'):
        bad_file('station',lambda x:json.dumps({k:v for k,v in json.loads(x).items() if k!=field}),'')
    for key in ('calibration_pre','calibration_readback'):
        bad_file(key,lambda x:x[:-1],'calibration digest')
    bad_file('station',lambda x:x.replace('CAL ADC SIG','CAL ADC EXC',1),'out-of-order')
    bad_file('station',lambda x:x.replace('CAL BOOT 0000000000000002','CAL BOOT 0000000000000001',1),'nonce')
    bad_file('station',lambda x:x.replace('"ratio_upper": ','"ratio_upper": 1, "hidden": ',1),'station replay')
    print('PASS compiled SHOW bytes through adapter, persisted station, paired arithmetic and inspector. Missing command, reading, residual, retest, changed nonce or truncated raw rejected.')
    from pressure_test import vectors
    vectors(folder,run,sim,evidence,cli)
    bad_file('loom',lambda x:x.replace('L1T1P1','L0T0P0'),'duplicate')
    bad_file('loom',lambda x:x.replace(',73,1,4.492',',71.99,1,4.492'),'step outside')
    bad_file('pressure_plan',lambda x:x.replace('[15, 73]','[15, 17]'),'ambiguous steps')
    bad_file('calibration_readback',lambda x:x.replace('0.1000000','0.1100000'),'calibration digest')
    bad_file('reset_and_bulk',lambda x:x.replace('restored,1,12,0,0,.70,0','restored,1,12,0,0,1.15,0'),'unsupported cold path drop')
    for old,new,why in [('3.29,3.43','3.20,3.43','3V3 envelope'),('TEST,0,225','TEST,3,225','power profile'),('225,5','238,5','esp_ble_peak'),
                        ('910,10','925,10','u121_total_peak'),('116,3,4','116,3,6','write overlap')]:
        bad_file('power_peaks',lambda x:x.replace(old,new),why)
    for k,old,new,why in [('power_peaks','225,5,170,5','225,5,0,5','unresolved load'),
        ('power_peaks','PROBE1,test_power_peaks,0','PROBE1,test_power_peaks,1','clipping'),
        ('power_peaks','20000,write','20001,write','window coverage'),
        ('sd_activity',',fsync,512',',fsync,0','unresolved load'),
        ('sd_activity','20100,20050','20100,22000','activity alignment'),
        ('sd_activity','10000,mount','10000,other','missing load case'),
        ('sd_activity','TEST,1,retry','WRONG,1,retry','activity alignment'),
        ('instruments','40000','20000','bandwidth'),('instruments','2027','2025','calibration')]:
        bad_file(k,lambda x:x.replace(old,new),why)
        print('REJECT',k,why)
    (evidence.parent/'f45'/'synthetic-unresolved.csv').write_text((folder/'power_peaks').read_text().replace('225,5,170,5','225,5,0,5'))
    # 20,050 us decoded write with ±8 us relative uncertainty. At 100 kS/s
    # we need both brackets (20,040, 20,060) and the sample between them.
    original_peaks=(folder/'power_peaks').read_text()
    original_activity=(folder/'sd_activity').read_text()
    def write_pulse(times):
        points=list(csv.DictReader(io.StringIO(original_peaks)))
        for row in points:
            if row['phase']=='write' and int(row['t_us']) not in times:
                row['sd_mA']='0'
        write_record(folder/'power_peaks',points)
        run['artifacts']['power_peaks']['sha256']=digest(folder/'power_peaks')
    for support in [{20040},{20050},{20060},{20040,20060},{20040,20050},{20050,20060}]:
        write_pulse(support)
        cli(False,'unresolved load')
    write_pulse({20040,20050,20060})
    cli(True,'MANUAL REVIEW REQUIRED')
    # 20052+8 lands exactly on the right bracket. One more microsecond
    # requires the 20070 sample too, even when the nominal current is high.
    replace_file('sd_activity',original_activity.replace('20100,20050','20100,20052'))
    cli(True,'MANUAL REVIEW REQUIRED')
    replace_file('sd_activity',original_activity.replace('20100,20050','20100,20053'))
    cli(False,'unresolved load')
    write_pulse({20040,20050,20060,20070})
    cli(True,'MANUAL REVIEW REQUIRED')
    replace_file('power_peaks',original_peaks)
    replace_file('sd_activity',original_activity)
    print('PASS displaced and one-sided SD pulses blocked, full event brackets and between-sample boundaries verified')
    # Even a self-consistently rehashed non-nominal configuration must fail.
    saved=copy.deepcopy(run)
    artifacts={k:(folder/k).read_bytes() for k in ('station','calibration_readback','calibration_pre','pressure_plan','loom')}
    altered=readback.replace('0.1000000','0.1100000').replace('0.9000000','0.9100000')
    new_hash=hashlib.sha256(altered.encode()).hexdigest()
    for k,raw in artifacts.items():
        (folder/k).write_bytes(raw.replace(run['calibration_sha256'].encode(),new_hash.encode()).replace(
            b'0.1000000',b'0.1100000').replace(b'0.9000000',b'0.9100000'))
        run['artifacts'][k]['sha256']=digest(folder/k)
    run['calibration_sha256']=new_hash
    damaged=json.loads((folder/'station').read_text())
    damaged['pre_sha256']=new_hash
    (folder/'station').write_text(json.dumps(damaged))
    run['artifacts']['station']['sha256']=digest(folder/'station')
    cli(False,'nominal calibration only')
    for k,raw in artifacts.items():(folder/k).write_bytes(raw)
    run=saved
    p=folder/'loom'
    raw=p.read_text()
    p.write_text(raw.replace(',73,1,4.492',',72.99,1,4.492'))
    run['artifacts']['loom']['sha256']=digest(p)
    cli(True,'MANUAL REVIEW REQUIRED')
    p.write_text(raw)
    run['artifacts']['loom']['sha256']=digest(p)
    print('PASS cold and restored startup including 7085 ms rejection, 21/19 wire rejection, power margins, nominal calibration and 72.99 mA measured step')
    for args,why in [((115,191),'early SD'),((200,230),'early SD'),((830,880),'early SD'),
                     ((840,859),'early first write'),((840,880,810),'early SD')]:
        bad_file('reset_and_bulk',lambda _: '\n'.join(trace(*args))+'\n',why)
    for k,old,new,why in [('loom',',5,4.98,',',5.10,4.75,','loom readings'),
                          ('branch_currents','.74,.86','.74,.89','combined_peak'),
                          ('presentation','80000,10,1,30.1','80000,10,1,30.0','camera'),
                          ('reset_and_bulk','200000,A,1,1,1,1,0,0,3.3,.15,.2,.1,3.65','200000,A,1,1,1,1,0,0,3.3,.15,8,.1,11.45','renewed charging'),
                          ('reset_and_bulk','160000,A,1,0,0,1,0','160000,A,1,0,0,1,1','early SD'),
                          ('reset_and_bulk','190000,A,1,1','190000,A,1,0','unreconciled reset'),
                          ('record.csv',',PASS,',',FAIL,','failed or incomplete'),
                          ('record.csv',',U401,366,',',C407 U401,365,','traveler identity'),
                          ('record.csv',sim['before_boot'],'C'*16,'traveler identity'),
                          ('station','"after_boot": "'+sim['after_boot'],'"after_boot": "'+sim['before_boot'],'retention')]:
        bad_file(k,lambda text:text.replace(old,new,1),why)
    bad_file('presentation',lambda text:'\n'.join([text.splitlines()[0]]+text.splitlines()[3:]),'pre-roll')
    bad_file('display_wire',lambda x:x.splitlines()[0]+'\n'+''.join(
        f'{i*50000+10000},{i},{275790+i%2},{i*50000},1,0,{link_rows["display_wire"][i+1]["sequence"]}\n' for i in range(-1,1200)),'ambiguous rendered')
    bad_file('display_wire',lambda x:x.splitlines()[0]+'\n'+''.join(
        f'{i*50000+10000},{i},{stimulus(i)},{i//2*100000},1,0,{link_rows["display_wire"][i+1]["sequence"]}\n' for i in range(-1,1200)),'source time')
    print('PASS reset edges, worker, detect, settling, write, pre-roll, duplicate source, same glyph, 1200 real changes in synthetic frames')
    bias=((.90*4.822+.030)/4.911-.9)*187.5
    assert -1.92<bias<-1.91
    def alter_pressure(text):
        rows=list(csv.DictReader(text.splitlines()))
        for r in rows:
            if r['load_mA']=='73' and r['reference_psi']=='150':
                r.update(board_V=4.911,remote_V=4.822,supply_mV=59,return_mV=30,
                         board_sig_V=4.3698,remote_sig_V=4.3398,logger_ratio=.8898,signal_adc_V=raw_adc('SIG',4.449))
        return encode(rows)
    bad_file('loom',alter_pressure,'fitted ADC')
    # Keep drop, current and all electrical summaries consistent. Isolate the
    # installed pressure decision by changing only the reference measurement.
    bad_file('loom',lambda x:x.replace(',150,0.1,60',',150,1.1,60'),'installed_error_psi')
    bad_file('pressure_plan',lambda x:x.replace('"limit_psi": 1','"limit_psi": 3'),'installed target')
    print('PASS installed vs board error, adverse harness example psi',bias)
    for k in ('lot','serial','owner_refs','run_id','parent_run'):
        before=run[k]
        run[k]='C407 U401' if k=='owner_refs' else run['run_id'] if k=='parent_run' else 'changed'
        reject(review)
        run[k]=before
    (folder/'record.csv').rename(folder/'saved')
    cli(False)
    (folder/'saved').rename(folder/'record.csv')
    from routine_test import exercise
    exercise(folder,run,cli)
    # A prior failure can be superseded, never silently replaced.
    prior=folder.parent/'old'
    prior.mkdir()
    base_meta=copy.deepcopy(run)
    base_records=copy.deepcopy(records)
    original_inputs={k:(folder/k).read_bytes() for k in ('reset_and_bulk','scope_power','startup_uart','phase','pressure')}
    parent=copy.deepcopy(run)
    parent.update(run_id='old')
    import shutil
    for name in run['artifacts']:shutil.copyfile(folder/name,prior/name)
    write_record(prior/'record.csv',[dict(r,run_id='old',first_pass='no' if r['test_id']=='I07' else '',result='FAIL' if r['test_id']=='A01' else r['result']) for r in records])
    with (prior/'record.csv').open() as f:failed=list(csv.DictReader(f))
    next(r for r in failed if r['test_id']=='A01')['evidence']='scope_power'
    for k in ('I06','I07'):
        retime(parent,failed,k)['result']='FAIL'
    write_record(prior/'record.csv',failed)
    parent['artifacts']['record.csv']['sha256']=digest(prior/'record.csv')
    reviews(prior,parent)
    (prior/'run.json').write_text(json.dumps(parent))
    separate_boot(folder,run,3,12)
    retime(run,records,'A07',12,15)
    retime(run,records,'I06',12,30)
    retime(run,records,'I07',13)
    here=folder
    def bind(name,sha,first='no'):
        run.update(parent_run=name,parent_sha256=sha)
        write_record(folder/'record.csv',[dict(r,parent_run=name or '',parent_sha256=sha or '',
                    first_pass=first if r['test_id']=='I07' else '') for r in records])
        run['artifacts']['record.csv']['sha256']=digest(folder/'record.csv')
        reviews(folder,run)
    bind('old',digest(prior/'run.json'),'yes')
    cli(False,'first-pass claim')
    bind('old',digest(prior/'run.json'))
    station=json.loads((folder/'station').read_text())
    cli(False,'reused failed evidence A01')
    # Preserve failed traces. A genuine retest has a new acquisition.
    original_trace=(prior/'reset_and_bulk').read_bytes()
    from retest_test import retest_checks
    retest_checks(folder,prior,run,records,bind,cli,replace_file,parent)
    fresh_a01(folder,run,records,original_trace,12)
    bind('old',digest(prior/'run.json'))
    cli(True,'MANUAL REVIEW REQUIRED')
    print('PASS unchanged failed evidence blocked, new A01 capture allowed')
    traveler(here,run,station)
    print('Full parent and child SHA256',digest(prior/'run.json'),digest(folder/'run.json'))
    # Reseal each synthetic inconsistency independently. A matching hash tree
    # must not excuse a conflict between an ancestor and its own evidence.
    with (prior/'record.csv').open() as f:original_parent=list(csv.DictReader(f))
    def reseal(rows):
        write_record(prior/'record.csv',rows)
        parent['artifacts']['record.csv']['sha256']=digest(prior/'record.csv')
        (prior/'run.json').write_text(json.dumps(parent))
        bind('old',digest(prior/'run.json'))
    for field,value in [('operator','other'),('utc_date','2025-01-01'),('boot_before','F'*16),
                        ('boot_after','C'*16),('instrument_record','other'),('factory_qty','365'),
                        ('step','alternate instructions')]:
        reseal([dict(r,**{field:value}) for r in original_parent])
        cli(False,'traveler identity')
    reseal([dict(r,sign_date='2025-01-01') if r['test_id']=='I07' else r for r in original_parent])
    cli(False,'unit review')
    reseal(original_parent)
    cli(True,'MANUAL REVIEW REQUIRED')
    print('PASS resealed ancestor conflicts and first-pass credit after A01 failure blocked')
    for name in ('scope_power','reset_and_bulk'):
        p=prior/name
        p.unlink()
        if name=='reset_and_bulk':p.write_text('altered')
        cli(False,name+' raw artifact')
        p.unlink(missing_ok=True)
        p.symlink_to(folder/name)
        cli(False,name+' raw artifact')
        p.unlink()
        if name=='scope_power':p.write_text('synthetic test scope_power')
        else:p.write_bytes(original_trace)
    grand=folder.parent/'middle'
    shutil.copytree(prior,grand)
    mid=dict(parent,run_id='middle',parent_run='old',parent_sha256=digest(prior/'run.json'))
    def middle(first):
        write_record(grand/'record.csv',[dict(r,run_id='middle',parent_run='old',parent_sha256=mid['parent_sha256'],
                     first_pass=first if r['test_id']=='I07' else '') for r in mid_rows])
        mid['artifacts']['record.csv']['sha256']=digest(grand/'record.csv')
        reviews(grand,mid)
        (grand/'run.json').write_text(json.dumps(mid))
        bind('middle',digest(grand/'run.json'))
    mid=copy.deepcopy(mid)
    mid_rows=copy.deepcopy(records)
    middle_boot=separate_boot(grand,mid,5,10)
    for row in mid_rows:row['installed_boot']=middle_boot
    fresh_a01(grand,mid,mid_rows,original_trace,10)
    retime(mid,mid_rows,'A07',10,15)
    retime(mid,mid_rows,'I06',10,30)
    retime(mid,mid_rows,'I07',11)
    middle('yes')
    cli(False,'first-pass claim')
    middle('no')
    cli(True,'MANUAL REVIEW REQUIRED')
    retested=(folder/'reset_and_bulk').read_text()
    replace_file('reset_and_bulk',original_trace.decode())
    cli(False,'reused failed evidence A01')
    replace_file('reset_and_bulk',retested)
    cli(True,'MANUAL REVIEW REQUIRED')
    print('E99 | S3 grandparent replay rejected, three generations with distinct measurements admitted')
    (prior/'assembly').write_text('altered grandparent')
    cli(False,'assembly raw artifact')
    shutil.copyfile(folder/'assembly',prior/'assembly')
    bind('old',digest(prior/'run.json'))
    print('PASS missing scope_power, altered reset_and_bulk, symbolic links and altered grandparent blocked')
    # Populate a real retest draft through the operator CLI, including the split.
    child=folder.parent/'new'
    subprocess.run([sys.executable,str(Path(__file__).with_name('traveler.py')),str(child),
        '--start',run['lot'],run['serial'],'new','--retest-of','old','--owner','R122','U401'],
        check=True,capture_output=True)
    draft=json.loads((child/'draft.json').read_text())
    assert draft['parent_sha256']==run['parent_sha256'] and draft['owner_refs']=='R122 U401'
    with (child/'record.csv').open() as f:
        assert all(r['factory_qty']=='365' and 'PROHIBITED' in r['factory_power'] for r in csv.DictReader(f))
    # Start again from the original morning schedule after an early stop.
    records=base_records
    run.clear()
    run.update(base_meta)
    for k,data in original_inputs.items():(folder/k).write_bytes(data)
    for result in ('FAIL','BLOCKED'):
        tr=Path(__file__).with_name('traveler.py')
        key='early'+result
        failed=folder.parent/key
        def invoke(*args,ok=True):
            p=subprocess.run([sys.executable,str(tr),*args],capture_output=True,text=True)
            assert (p.returncode==0)==ok,p.stderr
        invoke(failed,'--start',run['lot'],run['serial'],key)
        with (failed/'record.csv').open() as f:early=list(csv.DictReader(f))
        early[2].update(result=result,measured='continuity open' if result=='FAIL' else '',scope='I03',evidence='assembly')
        if result=='FAIL':early[2].update(receipt(run,'I03',7))
        write_record(failed/'record.csv',early)
        draft=json.loads((failed/'draft.json').read_text())
        draft.update(operator='test',instrument_record='instruments',utc_date=run['utc_date'])
        for k in ('instruments','assembly'):
            (failed/k).write_text('synthetic '+k)
            draft['artifacts'][k].update(file=k)
        (failed/'draft.json').write_text(json.dumps(draft))
        invoke(failed,'--partial',result,'I03',ok=False)
        invoke(failed,'--partial',result,'I03','--reason','continuity')
        invoke(failed,'--partial',result,'I03','--reason','overwrite',ok=False)
        first=inspect(failed)
        assert first['status']==result and 'I05' in first['unperformed'] and not first['automatic_release']
        invoke(folder.parent/(key+'2'),'--start',run['lot'],run['serial'],key+'2','--retest-of',key)
        bind(key,digest(failed/'run.json'),'yes')
        if result=='FAIL':
            cli(False,'first-pass claim')
            bind(key,digest(failed/'run.json'),'no')
        cli(True,'MANUAL REVIEW REQUIRED')
        (failed/'assembly').write_text('modified')
        cli(False,'partial evidence')
        reject(lambda:inspect(failed))
    print('PASS sealed I03 FAIL and BLOCKED, unperformed scope, immutable retests and evidence tamper detection')
    bind('old',digest(prior/'run.json'))
    (prior/'record.csv').write_text('altered')
    reject(lambda:traveler(here,run,station))
    bind('TEST','a'*64)
    cli(False,'retest cycle')
    bind(None,None)
    print('PASS pinned record, failed and missing rows, lot, serial, boot, split, retest, self-reference and altered parent')
    run['display_sku']='27848'
    reject(review)
    run['display_sku']='28141'
    run['backup_part']='RB1'
    reject(review)
    run['backup_part']=template['backup_part']
    (folder/'leakage').write_text('changed')
    reject(review)
print('PASS scratch manifest, no automatic approval, rejected wrong hardware and altered evidence')

leads=quote.read(quote.here/'leads.csv')
quote.verify_leads(leads)
for change in [dict(listing_manufacturer='Vishay'),dict(listing_mpn='TNPW0805200KBYEN'),
               dict(public_quantity='217'),dict(evidence_url='https://example.org/other')]:
    reject(lambda:quote.verify_leads([dict(a,**change) if a['ref']=='R513 R523' else a for a in leads]))
print('PASS TE identity, incorrect manufacturer, MPN, quantity and URL rejected')
