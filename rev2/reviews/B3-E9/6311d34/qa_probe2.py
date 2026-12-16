from pathlib import Path
import subprocess,sys
import tempfile,shutil
scratch=tempfile.TemporaryDirectory()
d=scratch.name
src=Path(sys.argv[1]).resolve()
shutil.copytree(src/'rev2',Path(d)/'rev2')
qa=Path(d)/'rev2/qualification/E9/bench/first-article'
source=(qa/'test.py').read_text()
text=source.partition('    def bad_file(k,transform,why):')[0]
text+='''    orig=(folder/'power_peaks').read_bytes()
    with (folder/'power_peaks').open() as yy:
        rows=list(csv.DictReader(yy))
    for row in rows:
        if row['phase']=='write' and row['t_us']!='20040':row['sd_mA']='0'
    with (folder/'power_peaks').open('w',newline='') as yy:
        x=csv.DictWriter(yy,fieldnames=rows[0].keys());x.writeheader();x.writerows(rows)
    run['artifacts']['power_peaks']['sha256']=digest(folder/'power_peaks')
    cli(True,'MANUAL REVIEW REQUIRED')
    print('PASS only SD current at 20040. Event=20050, nominal event & all remaining samples=0±5, u=8.')
    (folder/'power_peaks').write_bytes(orig)
    run['artifacts']['power_peaks']['sha256']=digest(folder/'power_peaks')
'''
text+=source[source.index('    # A prior failure'):source.index("    for name in ('scope_power','reset_and_bulk')")]
text+='''    print('PASS child first_pass=',next(r['first_pass'] for r in records if r['test_id']=='I07'),'despite A01 FAIL parent')
    original_traveler=(prior/"record.csv").read_bytes()
    for key,sub in [('operator','wrong'),('utc_date','2025-01-01'),('boot_after','NEWBOOT'),('instrument_record','new-instr')]:
        (prior/'record.csv').write_bytes(original_traveler)
        with (prior/'record.csv').open() as yy:
            rows=list(csv.DictReader(yy))
        for row in rows:row[key]=sub
        write_record(prior/'record.csv',rows)
        parent['artifacts']['record.csv']['sha256']=digest(prior/'record.csv')
        (prior/'run.json').write_text(json.dumps(parent))
        bind('old',digest(prior/'run.json'))
        cli(True,'MANUAL REVIEW REQUIRED')
        print('PASS parent traveler conflicts with metadata on',key)
'''
subprocess.run([sys.executable,'-c',"__file__="+repr(str(qa/'test.py'))+"\n"+text],cwd=qa,check=True)
