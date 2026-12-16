"""Second pass through public CLI paths. No hardware, attestations or orders."""
import csv
import json
from pathlib import Path
import shutil
import struct
import subprocess
import sys

from inspect_run import digest
from phase_test import proof_for
from pressure_test import encode, grid, recording
from recovery_test import powered_case, worker_bounce, media_case
from retest_test import receipt


def identity(trial):
    folder,run=trial.folder,trial.run
    proof=trial.doc('phase')
    # Both replies are valid UART syntax. An opening acquired elsewhere
    # must invalidate a completion bound to the original opening.
    proof['begin']['reply']=proof['begin']['reply'].rstrip()+'\r\n'
    trial('2 A07 opening replaced after finish','stale phase',dict(phase=proof))
    old=run['installed_boot']
    try:
        token=0xFA19D8619C481437
        run['installed_boot']=f'{token:016X}'
        station=dict(trial.doc('station'),installed_boot=run['installed_boot'])
        proof=proof_for(folder,run,'installed',token)
        row=[dict(r,installed_boot=run['installed_boot']) for r in trial.rows('record.csv')]
        changed={'phase':proof,'record.csv':row}
        trial('2 A07 new boot with prior GR1','MAC or boot mismatch',changed)
        changed['pressure']=recording(station,grid(station,run))
        trial('2 A07 high-bit token and matching GB1',changes=changed)
    finally:
        run['installed_boot']=old
    tmp=folder.parent/'not-issued'
    tmp.mkdir()
    shutil.copyfile(folder/'station',tmp/'station')
    cmd=[sys.executable,Path(__file__).with_name('phase.py'),'begin',tmp,'--purpose','installed',
         '--lot',run['lot'],'--harness',run['harness'],'--media',run['media'],
         '--image-sha256','e'*64,'--off-connection-verified']
    p=subprocess.run(cmd,capture_output=True)
    assert p.returncode and b'phase firmware' in p.stderr and not p.stdout
    assert not (tmp/'phase-start.json').exists()
    print('E99 | 2 A07 unissued logger image blocked before first challenge')


def recovery(trial,trace):
    stamps=worker_bounce()
    for offset,why in [(4980,''),(4981,'pre-access opening'),(20,''),(19,'pre-access opening')]:
        changes=powered_case(trial,trace,stamps)
        rows=changes['reset_and_bulk']
        opened=849000-offset
        for i,r in enumerate(rows):
            t=int(r['t_us'])
            if 840000<=t<849000:
                r['detect']=int(t<opened)
            if t<opened<t+1000:
                index=i
        rows.insert(index+1,dict(rows[index],t_us=opened,detect=0))
        trial(f'2 P3 SD response {offset} us measured',why,changes)
    # A second failed initialization parks until removal. Combine both
    # clock errors when testing the separate post-removal discharge.
    for t,why in [(1449980,''),(1449981,'early retry')]:
        changes=media_case(trial,trace,repeated=True)
        rows=changes['reset_and_bulk']
        for i,r in enumerate(rows):
            if int(r['t_us'])==1449000:
                index=i
            if 1450000<=int(r['t_us'])<1510000:
                r['detect']=0
        rows.insert(index+1,dict(rows[index],t_us=t,detect=0))
        trial(f'2 P3 SD slow retry failed, removal at {t}',why,changes,sd_s=2.66902)
    # The recording deadline ends at the first durable data sync even
    # if the phone has been responding for several seconds already.
    for edge,why in [(7998980,''),(7998981,'late recording')]:
        rows=list(csv.DictReader(trace(lag=3915)))
        assert rows[-2]['t_us']=='7999000' and rows[-2]['recording_ready']=='1'
        rows[-2]['t_us']=edge
        rows[-1]['t_us']=edge+1000
        history=trial.doc('attempts')
        history['B'][0]['sync']=edge
        trial(f'2 P3 SD durable sync {edge-2999000+20} us corrected',why,
              dict(attempts=history,reset_and_bulk=rows),sd_s=5)
    for t,why in [(2395020,'unsupported BLE'),(2395021,'')]:
        rows=trial.rows('ble_events')
        # Keep the archived stimulus label. The restored trigger moves one
        # second in every channel to leave space for the cold UART readout.
        rows[1]['t_us']=t+1000000
        trial(f'2 P3 BLE restored response {t}',why,dict(ble_events=rows),ble_s=1.00102)
    # Independently extend only B. With the F1 crossing 57 ms after
    # SENSE, both timers must still start at measured F1 good.
    for elapsed,why in [(4999980,''),(4999981,'unsupported BLE')]:
        radio=trial.rows('ble_events')
        radio[1]['t_us']=3057000+elapsed
        trial(f'2 P3 BLE slow ramp {elapsed} us',why,
              dict(ble_events=radio,reset_and_bulk=list(csv.DictReader(trace(slow=57,extend=3000)))),
              sd_s=2.02002,ble_s=5)


