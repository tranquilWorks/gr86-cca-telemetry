"""Run the project's A01 retest in temporary copies and check reviewer sequencing."""
import subprocess, pathlib, sys, tempfile, shutil
src=pathlib.Path(sys.argv[1]).resolve()
with tempfile.TemporaryDirectory() as home:
    base=pathlib.Path(home)/'rev2'
    e=base/'qualification/E9'
    shutil.copytree(src,e)
    shutil.copyfile(src.parent/'procurement.py',e.parent/'procurement.py')
    shutil.copytree(src.parents[1]/'ASC-R2C',base/'ASC-R2C')
    p=e/'bench/first-article/test.py'
    text=p.read_text()
    prefix=text[:text.index('    sys.path.insert(0,str(Path(__file__).resolve().parents[2]')]
    failure=text[text.index('    # A prior failure can be superseded'):text.index('    from retest_test import retest_checks')]
    p.write_text(prefix + failure + """
    fresh_a01(folder,run,records,original_trace,12)
    token=separate_boot(prior,parent,4)
    write_record(prior/'record.csv',[dict(r,installed_boot=token) for r in failed])
    parent['artifacts']['record.csv']['sha256']=digest(prior/'record.csv')
    (prior/'run.json').write_text(json.dumps(parent))
    bind('old',digest(prior/'run.json'))
    def row(r,k):
        return next(v for v in r if v['test_id']==k)
    assert digest(folder/'reviewer')==digest(prior/'reviewer')
    assert row(records,'I07')['acquisition_id']==row(failed,'I07')['acquisition_id']
    print('reused I07 file and receipt:',row(records,'I07')['captured_utc'])
    print('A01 rerun:',row(records,'A01')['captured_utc'])
    cli(True,'MANUAL REVIEW REQUIRED')
    print('reused review hours before retest: MANUAL REVIEW REQUIRED')
    for hour in (11,13):
        r=row(records,'I07')
        r.update(receipt(run,'I07',hour))
        run['artifacts']['reviewer']['acquisition_id']=r['acquisition_id']
        obj=json.loads((folder/'reviewer').read_bytes())
        obj['acquisition_id']=r['acquisition_id']
        obj['observations']['disposition']='observed rework %d' % hour
        (folder/'reviewer').write_text(json.dumps(obj))
        run['artifacts']['reviewer']['sha256']=digest(folder/'reviewer')
        bind('old',digest(prior/'run.json'))
        cli(True,'MANUAL REVIEW REQUIRED')
        print('new review',r['captured_utc'], 'MANUAL REVIEW REQUIRED')
""")
    subprocess.run([sys.executable,str(p)],check=True,cwd=e)
