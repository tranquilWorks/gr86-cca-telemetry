from pathlib import Path
import subprocess,sys
import tempfile,shutil
scratch=tempfile.TemporaryDirectory()
d=scratch.name
src=Path(sys.argv[1]).resolve()
shutil.copytree(src/'rev2',Path(d)/'rev2')
qa=Path(d)/'rev2/qualification/E9/bench/first-article'
text=(qa/'test.py').read_text().partition('    def bad_file(k,transform,why):')[0]
text=text.replace("due='2027-01-01',bandwidth_Hz=40000","due='2026-12-15',bandwidth_Hz=40000")
probe2=(qa/'routine_test.py').read_text().split('    trial(True)')[0]+'''    trial(True)
    print('PASS baseline same serial, exact same MAC, station evidence and boot as representative')
    copy=unit.parent/'NEWUNIT'
    unit.rename(copy)
    unit=copy
    for k in (*steps,'station','startup','storage','display'):
        o=json.loads((unit/k).read_text())
        o['serial']=unit.name
        (unit/k).write_text(json.dumps(o))
    r['files']={k:digest(unit/k) for k in sorted(artifacts)}
    trial(True,serial=unit.name)
    print('PASS routine newly labeled serial with same MAC, boot, calibration, power traces as representative')
    s=json.loads((unit/'station').read_bytes())
    s['equipment']['instruments']['DMM']['serial']='DIFFERENT_DMM'
    (unit/'station').write_text(json.dumps(s))
    r['files']={k:digest(unit/k) for k in sorted(artifacts)}
    trial(True,serial=unit.name)
    print('PASS swapped DMM serial with no change to scope or signed config')
    s['equipment']['instruments']['DMM']['serial']='SIM-DMM'
    s['date']='2026-12-16'
    (unit/'station').write_text(json.dumps(s))
    r['files']={k:digest(unit/k) for k in sorted(artifacts)}
    trial(True,serial=unit.name,utc_date=s['date'])
    print('PASS unit',s['date'],'effective power due',json.loads((folder/'instruments').read_bytes())['power']['due'],'stated',cfg['calibration_due'])
'''
script=text+'    exec('+repr(probe2)+')\n    exercise(folder,run,cli)\n'
subprocess.run([sys.executable,'-c',"__file__="+repr(str(qa/'test.py'))+"\n"+script],cwd=qa,check=True)
