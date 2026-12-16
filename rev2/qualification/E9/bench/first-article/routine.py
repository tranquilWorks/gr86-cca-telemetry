"""Read-only serialized review. Public key must come from independent quality."""
import datetime,json,sys,hashlib,re
from pathlib import Path
from inspect_run import loads,inspect,check,digest,D,population,root
from calibrate import audit
from phase import verify as verify_phase, STAGES, tokens
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from signature import verify

fields="lot board_sha owner_refs stack stencil parts date_codes logger_sha display_sha decoder enclosure harness media fixture instruments method load calibration_due".split()
steps={'I02','I03','I04','I05','I07'}
artifacts=steps|{'phase','instruments','station','pre','post','power_cycle','startup','storage','display'}

def instrument_set(paths):
    return (loads(paths['instruments'].read_bytes()),
            loads(paths['station'].read_bytes())['equipment']['instruments'])

def calibration(day,config,controlled):
    """Apply each instrument's own [cal, due) interval and bind the signed minimum."""
    probes,station=controlled
    check('power' in probes and {'DAC','DMM','relay','supply'}<=station.keys(),'missing instrument')
    due=[]
    for group,devices in [('bench',probes),('station',station)]:
        for name,device in devices.items():
            key='probe' if (group,name)==('bench','power') else 'serial'
            check(name.strip() and device[key].strip(),'instrument identity')
            if group=='bench':check(device['certificate'].strip(),'calibration certificate')
            expiry=datetime.date.fromisoformat(device['due'])
            check(datetime.date.fromisoformat(device['cal'])<=day<expiry,'invalid calibration interval')
            due.append(expiry)
    check(config['calibration_due']==min(due).isoformat(),'calibration_due must match earliest certificate')

def configuration(meta,config,paths=None):
    check(set(config)==set(fields) and all(isinstance(v,str) and v.strip() for v in config.values()),'configuration coverage')
    check(all(config[k]==meta[k] for k in fields if k in meta),'qualified configuration mismatch')
    check(config['stencil']==digest(root/'checks/plots-HOLD.zip') if config['owner_refs']=='U401' else
          re.fullmatch('[0-9a-f]{64}',config['stencil']),'stencil identity')
    check(datetime.date.fromisoformat(meta['utc_date'])<datetime.date.fromisoformat(config['calibration_due']),'expired calibration')
    population(meta)
    if paths is not None:calibration(datetime.date.fromisoformat(meta['utc_date']),config,instrument_set(paths))

def review(first,approval,folder,key):
    verify(approval,key)
    grant=loads(approval.read_bytes())
    ref=loads((first/'run.json').read_bytes())
    check(grant['run_sha256']==digest(first/'run.json') and grant['decision']=='A09 PASS' and
          grant['reviewer']==ref['reviewer_id'] and ref['operator'].casefold()!=grant['reviewer'].casefold(),
          'missing qualification or independent disposition')
    check(inspect(first)['status']=='MANUAL REVIEW REQUIRED','first article incomplete')
    paths={k:first/v['file'] for k,v in ref['artifacts'].items()}
    with paths['record.csv'].open() as f:
        from strict_records import records
        signed,=[r['sign_date'] for r in records(f) if r['test_id']=='I07']
    check(datetime.date.fromisoformat(signed)<=datetime.date.fromisoformat(grant['signed_on']),
          'A09 predates independent inspection')
    cfg=loads(paths['configuration'].read_bytes())
    configuration(ref,cfg,paths)
    check(cfg==grant['configuration'],'unqualified configuration')
    controlled=instrument_set(paths)
    # One lot directory under quality custody, checked as a whole. Re-reading an
    # existing record is allowed. A second serial must have its own captures.
    seen={kind:set() for kind in ('serial','MAC','boot','nonce','UART','power trace')}
    inventory=[]
    def register(meta,station,trace,sha,proof,boot):
        values={'serial':{meta['serial'].casefold()},'MAC':{meta['unit']},
                'boot':{station['before_boot'],station['after_boot'],boot},
                'nonce':{s for s,_ in station['commands'] if s.startswith('CAL BOOT ')} |
                        {proof[stage]['command'] for stage in STAGES},
                'UART':{station['pre_sha256'],station['readback_sha256']},
                'power trace':{digest(trace)}}
        for k,items in values.items():
            check(seen[k].isdisjoint(items),'reused lot '+k)
            seen[k].update(items)
        inventory.append((meta['serial'],meta['unit'],sha))
    register(ref,loads(paths['station'].read_bytes()),paths['power_cycle'],grant['run_sha256'],
             loads(paths['phase'].read_bytes()),ref['installed_boot'])
    # inspect(first) already checked the complete chain and file hashes.
    parent=ref
    while parent['parent_run'] is not None:
        old=first.parent/parent['parent_run']
        parent=loads((old/'run.json').read_bytes())
        boots,commands=tokens(parent,{k:old/v['file'] for k,v in parent['artifacts'].items()})
        seen['boot'].update(boots)
        seen['nonce'].update(commands)
    check(not folder.parent.is_symlink(),'linked lot directory')
    result=None
    approval_sha=digest(approval)
    for member in sorted(folder.parent.iterdir(),key=lambda p:p.name):
        check(not member.is_symlink(),'linked lot entry')
        if not member.is_dir():continue
        item,record,station=_review_unit(member,ref,grant,approval_sha,controlled)
        register(record,station,member/'power_cycle',item['unit_sha256'],
                 loads((member/'phase').read_bytes()),item['functional_boot'])
        if member==folder:result=item
    check(result is not None,'unknown lot member')
    result['registered_count']=len(inventory)
    result['register_sha256']=hashlib.sha256(json.dumps(inventory,separators=(',',':')).encode()).hexdigest()
    return result

