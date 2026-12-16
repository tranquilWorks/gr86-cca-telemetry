"""Re-sealed retest probes in private, disposable run folders."""
import copy
import csv
import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys
from acquisitions import TOPICS
from inspect_run import digest


def receipt(meta,step,hour=None,minute=0):
    from dispositions import ORDER
    if hour is None:
        t=ORDER.index(step if step!='A06-observer' else 'A06')
        hour,minute=(7,1+3*t) if step!='I07' else (8,0)
    when=f"{meta['utc_date']}T{hour:02d}:{minute:02d}:00Z"
    stage={'I06':'qualification_lead','I07':'reviewer_id'}.get(step)
    ident=meta['run_id'] if stage else ''
    token=hashlib.sha256(f'test {step} {ident} {when}'.encode()).hexdigest()[:32]
    return dict(acquisition_id=token,recorder=meta[stage] if stage else 'test-'+step,captured_utc=when)


def observation(meta,step):
    return json.dumps(dict(step=step,lot=meta['lot'],serial=meta['serial'],
        acquisition_id=receipt(meta,step)['acquisition_id'],result='PASS',
        observations={k:'test observation '+k for k in TOPICS[step].split()}))


def fresh_a01(folder,meta,rows,original,hour):
    row=next(r for r in rows if r['test_id']=='A01')
    row.update(receipt(meta,'A01',hour))
    meta['artifacts']['reset_and_bulk']['acquisition_id']=row['acquisition_id']
    text=original.decode().replace(',10,1,1,',f',10.{hour},1,1,')
    assert text.encode()!=original
    (folder/'reset_and_bulk').write_text(text)
    (folder/'scope_power').write_text('t_us,U121_V\n0,0\n100,10.'+str(hour)+'\n')
    from sd_test import refresh
    refresh(folder,meta)
    for k in ('reset_and_bulk','scope_power'):
        meta['artifacts'][k]['sha256']=digest(folder/k)


def separate_boot(folder,meta,token,hour=None):
    from phase_test import proof_for
    from pressure_test import grid,recording
    station=json.loads((folder/'station').read_bytes())
    station['installed_boot']=meta['installed_boot']=f'{token:016X}'
    (folder/'phase').write_text(proof_for(folder,meta,'installed',token,hour))
    (folder/'pressure').write_bytes(recording(station,grid(station,meta)))
    for k in ('phase','pressure'):
        meta['artifacts'][k]['sha256']=digest(folder/k)
    return meta['installed_boot']


def retest_checks(folder,prior,run,rows,bind,cli,replace_file,parent):
    row=next(r for r in rows if r['test_id']=='A01')
    def attempt(reason):
        bind('old',digest(prior/'run.json'))
        cli(not reason,reason or 'MANUAL REVIEW REQUIRED')
    why='reused failed evidence A01'
    # A cited old file, an unrelated addition and a different filename.
    row['evidence']='scope_power reset_and_bulk startup_uart'
    assert all((folder/k).read_bytes()==(prior/k).read_bytes() for k in run['artifacts'] if k not in ('record.csv','qualification','reviewer','phase','pressure'))
    attempt(why)
    row['evidence']='assembly'
    attempt('missing step evidence A01')
    row['evidence']='scope_power reset_and_bulk startup_uart assembly'
    original=(folder/'assembly').read_text()
    replace_file('assembly','unrelated new attachment')
    attempt(why)
    replace_file('assembly',original)
    row['evidence']='scope_power reset_and_bulk startup_uart'
    prior_trace=(prior/'reset_and_bulk').read_bytes()
    fresh_a01(folder,run,rows,prior_trace,12)
    raw=(folder/'reset_and_bulk').read_text()
    replace_file('reset_and_bulk',prior_trace.decode())
    target=folder/'renamed.csv'
    (folder/'reset_and_bulk').rename(target)
    run['artifacts']['reset_and_bulk']['file']=target.name
    attempt(why)
    target.rename(folder/'reset_and_bulk')
    run['artifacts']['reset_and_bulk']['file']='reset_and_bulk'
    # The normalized waveform is unchanged under order, quoting, extra
    # columns, CRLF, exact decimal notation and a shifted time origin.
    records=list(csv.DictReader(prior_trace.decode().splitlines()))
    for r in records:
        r.update(note='unrelated metadata',U121_lower_V=r['U121_lower_V']+'.000',
                 t_us=str(int(r['t_us'])+7))
    out=io.StringIO()
    writer=csv.DictWriter(out,list(reversed(records[0])),quoting=csv.QUOTE_ALL)
    writer.writeheader()
    writer.writerows(records)
    replace_file('reset_and_bulk',out.getvalue())
    attempt(why)
    # The sealing tool must enforce the same rule, before creating run.json.
    (folder/'draft.json').write_text(json.dumps(run))
    (folder/'run.json').unlink()
    p=subprocess.run([sys.executable,str(Path(__file__).with_name('traveler.py')),folder],
                     text=True,capture_output=True)
    assert p.returncode and why in p.stderr and not (folder/'run.json').exists(),p.stderr
    (folder/'draft.json').unlink()
    replace_file('reset_and_bulk',raw)
    # An earlier attachment that was never cited in the failed row.
    old=(prior/'thermal').read_bytes()
    (prior/'thermal').write_text(raw)
    parent['artifacts']['thermal']['sha256']=digest(prior/'thermal')
    (prior/'run.json').write_text(json.dumps(parent))
    attempt(why)
    # Preserve the same measured channels as JSON in an old, uncited
    # instrument export. A new CSV filename must not earn another test.
    archived=list(csv.DictReader(raw.splitlines()))
    (prior/'thermal').write_text(json.dumps(dict(samples=archived)))
    parent['artifacts']['thermal']['sha256']=digest(prior/'thermal')
    (prior/'run.json').write_text(json.dumps(parent))
    attempt(why)
    (prior/'thermal').write_text(json.dumps(dict(device='other',data=dict(samples=archived))))
    parent['artifacts']['thermal']['sha256']=digest(prior/'thermal')
    (prior/'run.json').write_text(json.dumps(parent))
    attempt(why)
    print('E99 | S3 uncited JSON and nested instrument exports resubmitted as CSV rejected')
    (prior/'thermal').write_bytes('U121_V;t_us\r\n10.120;100.0\r\n0;0\r\n'.encode('utf-16'))
    parent['artifacts']['thermal']['sha256']=digest(prior/'thermal')
    (prior/'run.json').write_text(json.dumps(parent))
    attempt(why)
    print('E99 | S3 uncited UTF-16 scope changed order, delimiter, precision and encoding rejected')
    (prior/'thermal').write_bytes(old)
    parent['artifacts']['thermal']['sha256']=digest(prior/'thermal')
    (prior/'run.json').write_text(json.dumps(parent))
    # New A01 data alone cannot legitimize replay of another phase.
    with (prior/'record.csv').open() as f:
        history=list(csv.DictReader(f))
    def boot(token):
        value=separate_boot(prior,parent,token)
        with (prior/'record.csv').open('w',newline='') as f:
            writer=csv.DictWriter(f,list(history[0]))
            writer.writeheader()
            writer.writerows(dict(r,installed_boot=value) for r in history)
        from review_test import reviews
        parent['artifacts']['record.csv']['sha256']=digest(prior/'record.csv')
        reviews(prior,parent)
        (prior/'run.json').write_text(json.dumps(parent))
    boot(3)
    attempt('reused or mismatched installed boot')
    boot(4)
    attempt('')
    print('E99 | A07 matching phase transcripts with duplicate installed boot across retests rejected')
    # Using an ancestor capture ID fails independently of content.
    for old_step in ('A01','I02'):
        row['acquisition_id']=receipt(run,old_step)['acquisition_id']
        run['artifacts']['reset_and_bulk']['acquisition_id']=row['acquisition_id']
        attempt(why if old_step=='A01' else 'duplicate acquisition identity')
    row.update(receipt(run,'A01',12))
    run['artifacts']['reset_and_bulk']['acquisition_id']=row['acquisition_id']
    row['captured_utc']=receipt(run,'A01',7)['captured_utc']
    attempt(why)
    row.update(receipt(run,'A01',12))
    attempt('')
    print('E99 | S3 A01 uncited, renamed, metadata-only, shifted, re-encoded, repeated ID and backdated captures rejected')
    print('E99 | S3 fresh A01 measurement and original scope accepted for review after failed seal')


