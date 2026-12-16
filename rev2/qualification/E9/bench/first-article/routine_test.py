"""All generated approvals and unit records are synthetic and discarded."""
from routine import *
import subprocess,shutil,copy
from calibrate import Simulation,run as calibrate

def exercise(folder,run,cli):
    cli(True,'MANUAL REVIEW REQUIRED')
    # A valid-on-run-day probe still limits future inheritance. Reject a
    # full run that leaves the configuration at Jan 1 instead of Dec 15.
    path=folder/'instruments'
    original=path.read_bytes()
    changed_probe=json.loads(original)
    changed_probe['power']['due']='2026-12-15'
    path.write_text(json.dumps(changed_probe))
    run['artifacts']['instruments']['sha256']=digest(path)
    cli(False,'calibration_due must match earliest certificate')
    path.write_bytes(original)
    run['artifacts']['instruments']['sha256']=digest(path)
    cli(True,'MANUAL REVIEW REQUIRED')
    parent=folder.parent
    grant=parent/'authorization'
    key=parent/'trusted'
    private=parent/'private'
    def crypto(*args):subprocess.run(['openssl',*args],capture_output=True,check=True)
    crypto('genpkey','-algorithm','Ed25519','-out',private)
    crypto('pkey','-in',private,'-pubout','-out',key)
    cfg=json.loads((folder/'configuration').read_bytes())
    grant.write_text(json.dumps(dict(configuration=cfg,run_sha256=digest(folder/'run.json'),
        reviewer=run['reviewer_id'],decision='A09 PASS',signed_on=run['utc_date'])))
    crypto('pkeyutl','-sign','-inkey',private,'-rawin','-in',grant,'-out',str(grant)+'.sig')
    day=datetime.date.fromisoformat(run['utc_date'])

    # Exercise the station with a second MAC and its own challenge stream,
    # boot pair and captures. A shared firmware or transfer curve is allowed.
    def build(serial,mac,boot,nonce):
        unit=parent/'routine'/serial
        unit.mkdir(parents=True)
        identity=dict(serial=serial,unit=mac,lot=run['lot'])
        r=dict(identity,kind='physical',configuration=cfg,qualification_sha256=digest(grant),
               owner_refs=run['owner_refs'],operator='technician',reviewer='independent',
               owner_minutes=3,operator_minutes=25,rework_minutes=0,first_pass=True,utc_date=run['utc_date'],
               steps=dict.fromkeys(steps,'PASS'),substitution=False,rework=False,drift=False,excursion=False,unexpected_failure=False)
        for k in steps:(unit/k).write_text(json.dumps(dict(identity,step=k,result='PASS',measured='synthetic')))
        adapter=Simulation()
        adapter.device=mac
        adapter.boot=boot
        station={}
        calibrate(mac,adapter,station,True,serial,audit_date=day,nonces=(f'{nonce+i:016X}' for i in range(32)))
        station.update(mode='fixture',power_trace='power_cycle')
        (unit/'station').write_text(json.dumps(station))
        (unit/'power_cycle').write_text(f'synthetic power cycle {boot} to {boot+1}')
        shutil.copyfile(folder/'instruments',unit/'instruments')
        for a,b in [('pre_cycle','pre'),('post_cycle','post')]:
            (unit/b).write_bytes(station[a].encode('ascii'))
        from phase_test import proof_for,acquire
        setup=dict(r,run_id=serial,media=cfg['media'],logger_sha=cfg['logger_sha'],harness=cfg['harness'])
        if serial=='SECOND':
            acquire(unit,setup,'functional')
        else:
            (unit/'phase').write_text(proof_for(unit,setup,'functional',boot+2))
        common=dict(identity,media=cfg['media'],boot=f'{boot+2:016X}')
        for k,obj in [('startup',dict(automatic=True,good_us=1000,sync_us=2001000,edge_error_us=10)),
                      ('storage',dict(bytes_written=512,bytes_read=512,synced=True,read_sha='a'*64,write_sha='a'*64)),
                      ('display',dict(sku='28141',live=True,expired=True,max_age_upper_ms=120))]:
            (unit/k).write_text(json.dumps(dict(common,**obj)))
        r['files']={k:digest(unit/k) for k in sorted(artifacts)}
        (unit/'unit.json').write_text(json.dumps(r))
        return unit,r
    unit,r=build('SECOND','02:00:00:00:00:0A',100,1000)
    def trial(ok=False,why='',**changes):
        (unit/'unit.json').write_text(json.dumps(dict(r,**changes)))
        try:result=review(folder,grant,unit,key)
        except (ValueError,KeyError,OSError) as exc:
            if ok:raise
            assert why in str(exc),exc
            print('REJECT routine',list(changes),exc)
        else:
            assert ok and not result['automatic_release']
            return result
    first=trial(True)
    assert first['registered_count']==2 and first['serial']=='SECOND'
    cmd=[sys.executable,str(Path(__file__).with_name('routine.py')),folder,grant,unit,key]
    assert json.loads(subprocess.check_output(cmd))==first
    assert first['functional_boot']=='0000000000000066'
    print('E99 | A07 routine phase and lot CLI accepted boot 102 after shutdown on 101, independent review only')
    sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'tools'))
    import challenge98
    challenge98.routine(unit,r,cmd, baseline=False)
    third,_=build('THIRD','02:00:00:00:00:0B',200,2000)
    batch=trial(True)
    assert batch['registered_count']==3 and batch['register_sha256']!=first['register_sha256']
    assert review(folder,grant,third,key)['register_sha256']==batch['register_sha256']
    shutil.rmtree(third)
    for serial,mac,boot,nonce,why in [
            (run['serial'].lower(),'02:00:00:00:00:0B',300,3000,'serial'),
            ('RELABEL',run['unit'],300,3000,'MAC'),
            ('DUPLICATE',r['unit'],300,3000,'MAC'),
            ('BOOTS','02:00:00:00:00:0B',1,3000,'boot'),
            ('NONCES','02:00:00:00:00:0B',300,1000,'nonce')]:
        other,_=build(serial,mac,boot,nonce)
        trial(why='reused lot '+why)
        shutil.rmtree(other)
    def changed(name,raw,why):
        p=unit/name
        old=p.read_bytes()
        p.write_bytes(raw)
        trial(why=why,files=dict(r['files'],**{name:digest(p)}))
        p.write_bytes(old)
    for filename in ('startup','storage','display'):
        obs=json.loads((unit/filename).read_text())
        obs['boot']=json.loads((unit/'station').read_text())['after_boot']
        changed(filename,json.dumps(obs).encode(),'functional trace identity')
    bad=json.loads((unit/'phase').read_text())
    bad['finish']['reply']=bad['begin']['reply']
    changed('phase',json.dumps(bad).encode(),'phase challenge echo')
    print('E99 | A07 routine boot 102 verified, old station boot on all three functions and stale echo rejected')
    changed('power_cycle',(folder/'power_cycle').read_bytes(),'reused lot power trace')
    changed('post',(folder/'calibration_readback').read_bytes(),'unit calibration')
    probe=json.loads((unit/'instruments').read_bytes())
    probe['power']['probe']='REPLACED'
    changed('instruments',json.dumps(probe).encode(),'changed instrument')
    station=json.loads((unit/'station').read_bytes())
    station['equipment']['instruments']['DMM']['serial']='DIFFERENT_DMM'
    changed('station',json.dumps(station).encode(),'changed instrument')
    # The signed expiry may neither overstate nor contradict the underlying dates.
    source=instrument_set({k:unit/k for k in ('station','instruments')})
    for i,name in [(0,'power'),(1,'DMM'),(0,'scope')]:
        parts=copy.deepcopy(source)
        if name=='scope':parts[0][name]=dict(serial='Scope1',certificate='S',cal='2026-01-01')
        parts[i][name]['due']='2026-12-15'
        try:calibration(day,cfg,parts)
        except ValueError as exc:assert 'earliest' in str(exc)
        else:raise AssertionError('accepted overstated expiry')
        earlier=dict(cfg,calibration_due='2026-12-15')
        calibration(day,earlier,parts)
        for when in (datetime.date(2026,12,15),datetime.date(2026,12,16)):
            try:calibration(when,earlier,parts)
            except ValueError as exc:assert 'interval' in str(exc)
            else:raise AssertionError('accepted expired certificate')
    print('PASS distinct station CLI, lot identity, boot, nonce, UART, power trace and instrument controls')
    for k in ('substitution','rework','drift','excursion','unexpected_failure'):trial(**{k:True})
    trial(lot='B')
    trial(configuration=dict(cfg,lot='B'),lot='B')
    trial(configuration=dict(cfg,logger_sha='f'*64))
    trial(utc_date='2027-12-01')
    trial(qualification_sha256='0'*64)
    trial(steps={})
    trial(files=dict(r['files'],storage='a'*64))
    trial(serial='wrong')
    post=(unit/'post').read_bytes()
    (unit/'post').unlink()
    trial(why='damaged post')
    (unit/'post').write_bytes(post)
    grant.write_bytes(grant.read_bytes()+b' ')
    trial(why='signature verification failed')
    print('PASS temporary signed representative, valid serial, invalidations and broken signatures. No automatic release.')
