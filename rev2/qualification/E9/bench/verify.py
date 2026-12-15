"""Read-only checks against the frozen numerical evidence. Run with python3, assertions enabled."""
import csv,gzip,json,math,subprocess,sys,tempfile
from pathlib import Path
here=Path(__file__).resolve().parent
power=here/'procurement'
retention=here/'retention'
fa=here/'first-article'
def read(path):
    with (gzip.open(path,'rt') if path.suffix=='.gz' else path.open()) as f:return list(csv.DictReader(f))
def low(rows,key):return min(float(r[key]) for r in rows)
def high(rows,key):return max(float(r[key]) for r in rows)
def check_sweep():
    a=read(here.parent/'checks/regulator.csv.gz')
    b=read(power/'wide.csv.gz')
    assert len(a)==len(b)==13664
    assert all(list(x.values())[:15]==list(y.values())[:15] for x,y in zip(a,b))
    for name,rows in [('baseline',a),('wide',b)]:
        assert all(x['expected']==x['pass'] for x in rows)
        ok=[x for x in rows if x['pass']=='True']
        assert len(ok)==13632
        print(name,len(ok),'passing, 32 controls rejected, minimum lower/upper mV and off-time ns',
              *(low(ok,k) for k in ('lower_mV','upper_mV','regulated_off_slack_ns')))
    assert low(ok,'upper_mV')>5.68 and low(ok,'lower_mV')>9.57
    refine=read(here.parent/'checks/refinement.csv')
    assert len(refine)==45 and all(r['passed']=='True' for r in refine)
    assert len(read(here.parent/'checks/outer-review.csv'))==708
    assert sum(r['review']=='missing body' for r in read(here.parent/'checks/fit-review.csv'))==31
    print('PASS 45 hot timestep trials, 708 narrow segments and 31 unresolved bodies inventoried')
    for n in (25,50):
        r=read(power/f'RFQ-{n}.csv')
        assert len(r)==169 and sum(int(x['required']) for x in r if x['refs']!='LOT')==367*n
    print('RFQ populations validated, no supplier allocation assumed')
def check_retention():
    import itertools
    sys.path.insert(0,str(retention))
    sys.path.insert(0,str(power))
    import simulate,split
    simulate.contract()
    rows=read(retention/'results.csv')
    assert len(rows)==1110
    for row,(name,profile,conditions) in zip(rows,simulate.generate()):
        assert (row['case'],row['profile'])==(name,profile)
        assert tuple(map(float,list(row.values())[2:8]))==conditions
        assert (row['retained']=='True')==(float(row['final_outage_min_V'])>=2)
        if float(row['RC_end_V'])>.05:
            assert abs(float(row['RC_end_V'])-float(row['end_V']))<.001
    assert .087<float(rows[0]['end_V'])<.089 and 2.454<float(rows[2]['end_V'])<2.456
    assert all(r['retained']=='False' for r in rows if r['profile']=='first')
    for current,count in [(18,216),(28,192),(45,102),(75,24),(168,0)]:
        a=[r for r in rows if r['case']=='grid' and int(r['total_uA'])==current]
        assert len(a)==216 and sum(r['retained']=='True' for r in a)==count
        print('E9 300 s on, 1800 s off,',current,'uA, passing',count,'of 216')
    assert list(split.routes())==read(power/'assembler.csv')
    for n in range(3):
        for extra in itertools.combinations(sorted(split.allowed),n):split.check(extra)
    assert len((power/'splits.txt').read_text().splitlines())==7
    print('Seven factory and owner splits reconcile with 367 total positions')
    traveler=read(fa/'record.csv')
    assert [r['test_id'] for r in traveler]==[f'{k}{i:02d}' for k,n in [('I',7),('A',9)] for i in range(1,n+1)]
    assert all(r['result']=='BLOCKED' and not r['measured'] for r in traveler)
    print('ITP and ATP template contains 16 pending rows')
    s=read(fa/'damping.csv')
    assert len(s)==576
    for i in (0,22,33,47):
        a=[r for r in s if int(r['series_ohm'])==i]
        assert len(a)==144 and all(r['mid_crossings']=='1' for r in a)
        print(i,'ohm, peak V and 5% settling ns',high(a,'peak_V'),high(a,'settled_5pct_ns'))
    with tempfile.TemporaryDirectory() as d:
        r=subprocess.run([sys.executable,str(fa/'inspect_run.py'),d],capture_output=True)
        assert r.returncode==1 and json.loads(r.stdout)['status']=='BLOCKED'
    print('No evidence means BLOCKED')
if __name__=='__main__':
    if not __debug__:sys.exit('run with assertions enabled')
    check_sweep()
    check_retention()
    out=subprocess.check_output([sys.executable,str(fa/'test.py')],text=True)
    print(out,end='')
