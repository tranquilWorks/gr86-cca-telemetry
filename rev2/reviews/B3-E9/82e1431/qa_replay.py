"""Run against a trusted E9.5 checkout. Synthetic observations only, without device access."""
import sys,tempfile,subprocess,shutil
from pathlib import Path
root=Path(sys.argv[1]).resolve()
with tempfile.TemporaryDirectory() as tmp:
    dest=Path(tmp)/'rev2/qualification/E9'
    shutil.copytree(root/'rev2/qualification/E9',dest)
    for item in ('rev2/qualification/procurement.py','rev2/ASC-R2C/production/factory-catalog.json','rev2/ASC-R2C/production/cost-25x2.csv'):
        (Path(tmp)/item).parent.mkdir(exist_ok=True,parents=True)
        shutil.copy2(root/item,Path(tmp)/item)
    sys.path.insert(0,str(dest/'firmware-source/firmware/rev1/tests'))
    import test_storage_worker as w
    w.FIXTURE=w.FIXTURE.replace('assert(workerUs==200000', 'printf("STAMPS %u %u %u %u %u\\n",workerUs.load(),enableUs.load(),cardUs.load(),dataUs.load(),healthyUs.load()); assert(workerUs==200000')
    worker=w.StorageWorker
    worker.setUpClass()
    (Path(tmp)/'AABBCCDD.GR1').write_text('older session')
    reply=subprocess.check_output([worker.e9,'normal'],text=True,cwd=tmp)
    worker.tmp.cleanup()
    print('Production worker using test clock, us',reply,flush=True)
    worker_us,sd_us,ready_us,data_us,sync_us=map(int,reply.strip().split()[1:])
    assert worker_us==200000 and sd_us==830000 and ready_us==850000
    assert data_us%1000==sync_us%1000==0
    qa=dest/'bench/first-article'
    template=(qa/'test.py').read_text()
    entry=qa/'qa95_tests.py'
    probe=template.partition("    bad_file('reset_and_bulk'")[0]
    probe=probe.replace('i>=start+21','i>=start+(20 if cycle=="A" and start in (830,831) else 21)')
    probe=probe.replace('if cycle=="B" else 950','if cycle=="B" else (LAG if start in (830,831) else 950)').replace("else 950)+1","else (LAG if start in (830,831) else 950))+1")
    probe=probe.replace('def trace(sd=',f'LAG={(sync_us-data_us)//1000}\n            def trace(sd=')
    probe+=r"""
    bad_file('reset_and_bulk',lambda _: '\n'.join(trace(bs=7045,bw=7085))+'\n','late recording')
    print('Old late-recording trial 7085 ms is rejected as intended')
    bad_file('reset_and_bulk',lambda _: '\n'.join(trace(sd=830,wr=DATA_MS))+'\n','early SD enable')
    print('Normal worker rejected with uncertainty, exactly 630 ms, 10 us error per edge')
    bad_file('reset_and_bulk',lambda _: '\n'.join(trace(sd=831,wr=DATA_MS+1))+'\n','early card ready')
    print('Enable margin added but mount at exactly 20 ms still rejected')

    # The restart model explicitly includes slow ramps to 12 V. Main gate closure
    # is not SENSE. This illustrative 41 ms downstream delay tests that distinction.
    with (root/'checks/234/restart.csv').open() as f:start=list(csv.DictReader(f))
    slow=[r for r in start if r['return_V']=='12' and r['rise_ms']=='1000']
    print('Slow 12 V returns with main on before F1 exceeds 12 V:',
          sum(int(r['main_ms_from_ramp_end'])<0 for r in slow),'of',len(slow),
          'earliest offset',min(int(r['main_ms_from_ramp_end']) for r in slow),'ms')
    def slow_return(raw):
        import io
        stream=io.StringIO()
        data=csv.DictReader(io.StringIO(raw))
        writer=csv.DictWriter(stream,data.fieldnames)
        writer.writeheader()
        for row in data:
            if row['cycle']=='B':
                ms=int(row['t_us'])//1000-2000
                row['input_good']=str(int(ms>=60))
                row['F1_lower_V']=str(12-.006*max(0,60-ms))
            writer.writerow(row)
        return stream.getvalue()
    old_sd=run['measured_bounds']['sd_s']
    run['measured_bounds']['sd_s']=1.97502
    bad_file('reset_and_bulk',slow_return,'sense before input')
    run['measured_bounds']['sd_s']=old_sd
    print('Illustrative SENSE rise 60 ms before 12 V crossing rejected.')
    power=folder/'power_peaks'
    before=power.read_text()
    changed=before.replace('0,225,5,170,5','0,225,5,0,5')
    assert before!=changed
    power.write_text(changed)
    run['artifacts']['power_peaks']['sha256']=digest(power)
    run['measured_bounds']['sd_peak_mA']=5
    cli(True,'MANUAL REVIEW REQUIRED')
    print('Zero measured SD current at every phase including write, sync, and retry advanced to manual review.')
    power.write_text(before)
    run['artifacts']['power_peaks']['sha256']=digest(power)
    run['measured_bounds']['sd_peak_mA']=175
    prior=folder.parent/'prior'
    prior.mkdir()
    parent=copy.deepcopy(run)
    parent.update(run_id='prior')
    for k in run['artifacts']:
        (prior/k).write_bytes((folder/k).read_bytes())
    write_record(prior/'record.csv',[dict(r,run_id='prior',result='FAIL' if r['test_id']=='A01' else r['result']) for r in records])
    parent['artifacts']['record.csv']['sha256']=digest(prior/'record.csv')
    (prior/'run.json').write_text(json.dumps(parent))
    run.update(parent_run='prior',parent_sha256=digest(prior/'run.json'))
    write_record(folder/'record.csv',[dict(r,parent_run=run['parent_run'],parent_sha256=run['parent_sha256']) for r in records])
    run['artifacts']['record.csv']['sha256']=digest(folder/'record.csv')
    cli(True,'MANUAL REVIEW REQUIRED')
    (prior/'scope_power').unlink()
    (prior/'reset_and_bulk').write_text('modified startup capture')
    cli(True,'MANUAL REVIEW REQUIRED')
    print('Retest accepted for manual review after full failed parent lost scope_power and changed reset_and_bulk.')
    (prior/'record.csv').write_text('changed')
    cli(False,'parent traveler')
    print('Changing parent record.csv rejected as intended.')
""".replace('DATA_MS',str(data_us//1000))
    entry.write_text(probe)
    subprocess.run([sys.executable,entry],cwd=tmp,check=True)
