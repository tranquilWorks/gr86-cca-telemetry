"""Synthetic-only independent records in the disposable first article fixtures."""
import copy
import csv
import json
from pathlib import Path
import shutil
import subprocess
import sys

from acquisitions import SOURCES, TOPICS
from dispositions import DECISIONS, evidence
from inspect_run import digest
from retest_test import receipt, fresh_a01, separate_boot


def retime(meta,rows,step,hour=None,minute=0):
    row=next(r for r in rows if r['test_id']==step)
    row.update(receipt(meta,step,hour,minute))
    meta['artifacts'][SOURCES[step][0]]['acquisition_id']=row['acquisition_id']
    if step in DECISIONS:
        row.update(reviewer=row['recorder'],sign_date=row['captured_utc'][:10])
    return row


def reviews(folder,meta,steps=DECISIONS):
    with (folder/'record.csv').open() as f:
        rows=list(csv.DictReader(f))
    for step in steps:
        key=DECISIONS[step]
        r=next(r for r in rows if r['test_id']==step)
        obj={k:r[k] for k in ('lot','serial','run_id','unit','recorder','captured_utc','acquisition_id','result')}
        obj.update(step=step,observations={k:'synthetic '+meta['run_id']+' '+k for k in TOPICS[step].split()},
                   evidence_sha256=evidence(meta,rows,step))
        (folder/key).write_text(json.dumps(obj,sort_keys=True))
        meta['artifacts'][key]['sha256']=digest(folder/key)


