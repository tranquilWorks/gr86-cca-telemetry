"""Extra synthetic controls. Run on trusted E9.7 and E9.8 checkouts with tools/replay97.py."""
import csv
import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile


def report(label, reason, expected, baseline):
    status = 'BLOCKED' if reason else 'ADMITTED'
    print('PROBE', label, status, reason or 'manual review or field screen', sep=' | ', flush=True)
    if not baseline:
        assert reason and expected in reason, (label, expected, reason)


def article(folder, run, station, baseline=False):
    from pressure_test import encode, recording
    from inspect_run import digest
    inspector = Path(sys.modules['inspect_run'].__file__)
    meta = folder/'run.json'
    def probe(label, expected, changes, **bounds):
        originals = {k:(folder/k).read_bytes() for k in changes}
        doc = json.loads(json.dumps(run))
        doc['measured_bounds'].update(bounds)
        for key,raw in changes.items():
            path = folder/key
            if isinstance(raw, list):
                raw = encode(raw)
            path.write_bytes(raw.encode() if isinstance(raw,str) else raw)
            assert originals[key] != path.read_bytes()
            doc['artifacts'][key]['sha256'] = digest(path)
        meta.write_text(json.dumps(doc))
        proc = subprocess.run([sys.executable,inspector,folder],capture_output=True,text=True)
        result = json.loads(proc.stdout)
        assert result['status'] in ('REJECT','MANUAL REVIEW REQUIRED') and not result['automatic_release']
        report(label,result.get('reason'),expected,baseline)
        for key,raw in originals.items():
            (folder/key).write_bytes(raw)
        meta.write_text(json.dumps(run))

    def rows(key):
        return list(csv.DictReader(io.StringIO((folder/key).read_text())))
    # Change both ends proportionally. A ratiometric test alone cannot detect this fault.
    samples = rows('loom')
    for row in samples:
        bs = float(row['board_sig_V'])*1.01
        row.update(board_V=5.05,remote_V=5.03,board_sig_V=round(bs,7),remote_sig_V=round(bs-.01,7))
    from decimal import Decimal as D, ROUND_CEILING
    err = max(abs(D(r['logger_ratio'])-(D(r['board_sig_V'])+u)/(D('5.05')-u))
              for r in samples for u in (D('.001'),D('-.001')))
    probe('C2 both rails scaled 1 percent','terminal',dict(loom=samples),oil_board_min_V=5.049,
          oil_board_max_V=5.051,remote_min_V=5.029,remote_max_V=5.031,
          ratio_error=float(err.quantize(D('.000001'),rounding=ROUND_CEILING)))
    # A CRC-correct, UNSELECTED publication changes the RAM calibration, then restores it.
    samples = rows('loom')
    extra = dict(samples[0], t_us=1020000)
    capture = recording(station,[samples[0],extra,*samples[1:]],wrong_revision=True)
    probe('C2 intervening revision','changed pressure revision',dict(pressure=capture))
    trace = rows('reset_and_bulk')
    for r in trace:
        if r['cycle']=='A' and 100000<=int(r['t_us'])<806000:
            r['detect']='0'
    probe('P3 UART detect 2 ms before closure','contact history',dict(reset_and_bulk=trace))
    attempts = json.loads((folder/'attempts').read_text())
    attempts['A'][0]['attempt']=2
    attempts['A'].insert(0,dict(attempts['A'][0],attempt=1,detect=801000,abort=802000,
                               enable=None,access=None,mount=None,write=None,sync=None))
    probe('P3 phantom interrupted insertion','contact history',dict(attempts=json.dumps(attempts)))
    probe('D1 unsupported guard','rs485_min_guard_us',{},rs485_min_guard_us=12000)
    probe('P3 unsupported BLE time','ble_s',{},ble_s=.001)
    peaks=rows('power_peaks')
    peaks[0].update(sd_mA='80',sd_u='90',bulk_upper_mA='4')
    if 'charge_upper_mA' in peaks[0]:peaks[0]['charge_upper_mA']='.2'
    probe('Q2 unresolved boot isolation','boot isolation',dict(power_peaks=peaks))
    probe('Q2 conflicting SD sample columns','CSV',dict(power_peaks=''.join(
        ('sd_mA,' if i==0 else '900,')+line for i,line in enumerate(
            (folder/'power_peaks').read_text().splitlines(keepends=True)))))
    raw=(folder/'attempts').read_text()
    probe('S3 contradictory worker JSON','duplicate JSON',dict(attempts=raw.replace('"lost": 0','"lost": 8,"lost": 0',1)))
    raw=rows('record.csv')
    next(r for r in raw if r['test_id']=='I07')['rework_cause']='R122 replaced'
    probe('S3 reworked first pass','first-pass',{'record.csv':raw})


