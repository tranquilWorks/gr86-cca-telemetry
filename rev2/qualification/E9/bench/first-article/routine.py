"""Read-only serialized review. Public key must come from independent quality."""
import datetime,json,sys,hashlib,re
from pathlib import Path
from inspect_run import inspect,check,digest,D,population,root
from calibrate import audit
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from signature import verify

fields="lot board_sha owner_refs stack stencil parts date_codes logger_sha display_sha decoder enclosure harness media fixture instruments method load calibration_due".split()
steps={'I02','I03','I04','I05','I07'}
artifacts=steps|{'station','pre','post','power_cycle','startup','storage','display'}

def configuration(meta,config):
    check(set(config)==set(fields) and all(isinstance(v,str) and v.strip() for v in config.values()),'configuration coverage')
    check(all(config[k]==meta[k] for k in fields if k in meta),'qualified configuration mismatch')
    check(config['stencil']==digest(root/'checks/plots-HOLD.zip') if config['owner_refs']=='U401' else
          re.fullmatch('[0-9a-f]{64}',config['stencil']),'stencil identity')
    check(datetime.date.fromisoformat(meta['utc_date'])<datetime.date.fromisoformat(config['calibration_due']),'expired calibration')
    population(meta)

def review(first,approval,folder,key):
    verify(approval,key)
    grant=json.loads(approval.read_bytes())
    ref=json.loads((first/'run.json').read_bytes())
    check(grant['run_sha256']==digest(first/'run.json') and grant['decision']=='A09 PASS' and
          grant['reviewer']==ref['reviewer_id'] and ref['operator'].casefold()!=grant['reviewer'].casefold(),
          'missing qualification or independent disposition')
    check(inspect(first)['status']=='MANUAL REVIEW REQUIRED','first article incomplete')
    cfg=json.loads((first/ref['artifacts']['configuration']['file']).read_bytes())
    configuration(ref,cfg)
    check(cfg==grant['configuration'],'unqualified configuration')
    path=folder/'unit.json'
    check(not folder.is_symlink() and not path.is_symlink(),'linked unit record')
    record=json.loads(path.read_bytes())
    check(record['qualification_sha256']==digest(approval) and record['configuration']==cfg,'invalid qualification link')
    configuration(record,cfg)
    day=datetime.date.fromisoformat(record['utc_date'])
    check(datetime.date.fromisoformat(ref['utc_date'])<=datetime.date.fromisoformat(grant['signed_on'])<=day
          <=datetime.datetime.now(datetime.timezone.utc).date(),'qualification chronology')
    check(record['kind']=='physical' and folder.name==record['serial'] and re.fullmatch('[A-Za-z0-9_-]+',folder.name)
          and re.fullmatch('(?:[A-F0-9]{2}:){5}[A-F0-9]{2}',record['unit']),'serial or MAC')
    check(all(record[k] is False for k in ('substitution','rework','drift','excursion','unexpected_failure')),
          'repeat affected qualification')
    check(record['operator'].strip() and record['reviewer'].strip() and
          record['operator'].strip().casefold()!=record['reviewer'].strip().casefold(),'independent unit reviewer')
    check(set(record['steps'])==steps and all(x=='PASS' for x in record['steps'].values()),'unit inspection incomplete')
    check(set(record['files'])==artifacts,'missing unit evidence')
    for name,expected in record['files'].items():
        p=folder/name
        check(p.is_file() and not p.is_symlink() and p.stat().st_size>0 and digest(p)==expected,'damaged '+name)
    for step in steps:
        evidence=json.loads((folder/step).read_bytes())
        check(evidence['serial']==record['serial'] and evidence['unit']==record['unit'] and
              evidence['lot']==cfg['lot'] and evidence['step']==step and evidence['measured'].strip()
              and evidence['result']=='PASS','unit step identity or scope')
    station=json.loads((folder/'station').read_bytes())
    check(station['serial']==record['serial'] and station['unit']==record['unit'] and
          station['power_trace']=='power_cycle' and station['pre_sha256']==digest(folder/'pre') and
          station['readback_sha256']==digest(folder/'post'),'unit calibration')
    audit(station,day)
    for k in ('startup','storage','display'):
        r=json.loads((folder/k).read_bytes())
        check(r['serial']==record['serial'] and r['unit']==record['unit'] and r['media']==cfg['media']
              and r['boot']==station['after_boot'],'functional trace identity')
        if k=='startup':
            check(0<D(r['edge_error_us']) and 0<D(r['sync_us'])-D(r['good_us'])<=5000000-2*D(r['edge_error_us'])
                  and r['automatic'] is True,'startup or automatic sync')
        if k=='storage':
            check(int(r['bytes_read'])==int(r['bytes_written'])>0 and r['synced'] is True and
                  re.fullmatch('[a-f0-9]{64}',r['read_sha']) and r['read_sha']==r['write_sha'],'storage readback')
        if k=='display':
            check(r['sku']=='28141' and r['live'] is True and r['expired'] is True and
                  0<D(r['max_age_upper_ms'])<=250,'installed display')
    check(D(record['operator_minutes'])>0 and 0<=D(record['owner_minutes'])<=D(record['operator_minutes']) and
          record['rework_minutes']==0 and record['first_pass'] is True,'unit labor or yield')
    return dict(status='INDEPENDENT UNIT REVIEW REQUIRED',automatic_release=False,serial=folder.name,
                unit_sha256=digest(path),qualification_sha256=digest(approval),operator_minutes=record['operator_minutes'])

if __name__=='__main__':
    try:
        first,grant,folder,key=map(Path,sys.argv[1:])
        print(json.dumps(review(first,grant,folder,key),indent=2))
    except Exception as exc:
        print('BLOCKED',exc)
        sys.exit(1)
