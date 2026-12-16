"""Relate P3's 12 V ramp pass to the actual inspection CLI. Synthetic traces only."""
from pathlib import Path
import sys,subprocess
qa=Path(sys.argv[1]).resolve()/'bench/first-article'
body,sep,_=(qa/'test.py').read_text().partition('    def bad_file(k,transform,why):')
assert sep
body+='''
    e9=Path(__file__).resolve().parents[2]
    with (e9/'checks/82e/ramps.csv').open() as stream:
        ramp,=[r for r in csv.DictReader(stream) if r['return_V']=='12' and
               r['temp_C']=='-20' and r['rise_ms']=='1000' and r['repeated']=='False' and r['claimed']=='True']
    assert ramp['main_on']=='True' and ramp['display_qualified']=='True'
    p=folder/'reset_and_bulk'
    with p.open() as stream:
        oldrows=list(csv.DictReader(stream))
    gate=-3  # illustrative SENSE follows the gate by 3 ms, t=0 is SENSE
    good=gate-int(ramp['main_ms_from_ramp_end'])
    assert good==-39
    print('Claimed -20 C profile. 6 to 12 V over 1000 ms. Gate after F1 good (ms)',gate-good)
    def replay(load_start):
        newrows=[]
        for i in range(good-1001,0):
            r=oldrows[0].copy()
            r.update(t_us=str(i*1000),ignition=str(int(i>=good-1000)),gate=str(int(i>=gate)),
                     input_good=str(int(i>=good)),F1_lower_V='%.3f'%(12-.006*max(0,min(1000,good-i))),
                     D101_upper_V=ramp['loaded_drop_V' if i>=load_start else 'start_drop_V'])
            newrows.append(r)
        for x in oldrows:
            r=x.copy()
            if r['cycle']=='A':
                if int(r['t_us'])<0:continue
                r['D101_upper_V']=ramp['loaded_drop_V']
            newrows.append(r)
        with p.open('w',newline='') as stream:
            w=csv.DictWriter(stream,fieldnames=oldrows[0].keys())
            w.writeheader()
            w.writerows(newrows)
        run['artifacts']['reset_and_bulk']['sha256']=digest(p)
        return newrows
    control=replay(0)
    cli(True,'MANUAL REVIEW REQUIRED')
    print('Control, drop becomes 1.15 V at SENSE. Advanced to manual review.')
    loaded=replay(gate+1)
    assert [int(r['t_us']) for r,s in zip(control,loaded,strict=True) if r!=s]==[-2000,-1000]
    cli(False,'unsupported cold path drop')
    print('1.15 V from the tick after gate. Only two pre-SENSE samples changed. Rejected for unsupported cold path drop.')
'''
subprocess.run([sys.executable,'-c','__file__='+repr(str(qa/'test.py'))+'\n'+body],cwd=qa,check=True)