def _review_unit(folder,ref,grant,approval_sha,controlled):
    cfg=grant['configuration']
    path=folder/'unit.json'
    check(not folder.is_symlink() and not path.is_symlink(),'linked unit record')
    record=loads(path.read_bytes())
    check(record['qualification_sha256']==approval_sha and record['configuration']==cfg,'invalid qualification link')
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
        evidence=loads((folder/step).read_bytes())
        check(evidence['serial']==record['serial'] and evidence['unit']==record['unit'] and
              evidence['lot']==cfg['lot'] and evidence['step']==step and evidence['measured'].strip()
              and evidence['result']=='PASS','unit step identity or scope')
    station=loads((folder/'station').read_bytes())
    check(station['serial']==record['serial'] and station['unit']==record['unit'] and
          station['power_trace']=='power_cycle' and station['pre_sha256']==digest(folder/'pre') and
          station['readback_sha256']==digest(folder/'post'),'unit calibration')
    check((folder/'pre').read_bytes()==station['pre_cycle'].encode('ascii') and
          (folder/'post').read_bytes()==station['post_cycle'].encode('ascii'),'UART capture mismatch')
    actual=instrument_set({name:folder/name for name in ('station','instruments')})
    check(actual==controlled,'changed instrument set or certificate')
    calibration(day,cfg,actual)
    audit(station,day)
    boot=verify_phase({k:folder/k for k in ('station','phase')},
                      dict(record,run_id=record['serial'],media=cfg['media'],harness=cfg['harness'],
                           logger_sha=cfg['logger_sha']),'functional')
    for k in ('startup','storage','display'):
        r=loads((folder/k).read_bytes())
        check(r['serial']==record['serial'] and r['unit']==record['unit'] and r['lot']==cfg['lot'] and r['media']==cfg['media']
              and r['boot']==boot,'functional trace identity')
        if k=='startup':
            check(0<D(r['edge_error_us']) and 2*D(r['edge_error_us'])<D(r['sync_us'])-D(r['good_us'])<=5000000-2*D(r['edge_error_us'])
                  and r['automatic'] is True,'startup or automatic sync')
        if k=='storage':
            check(type(r['bytes_read']) is type(r['bytes_written']) is int and
                  r['bytes_read']==r['bytes_written']>0 and r['synced'] is True and
                  re.fullmatch('[a-f0-9]{64}',r['read_sha']) and r['read_sha']==r['write_sha'],'storage readback')
        if k=='display':
            check(r['sku']=='28141' and r['live'] is True and r['expired'] is True and
                  0<D(r['max_age_upper_ms'])<=250,'installed display')
    check(D(record['operator_minutes'])>0 and 0<=D(record['owner_minutes'])<=D(record['operator_minutes']) and
          type(record['rework_minutes']) in (int,float) and record['rework_minutes']==0 and record['first_pass'] is True,'unit labor or yield')
    result=dict(status='INDEPENDENT UNIT REVIEW REQUIRED',automatic_release=False,serial=folder.name,functional_boot=boot,
                unit_sha256=digest(path),qualification_sha256=approval_sha,operator_minutes=record['operator_minutes'])
    return result,record,station

if __name__=='__main__':
    try:
        first,grant,folder,key=map(Path,sys.argv[1:])
        print(json.dumps(review(first,grant,folder,key),indent=2))
    except Exception as exc:
        print('BLOCKED',exc)
        sys.exit(1)
