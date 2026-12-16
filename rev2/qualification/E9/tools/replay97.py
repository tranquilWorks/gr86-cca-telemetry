"""Replay extra tests on a trusted E9.7 checkout in a disposable tree. No changes to validation code."""
import hashlib,os,shutil,subprocess,sys,tempfile
from pathlib import Path

tools=Path(__file__).resolve().parent
hooks=[
    ('bench/first-article/test.py','    def bad_file(', 'article(folder,run,sim'),
    ('bench/first-article/routine_test.py','    third,_=build(', 'routine(unit,r,cmd'),
    ('bench/procurement/test_lots.py',"    command('lots.py',b,True", 'sourcing(approved,files,seal,a,b,app,cost_file'),
    ('desktop/test_boots.py','    print(\'PASS 4000', 'clocks(')]
def install(root,baseline):
    for file,mark,call in hooks:
        p=root/file
        raw=p.read_text()
        assert raw.count(mark)==1
        new="    sys.path.insert(0,str(Path(__file__).resolve().parents["+('1' if file.startswith('desktop') else '2')+"]/\'tools\'))\n"
        new+="    import challenge98\n    challenge98."+call+(', ' if not call.endswith('(') else '')+'baseline='+str(baseline)+')\n'
        p.write_text(raw.replace(mark,new+mark))

if __name__=='__main__':
    src=Path(sys.argv[1]).resolve()
    if hashlib.sha256((src/'SHA256SUMS').read_bytes()).hexdigest()!='182fec83c881d29e571b6b7980f99e2b86ac9b514fb0e83eb4dc11beca8058a9':
        raise SystemExit('Expected the original E9.7 handoff')
    with tempfile.TemporaryDirectory() as d:
        root=Path(d)/'rev2/qualification/E9'
        shutil.copytree(src,root)
        (root.parents[1]/'ASC-R2C').symlink_to(src.parents[1]/'ASC-R2C',target_is_directory=True)
        shutil.copyfile(src.parent/'procurement.py',root.parent/'procurement.py')
        subprocess.run(['sha256sum','--quiet','-c','SHA256SUMS'],cwd=root,check=True)
        assert "'E9.7'" in (root/'bench/first-article/inspect_run.py').read_text()
        shutil.copyfile(tools/'challenge98.py',root/'tools/challenge98.py')
        install(root,True)
        for f in ['desktop/test_boots.py','bench/first-article/test.py','bench/procurement/test_lots.py']:
            subprocess.run([sys.executable,'-B',f],cwd=root,check=True,
                           env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1'))