def late_stop(trial):
    """An A08 stop retains A07, but cannot also complete I06 or I07."""
    import shutil
    from pressure_test import encode
    tools=Path(__file__).parent
    folder=trial.folder.parent/'late-stop'/trial.folder.name
    shutil.copytree(trial.folder,folder)
    sealed=folder/'run.json'
    sealed.unlink()
    draft=copy.deepcopy(trial.run)
    for item in draft['artifacts'].values():
        item['sha256']=''
    (folder/'draft.json').write_text(json.dumps(draft))
    rows=trial.rows('record.csv')
    steps={r['test_id']:r for r in rows}
    steps['A08'].update(result='FAIL',measured='unexpected restart')
    def seal(reason=''):
        (folder/'record.csv').write_text(encode(rows))
        cmd=[sys.executable,tools/'traveler.py',folder,'--partial','FAIL','A08','--reason','restart']
        proc=subprocess.run(cmd,text=True,capture_output=True)
        assert proc.returncode==int(bool(reason)) and reason in proc.stderr,(proc.stdout,proc.stderr)
        assert sealed.exists()==(not reason)
    seal('unperformed step')
    for k in ('I06','I07'):
        with (tools/'record.csv').open() as f:
            original=next(r for r in csv.DictReader(f) if r['test_id']==k)
        for field in ('measured','uncertainty','scope','evidence','acquisition_id','captured_utc',
                      'recorder','reviewer','sign_date','first_pass','rework_cause','operator_minutes',
                      'owner_minutes','rework_minutes'):
            steps[k][field]=original[field]
        steps[k]['result']='UNPERFORMED'
    steps['I07']['first_pass']='yes'
    seal('partial first-pass claim')
    steps['I07']['first_pass']=''
    (folder/'phase').write_text(json.dumps(dict(context={},begin={},finish={})))
    seal('phase or setup')
    shutil.copyfile(trial.folder/'phase',folder/'phase')
    (folder/'pressure').write_bytes((folder/'pressure').read_bytes()[:-1])
    seal('invalid pressure recording')
    shutil.copyfile(trial.folder/'pressure',folder/'pressure')
    seal()
    proc=subprocess.run([sys.executable,tools/'inspect_run.py',folder],capture_output=True,text=True)
    result=json.loads(proc.stdout)
    assert proc.returncode==1 and result['status']=='FAIL' and not result['automatic_release']
    assert result['last_completed']=='A08' and result['unperformed']==['I06','I07','A09']
    print('E99 | S3 A08 stop retained A07, no premature qualification or yield credit')
    print('E99 | A07 partial stop rejected empty phase and damaged GR1, intact run remained FAIL')
