"""Run after tools/power.sh. Keep the issued starting load for all 60 trials."""
import sys,os,csv
from pathlib import Path
root=Path(__file__).resolve().parents[1]
work=Path(sys.argv[1]).resolve()
os.chdir(work)
sys.path.insert(0,str(work/'power'))
os.environ['ISSUED_CASES']=str(work/'power/issued')
from regulated import conditions,bind,read
from model import simulate
base=bind('evidence/native.xml','evidence/BOM.csv')
base['C131']+=base['C136']
levels={'issued':.99}
for row in read(root/'checks/concurrent.csv'):
    if row['case'] in ('recording','start_write') and row['efficiency']=='0.8':levels[row['case']]=float(row['external_A'])
assert len(levels)==3
levels['conditional_write']=next(float(x['U121_A'])-.008 for x in read(root/'checks/46c/phases.csv') if x['phase']=='write and reconnect' and x['eta']=='0.8')
with (root/'checks/refinement.csv').open('w') as f:
    w=csv.writer(f)
    w.writerow('profile external_A suite line timestep_ns min_V max_V peak_A current_cutoffs slack_ns passed'.split())
    for suite,i in [('uvlo',1178),('uvlo',197),('timing',255)]:
        c,env=conditions(read(work/'power/issued'/(suite+'.csv'))[i-2],'hot')
        env.update(LEGS='2',LOAD_DELAY_NS='0')
        assert float(c['step_A'])==.99
        for label,load in levels.items():
            for step in [5,2.5,1.25,.625,.3125]:
                # Override only the loaded interval. model.arguments otherwise also changes the pre-load.
                import model
                original=model.arguments
                def arguments(*args):
                    v=original(*args)
                    assert v[17:19]==[.15,.99]
                    v[18]=load
                    return v
                model.arguments=arguments
                result=simulate('power/passives',base,dict(c,dt_ns=step),env=env)
                model.arguments=original
                w.writerow([label,load,suite,i,step,min(result['min_V'],result['pre_min_V']),
                    max(result['max_V'],result['pre_max_V']),result['whole_peak_A'],result['current_limit_cutoffs'],
                    result['regulated_off_slack_ns'],result['pass']])