def review_checks(trial,case,extra,*,outage=False):
    """Exercise an elective repeat after a fully reviewed morning run.

    The failed-A01 and I03 fixtures separately cover mandatory rework.
    Use both public entry points, including a rehashed bypass of sealing.
    """
    from box_test import setup
    from pressure_test import encode
    here=Path(__file__).parent
    home=trial.folder.parent/('outage-retest' if outage else 'review-tests')
    home.mkdir()
    def invoke(script,*args,fault=''):
        p=subprocess.run([sys.executable,here/script,*args],text=True,capture_output=True)
        assert p.returncode==int(bool(fault)) and fault in p.stdout+p.stderr,(script,fault,p.stdout,p.stderr)
        return p.stdout
    def inspect(path,reason=''):
        result=json.loads(invoke('inspect_run.py',path,fault=reason))
        assert result['status']==('REJECT' if reason else 'MANUAL REVIEW REQUIRED') and not result['automatic_release']
    def write(path,obj):
        path.write_text(json.dumps(obj,indent=2)+'\n')
    original=home/trial.folder.name
    shutil.copytree(trial.folder,original)
    (original/'run.json').unlink()
    write(original/'draft.json',trial.run)
    invoke('traveler.py',original)
    inspect(original)
    pin=digest(original/'run.json')
    current=home/'repeat'
    invoke('traveler.py',current,'--start',trial.run['lot'],trial.run['serial'],
           current.name,'--retest-of',original.name)
    doc=json.loads((current/'draft.json').read_bytes())
    assert doc['parent_sha256']==pin and doc['inspection']=='E9.11' and doc['decoder']=='E9.9'
    for k in trial.run['artifacts']:
        shutil.copyfile(original/k,current/k)
    meta=dict(copy.deepcopy(trial.run),run_id=current.name,parent_run=original.name,parent_sha256=pin)
    rows=trial.rows('record.csv')
    previous={r['test_id']:r for r in copy.deepcopy(rows)}
    data=(original/'reset_and_bulk').read_bytes()
    fresh_a01(current,meta,rows,data,12)
    boot=separate_boot(current,meta,4,12)
    for r in rows:
        r.update(run_id=current.name,parent_run=original.name,parent_sha256=pin,installed_boot=boot)
    retime(meta,rows,'A06',12,5 if outage else 10)
    retime(meta,rows,'A07',12,15)
    observer=receipt(meta,'A06-observer',12,4 if outage else 11)['acquisition_id']
    setup(current,meta,case,observer)
    retime(meta,rows,'I06',12,30)
    retime(meta,rows,'I07',13).update(first_pass='no',rework_cause='repeat startup')
    def update(d):
        for entry in d['artifacts'].values():
            entry['sha256']=digest(current/entry['file'])
        write(current/'draft.json',d)
    def attempt(label,why='',*,hour=13,reuse='',clock=None,role='',change='',leave=False):
        d=copy.deepcopy(meta)
        items=copy.deepcopy(rows)
        by_id={r['test_id']:r for r in items}
        if hour!=13:retime(d,items,'I07',hour)
        if clock:
            for k,t in clock.items():by_id[k]['captured_utc']=d['utc_date']+'T'+t+'Z'
        if role:
            d['qualification_lead']=role
            retime(d,items,'I06',12,30)
        if reuse:
            old=previous[reuse]
            by_id[reuse].update({k:old[k] for k in ('acquisition_id','captured_utc')})
            d['artifacts'][DECISIONS[reuse]]['acquisition_id']=old['acquisition_id']
        (current/'record.csv').write_text(encode(items))
        update(d)
        for step,key in DECISIONS.items():
            if reuse==step:
                shutil.copyfile(original/key,current/key)
            else:
                reviews(current,d,[step])
            if not why:
                actual=invoke('dispositions.py',current,step).strip()
                assert actual==json.loads((current/key).read_bytes())['evidence_sha256']
            update(d)
        if change:
            target=current/change
            old_bytes=target.read_bytes()
            target.write_bytes(old_bytes+b' ')
            update(d)
        sealed=current/'run.json'
        invoke('traveler.py',current,fault=why)
        if why:
            assert not sealed.exists()
            write(sealed,d)
        inspect(current,why)
        if not leave:sealed.unlink()
        if change:target.write_bytes(old_bytes)
        print('E911 | BOX retest' if outage else 'E910 | S3',label,'|',('REJECT | '+why) if why else 'REVIEW | manual only')
    if outage:
        from outage_test import synthetic, exports
        import hashlib,zipfile
        plan=json.loads((current/'display_runs').read_bytes())
        def replace(raw,valid):
            for key,obj in exports(plan,meta,raw,valid).items():
                if isinstance(obj,bytes):(current/key).write_bytes(obj)
                else:write(current/key,obj)
                plan['issued']['sha256'][key]=digest(current/key)
            write(current/'display_runs',plan)
        raw=synthetic(plan,meta)
        # Preserve a rejected attempt even with repaired integrity digests.
        first=raw['traffic-at_hello/camera.json']['data']['frames']
        next(p for p in first if p[2]=='STALE')[2]='DARK'
        replace(raw,False)
        attempt('powered blank at sealing and inspection','powered darkness')
        raw=synthetic(plan,meta)
        key='retained-at_hello/camera'
        with zipfile.ZipFile(original/'issued_outages') as z:
            raw[key+'.bin']=z.read(key+'.bin')
        raw[key+'.json']['raw_sha256']=hashlib.sha256(raw[key+'.bin']).hexdigest()
        replace(raw,True)
        attempt('prior video in newly bound archive','A06 reused outage original')
        retime(meta,rows,'A06',12,11)
        setup(current,meta,case,receipt(meta,'A06-observer',12,10)['acquisition_id'])
    elif extra:
        setup(current,meta,case,trial.run['artifacts']['presentation']['acquisition_id'])
        attempt('new A06 with ancestor observer','A06 reused observer receipt')
        setup(current,meta,case,observer)
        attempt('ancestor I06 receipt','I06 reused review',reuse='I06')
        for frac,why in [('000000','I07 precedes or overlaps'),('000001','')]:
            attempt('decision spacing '+frac+' us',why,
                    clock={'I06':'12:59:59.000000','I07':'12:59:59.'+frac})
        attempt('rounded qualification second','I07 precedes or overlaps',
                clock={'I06':'12:59:59','I07':'12:59:59.999999'})
        attempt('A06 before new A01','acquisition order or overlap A06',
                clock={'A06':'11:59:59'})
        attempt('replaced qualification bytes','I07 stale evidence digest',change='qualification')
    else:
        attempt('reused 08:00','I07 reused review',reuse='I07')
        attempt('fresh 11:00','I07 precedes or overlaps',hour=11)
        attempt('replaced original','I06 stale evidence digest',change='thermal')
        attempt('same signer','I06 and I07 independence',role=meta['reviewer_id'].upper())
        attempt('lead recorded a measurement','I06 recorded measurements',role=previous['A01']['recorder'])
        attempt('early I06','I06 precedes or overlaps',clock={'I06':'12:14:59'})
        attempt('ambiguous I07','I07 precedes or overlaps',clock={'I07':'12:30:00'})
        attempt('changed A01 before prior approval','acquisition order or overlap A01',clock={'A01':'08:00:00'})
    attempt('12:00 A01 -> 12:30 qualification -> 13:00 review',leave=True)
    assert digest(original/'run.json')==pin
    inspect(original)
