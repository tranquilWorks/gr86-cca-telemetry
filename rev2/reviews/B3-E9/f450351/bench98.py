"""Reproduce E9.8 bench evidence discrepancies in a disposable copy.

Run python3 bench98.py <path/to/rev2/qualification/E9> [--fixed].
The default checks for the original discrepancies. --fixed tests corrected behavior.
Requires the normal E9 host test dependencies and the rev2 tree.
"""
import argparse
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

# Retain the project's synthetic setup, including the initial successful CLI run.
probes = r'''
    def check_case(name, expected, changes, **bounds):
        original = {k:(folder/k).read_bytes() for k in changes}
        doc = copy.deepcopy(run)
        doc['measured_bounds'].update(bounds)
        for k,value in changes.items():
            path=folder/k
            path.write_text(value)
            assert path.read_bytes() != original[k]
            doc['artifacts'][k]['sha256']=digest(path)
        (folder/'run.json').write_text(json.dumps(doc))
        proc=subprocess.run([sys.executable,str(Path(__file__).with_name('inspect_run.py')),str(folder)],
                            capture_output=True,text=True)
        out=json.loads(proc.stdout)
        assert not out['automatic_release'] and out['status'] in ('REJECT','MANUAL REVIEW REQUIRED')
        accepted=out['status']=='MANUAL REVIEW REQUIRED'
        assert proc.returncode==int(not accepted)
        print(name, '->',out['status'],out.get('reason',''), '| desired',
              'MANUAL REVIEW REQUIRED' if expected else 'REJECT')
        matches.append(accepted==expected)
        for k,value in original.items():
            (folder/k).write_bytes(value)
        (folder/'run.json').write_text(json.dumps(run))

    matches=[]
    # At boot SD is off. The first trace sample is consistent with zero.
    raw=(folder/'power_peaks').read_text()
    check_case('Q2 isolated boot 0.1 +/- 5 mA',True,
               dict(power_peaks=raw.replace('225,5,0,5','225,5,0.1,5',1)))
    # Cycle B begins off at 1997 ms. A cannot reconnect at 2030 ms.
    old=(folder/'ble_events').read_text()
    check_case('P3 BLE A in cycle B',False,
               dict(ble_events=old.replace('1000000,A','2030000,A')),ble_s=2.03102)
    # Logger resume at 59900 us leaves only 100 us until end of batch.
    # At 250 kbaud 8N1, the 20-byte header alone requires 800 us.
    turns=list(csv.DictReader(io.StringIO((folder/'bus_turns').read_text())))
    turns[1]['resume_us']='59900'
    check_case('D1 impossible 100 us batch',False,dict(bus_turns=encode(turns)))

    rx=list(csv.DictReader(io.StringIO((folder/'receiver').read_text())))
    rx[1]['age_us']='0'
    check_case('D1 impossible zero transport age',False,dict(receiver=encode(rx)))

    # Replay the worker power-bounce case. Move B forward 2 s to leave room for A.
    entries=loads(history())
    for key in "worker detect enable access mount write sync".split():
        entries['B'][0][key]+=2000000
    good=entries['A'][0]
    entries['A']=[dict(good,access=None,mount=None,write=None,sync=None,abort=849000),
                  dict(good,attempt=2,detect=1001000,enable=1036000,access=1061000,
                       mount=1061000,write=1076000,sync=2069000)]
    changed=dict(ble_events=old.replace('3998980,B','5998980,B'),attempts=json.dumps(entries))
    rows=list(csv.DictReader(io.StringIO('\n'.join(trace(sd=1036,wr=1076)))))
    for row in rows:
        t=int(row['t_us'])
        if row['cycle']=='B':
            row['t_us']=str(t+2000000)
        else:
            row.update(sd=int(839000<=t<849000 or t>=1036000),detect=int(100000<=t<847000 or t>=882000))
    check_case('P3 actual pre-access contact opening',True,dict(changed,reset_and_bulk=encode(rows)))
    for row in rows:
        if row['cycle']=='A':
            row.update(detect=int(int(row['t_us'])>=100000))
    check_case('P3 same early abort, contact never opens',False,dict(changed,reset_and_bulk=encode(rows)))
    assert all(x==('--fixed' in sys.argv) for x in matches), 'unexpected disposition, inspect output'
'''

if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('e9',type=Path)
    parser.add_argument('--fixed',action='store_true')
    args=parser.parse_args()
    source=args.e9.resolve()
    assert source.name=='E9' and source.parent.name=='qualification'
    with tempfile.TemporaryDirectory() as d:
        root=Path(d)/'rev2'
        shutil.copytree(source,root/'qualification/E9')
        shutil.copyfile(source.parent/'procurement.py',root/'qualification/procurement.py')
        shutil.copytree(source.parents[1]/'ASC-R2C',root/'ASC-R2C')
        target=root/'qualification/E9/bench/first-article/test.py'
        prefix,marker,_=target.read_text().partition("    cli(True,'MANUAL REVIEW REQUIRED')")
        assert marker, 'Cannot locate the successful baseline in test.py'
        target.write_text(prefix+marker+'\n'+probes)
        subprocess.run([sys.executable,str(target)]+(['--fixed'] if args.fixed else []),
                       cwd=target.parents[2],check=True)