def routine(unit,record,cmd,baseline=False):
    original=(unit/'unit.json').read_bytes()
    for name,patch,why in [('storage',dict(bytes_written=512.9,bytes_read=512.1),'storage readback'),
                          ('startup',dict(good_us=1000,sync_us=1001,edge_error_us=10),'startup')]:
        p=unit/name
        raw=p.read_bytes()
        p.write_text(json.dumps(dict(json.loads(raw),**patch)))
        files=dict(record['files'],**{name:hashlib.sha256(p.read_bytes()).hexdigest()})
        (unit/'unit.json').write_text(json.dumps(dict(record,files=files)))
        result=subprocess.run(cmd,capture_output=True,text=True)
        reason=result.stdout.strip() if result.returncode else None
        report('V2 '+name,reason,why,baseline)
        p.write_bytes(raw)
        (unit/'unit.json').write_bytes(original)


def sourcing(approved,files,seal,a,b,app,cost_file,baseline=False):
    import shutil
    original=approved.read_text()
    for i,label in enumerate(('second ID same key','ambiguous quantity column')):
        before=files[0].read_bytes()
        if i==0:
            approved.write_text(original+'ALIAS,Other,pub\n')
        else:
            files[0].write_bytes(b''.join((b'allocated,' if j==0 else b'0,')+line
                                          for j,line in enumerate(before.splitlines(keepends=True))))
        seal()
        shutil.copyfile(approved,app/'suppliers.csv')
        for name in ('lots.py','cost.py'):
            shutil.copyfile(approved.parent/'purchase-calendar.csv',app/'purchase-calendar.csv')
            args=[sys.executable,name,str(a),str(b),*files]
            if name=='cost.py':args.append(cost_file)
            result=subprocess.run(args,cwd=app,text=True,capture_output=True)
            reason=result.stderr.splitlines()[-1] if result.returncode else None
            report('S1 '+label+' '+name,reason,'supplier key' if not i else 'CSV',baseline)
        approved.write_text(original)
        files[0].write_bytes(before)
    shutil.copyfile(approved,app/'suppliers.csv')
    seal()


def clocks(baseline=False):
    from trip import coverage
    with tempfile.TemporaryDirectory() as d:
        root=Path(d)
        sessions=[]
        idx=[]
        for i,key in enumerate('ABC'):
            ident=dict(unit='unit',boot=key)
            sessions.append(dict(trip='trip',folder=key,boot=key,sha256=[key]))
            idx.append(dict(folder=key,identity=ident))
            (root/key).mkdir()
        plan=dict(trip='trip',unit='unit',sessions=sessions)
        (root/'index.json').write_text(json.dumps(idx))
        for span in (7300,7299,7000):
            for i,key in enumerate('ABC'):
                pt=dict(boot_us=4001,utc_us=[0,3650,span][i],uncertainty_us=350)
                doc=dict(identity=idx[i]['identity'],header=dict(board_profile=7,chain_seed=9),
                    boot_min=4001,boot_max=4001,first_verified=pt,last_verified=pt,
                    segments=[dict(sha256=key,valid_bytes=1,size=1)])
                if not baseline:
                    doc.update(decoder='E9.9',clock_points=[dict(pt,count=1)],clock_bound_us=100)
                path=root/key/'manifest.json'
                path.write_text(json.dumps(doc))
                if not baseline:idx[i]['manifest_sha256']=hashlib.sha256(path.read_bytes()).hexdigest()
            (root/'index.json').write_text(json.dumps(idx))
            try:gaps=coverage(root,plan)
            except ValueError as err:
                assert span<7300 and not list(root.glob('coverage.*'))
                reason=str(err)
            else:
                assert sum(g['duration_us'] for g in gaps)==span
                reason=None
            if span<7300:
                report('T1 three boots span '+str(span),reason,'incompatible',baseline)
            else:
                print('PASS three-boot equality at 7300 us plus 700 us uncertainty')
