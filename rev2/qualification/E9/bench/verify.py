"""Read-only checks against the frozen numerical evidence. Run with python3, assertions enabled."""
import csv,gzip,json,math,subprocess,sys,tempfile
from pathlib import Path
here=Path(__file__).resolve().parent
power=here/'procurement'
fixture=here/'retention'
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
    assert low(ok,'upper_mV')>7.9 and low(ok,'lower_mV')>16.5
    for n in (25,50):
        r=read(power/f'RFQ-{n}.csv')
        assert len(r)==164 and sum(int(x['required']) for x in r if x['refs']!='LOT')==367*n
    print('RFQ populations validated, no supplier allocation assumed')
def check_fixture():
    assert 'ERC messages: 0  Errors 0  Warnings 0' in (fixture/'erc').read_text()
    for log in ['drc','drc10']:
        s=(fixture/log).read_text()
        assert all('Found 0 '+k in s for k in ['DRC violations','unconnected pads','Footprint errors'])
    assert len(read(fixture/'BOM.csv'))==len(read(fixture/'placements.csv'))==13
    rows=read(fixture/'corners.csv')
    assert len(rows)==2160
    for current,count in [(28,432),(75,432),(100,360),(150,224),(300,16)]:
        a=[r for r in rows if int(r['combined_uA'])==current]
        assert len(a)==432 and sum(r['both']=='True' for r in a)==count
        print(current,'uA, passing',count,'of 432, worst first/long volts',low(a,'first_V'),low(a,'long_V'))
    repeated=read(fixture/'repeated.csv')
    assert len(repeated)==2160 and low(repeated,'fast_V')>2
    print('RB1 ERC and DRC logs, placement counts and five-cycle screening pass')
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
    check_fixture()
    out=subprocess.check_output([sys.executable,str(fa/'test.py')],text=True)
    print(out,end='')
