"""Temporary host-only modifications to the E9.4 test fixture. Run beside, not inside, the checkout."""
from pathlib import Path
import sys,subprocess,tempfile,shutil
e9=Path(sys.argv[1]).resolve()/'rev2/qualification/E9'
with tempfile.TemporaryDirectory() as work:
    dest=Path(work)/'rev2/qualification/E9'
    for src in ('../procurement.py','../../ASC-R2C/production/factory-catalog.json','../../ASC-R2C/production/cost-25x2.csv'):
        (dest/src).parent.mkdir(parents=True,exist_ok=True)
        shutil.copy2(e9/src,dest/src)
    shutil.copytree(e9,dest,dirs_exist_ok=True,ignore=shutil.ignore_patterns('__pycache__'))
    qa=dest/'bench/first-article'
    template=(qa/'test.py').read_text()
    fixture=template.split('    def bad_file(k,transform,why):')[0]
    changed=fixture.replace("'B',1500,395,1045,1085","'B',1500,395,7045,7085")
    assert fixture!=changed
    temp=qa/'scratch_q.py'
    temp.write_text(changed+'''    print('Accepted SD 7.045 s, first write 7.085 s, stated sd_s=4.0 s')\n''')
    subprocess.run([sys.executable,temp],check=True)
    temp.write_text(fixture+r"""
    p=folder/'loom'
    raw=p.read_text()
    data=raw.replace('5,4.98,10,10,1,73,1,4.492,4.482,.8984,150,.1,60','5,4.98,10,10,1,72.99,1,4.492,4.482,.8984,150,.1,60')
    assert data!=raw
    p.write_text(data)
    run['artifacts']['loom']['sha256']=digest(p)
    cli(False,'loom plan coverage')
    print('Rejected one 72.99 mA reading in 73 mA step with 1 mA uncertainty')
    failed=folder.parent/'failed'
    tr=Path(__file__).with_name('traveler.py')
    def invoke(args,code,why):
        p=subprocess.run([sys.executable,str(tr),*args],capture_output=True,text=True)
        assert p.returncode==code and why in p.stdout+p.stderr
        print((p.stdout or p.stderr).splitlines()[-1].replace(str(folder.parent),'<scratch>'))
    invoke([failed,'--start','LOT','SERIAL','failed'],0,'BLOCKED')
    with (failed/'record.csv').open() as f: records=list(csv.DictReader(f))
    records[2].update(result='FAIL',measured='Continuity check failed at I03',scope='I03')
    write_record(failed/'record.csv',records)
    draft=json.loads((failed/'draft.json').read_text())
    for key in ('instruments','assembly'):
        artifact=failed/key
        artifact.write_text('Synthetic unpowered inspection evidence for '+key)
        draft['artifacts'][key].update(file=key,sha256=digest(artifact))
    (failed/'draft.json').write_text(json.dumps(draft))
    invoke([failed],1,'station')
    invoke([folder.parent/'retest','--start','LOT','SERIAL','retest','--retest-of','failed'],1,'FileNotFoundError')
""")
    subprocess.run([sys.executable,temp],check=True)
