"""From E9, inject 3.1 s synthetic mount delay into host card mock. No target changes."""
import csv, pathlib, subprocess, sys, tempfile
sys.dont_write_bytecode=True
sys.path.insert(0,str(pathlib.Path('firmware-source/firmware/rev1/tests').resolve()))
import test_storage_worker as harness
for old,new in [('++mountAttempts;', '++mountAttempts; if(scenario=="normal")clockMs+=3100;'),('>1750', '>4850')]:
    assert harness.FIXTURE.count(old)==1
    harness.FIXTURE=harness.FIXTURE.replace(old,new)
harness.StorageWorker.setUpClass()
try:
    with tempfile.TemporaryDirectory() as d:
        (pathlib.Path(d)/'AABBCCDD.GR1').write_text('old')
        log=subprocess.check_output([harness.StorageWorker.e9,'normal'],cwd=d,text=True)
        print(log,end='')
        row,=csv.DictReader(log.splitlines())
        print('Cycle B aligned us', {k:int(v)+2205000 for k,v in row.items()})
        print('F1 good to durable sync plus both errors, us',int(row['sync'])+2205000-1999000+20)
        assert int(row['sync'])-int(row['mount'])==1008000
finally:
    harness.StorageWorker.tearDownClass()
