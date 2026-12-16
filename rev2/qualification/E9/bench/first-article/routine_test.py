"""All generated approvals and unit records are synthetic and discarded."""
from routine import *
import subprocess,shutil

def exercise(folder,run,cli):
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
    unit=parent/'routine'/run['serial']
    unit.mkdir(parents=True)
    identity=dict(serial=run['serial'],unit=run['unit'],lot=run['lot'])
    r=dict(identity,kind='physical',configuration=cfg,qualification_sha256=digest(grant),
           owner_refs=run['owner_refs'],operator='technician',reviewer='independent',
           owner_minutes=3,operator_minutes=25,rework_minutes=0,first_pass=True,utc_date=run['utc_date'],
           steps=dict.fromkeys(steps,'PASS'),substitution=False,rework=False,drift=False,excursion=False,unexpected_failure=False)
    for k in steps:(unit/k).write_text(json.dumps(dict(identity,step=k,result='PASS',measured='synthetic')))
    for a,b in [('station','station'),('power_cycle','power_cycle'),('calibration_pre','pre'),('calibration_readback','post')]:
        shutil.copyfile(folder/a,unit/b)
    common=dict(identity,media=cfg['media'],boot=json.loads((folder/'station').read_bytes())['after_boot'])
    for k,obj in [('startup',dict(automatic=True,good_us=1000,sync_us=2001000,edge_error_us=10)),
                  ('storage',dict(bytes_written=512,bytes_read=512,synced=True,read_sha='a'*64,write_sha='a'*64)),
                  ('display',dict(sku='28141',live=True,expired=True,max_age_upper_ms=120))]:
        (unit/k).write_text(json.dumps(dict(common,**obj)))
    r['files']={k:digest(unit/k) for k in sorted(artifacts)}
    def trial(ok=False,**changes):
        (unit/'unit.json').write_text(json.dumps(dict(r,**changes)))
        try:result=review(folder,grant,unit,key)
        except (ValueError,KeyError,OSError) as exc:
            if ok:raise
            print('REJECT routine',list(changes),exc)
        else:assert ok and not result['automatic_release']
    trial(True)
    for k in ('substitution','rework','drift','excursion','unexpected_failure'):trial(**{k:True})
    trial(lot='B')
    trial(configuration=dict(cfg,lot='B'),lot='B')
    trial(configuration=dict(cfg,logger_sha='f'*64))
    trial(utc_date='2027-12-01')
    trial(qualification_sha256='0'*64)
    trial(steps={})
    trial(files=dict(r['files'],storage='a'*64))
    trial(serial='wrong')
    (unit/'post').unlink()
    trial()
    grant.write_bytes(grant.read_bytes()+b' ')
    trial()
    print('PASS temporary signed representative, valid serial, invalidations and broken signatures. No automatic release.')