def display(trial):
    for service,why in [(8880,''),(8881,'dashboard service')]:
        rows=trial.rows('analyzer')
        turns=trial.rows('bus_turns')
        i=next(i for i,r in enumerate(rows) if r['t_us']=='25000')
        # 1,000 late + service + 38 * 40 + 600 must fit the 12 ms grant.
        rx=25000+service
        start=rx+240
        stop=start+38*40
        rows[i].update(rx_us=rx,service_us=service,late_us=1000)
        from link_test import modify, ORIGIN
        modify(rows[i+1],12,struct.pack('<Q',(rx+ORIGIN)//1000*1000))
        rows[i+1].update(start_us=start,t_us=stop)
        turns[1].update(start_us=start,end_us=stop)
        changes=dict(analyzer=rows,bus_turns=turns)
        if not why:
            from box_test import with_observer
            with_observer(trial,changes)
        trial(f'2 D1 grant use {service+3120} us',why,changes)
    rows=trial.rows('analyzer')
    turns=trial.rows('bus_turns')
    next(r for r in rows if r['t_us']=='60000')['start_us']=59900
    turns[1]['resume_us']=59900
    trial('2 D1 both logs claim 100 us','frame duration',dict(analyzer=rows,bus_turns=turns))


def zero(trial):
    for t,offset,why in [(70108,'-2',''),(70107,'-2','probe zero timing'),
                        (70108,'-2.000001','probe zero uncertainty')]:
        zeros=trial.rows('probe_zero')
        zeros[1].update(t_us=t,offset_mA=offset)
        trial(f'2 Q2 post-zero {offset} mA at {t}',why,dict(probe_zero=zeros))


def recovery_traveler(trial):
    """Create a failed partial run and real retest draft in a new hierarchy."""
    tools=Path(__file__).parent
    root=trial.folder.parent/'custody'
    root.mkdir()
    failed=root/'continuity-stop'
    current=root/trial.run['run_id']
    lot,serial=trial.run['lot'],trial.run['serial']
    def do(tool,*args,fault=''):
        p=subprocess.run([sys.executable,tools/tool,*args],capture_output=True,text=True)
        assert p.returncode==int(bool(fault)) and fault in p.stdout+p.stderr,(p.stdout,p.stderr)
        return p.stdout
    def read(path):
        return json.loads(path.read_bytes())
    def save(path,data):
        path.write_text(json.dumps(data,indent=2)+'\n')
    def inspect(path,status):
        result=json.loads(do('inspect_run.py',path,fault='' if status.startswith('MANUAL') else status))
        assert result['status']==status and result['automatic_release'] is False
    script='traveler.py'
    do(script,failed,'--start',lot,serial,failed.name)
    old=read(failed/'draft.json')
    old.update(utc_date=trial.run['utc_date'],operator='technician',instrument_record='instruments')
    with (failed/'record.csv').open() as f:
        rows=list(csv.DictReader(f))
    old_receipt=receipt(old,'I03',7)
    rows[2].update(old_receipt,result='FAIL',scope='I03',measured='feedback open',evidence='assembly')
    (failed/'record.csv').write_text(encode(rows))
    for k in ('assembly','continuity','instruments'):
        old['artifacts'][k]['file']=k
    (failed/'assembly').write_text('first inspection, open circuit')
    (failed/'instruments').write_text('test DMM')
    # Old technician observations have a different status and receipt.
    archived=trial.doc('continuity')
    archived.update(result='FAIL',acquisition_id=old_receipt['acquisition_id'])
    old['artifacts']['continuity']['acquisition_id']=old_receipt['acquisition_id']
    save(failed/'continuity',archived)
    save(failed/'draft.json',old)
    do(script,failed,'--partial','FAIL','I03','--reason','open feedback')
    inspect(failed,'FAIL')
    pin=digest(failed/'run.json')
    do(script,current,'--start',lot,serial,current.name,'--retest-of',failed.name)
    started=read(current/'draft.json')
    assert started['parent_sha256']==pin
    import copy
    now=dict(copy.deepcopy(trial.run),parent_run=failed.name,parent_sha256=pin)
    for key in now['artifacts']:
        shutil.copyfile(trial.folder/key,current/key)
    rows=trial.rows('record.csv')
    for r in rows:
        r.update(parent_run=failed.name,parent_sha256=pin)
        if r['test_id']=='I07':
            r.update(first_pass='no',rework_minutes=2,rework_cause='feedback repair')
    (current/'record.csv').write_text(encode(rows))
    for k in now['artifacts']:
        now['artifacts'][k]=dict(now['artifacts'][k],sha256='')
    save(current/'draft.json',now)
    do(script,current,fault='reused failed evidence I03')
    assert not (current/'run.json').exists()
    print('E99 | 2 S3 rejected I03 replay with new receipt and new assembly file')
    fresh=read(current/'continuity')
    fresh['observations']['continuity']='DMM after repair recorded 0.08 ohm'
    save(current/'continuity',fresh)
    from review_test import reviews
    for k,item in now['artifacts'].items():
        item['sha256']=digest(current/item['file'])
    reviews(current,now)
    save(current/'draft.json',now)
    do(script,current)
    inspect(current,'MANUAL REVIEW REQUIRED')
    assert digest(failed/'run.json')==pin
    inspect(failed,'FAIL')
    print('E99 | 2 S3 failed I03 preserved, changed continuity plus new assembly reached manual review')


def challenge(trial,trace):
    identity(trial)
    recovery(trial,trace)
    display(trial)
    zero(trial)
    recovery_traveler(trial)
