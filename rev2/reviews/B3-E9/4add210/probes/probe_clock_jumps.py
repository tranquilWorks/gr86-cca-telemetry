"""Synthetic, checksummed GR1 records through public desktop reader and trip coverage. Argument is the E9 directory."""
from pathlib import Path
import csv,sys,tempfile,json
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(sys.argv[1]).resolve()/'desktop'))
from test_replay import Writer,run
from trip import coverage
def test(case,sets):
    with tempfile.TemporaryDirectory() as d:
        root=Path(d)
        src=root/'src'; src.mkdir()
        for i,(boot,seconds) in enumerate(sets,1):
            w=Writer(src,i,boot)
            for k,sec in enumerate(seconds):
                t=(k+1)*1000000
                w.add('GP1',t,1,1000000,1,k+1)
                w.add('GT1',t+110000,1,20261214,sec*1000,k+1)
                if case=='power_tail' and i==1 and k==len(seconds)-1:continue
                w.add('GL1',t+110000,1,332000000+900*k,-1120000000,k+1,fmt='iiI')
                w.add('GV1',t+110000,1,10000,0,k+1)
        out=root/'result'
        idx=run(src.iterdir(),out,100)
        plan=json.loads((out/'trip-template.json').read_text())
        plan.update(unit='0000000000000005',trip='track')
        for item in plan['sessions']:item['trip']='track'
        folder=out/idx[0]['folder']
        report=json.loads((folder/'manifest.json').read_text())
        print(case,'index review', [s['review'] for s in idx],'clock reversal',report.get('clock_reversal'), 'first session duration in us',
              {k:report['last_verified'][k]-report['first_verified'][k] for k in ('boot_us','utc_us')})
        with (folder/'channels.csv').open() as f:
            print('speed quality',[r['quality'] for r in csv.DictReader(f) if r['stream']=='GNSS speed'])
        try:
            gap=coverage(out,plan)[0]
            print('gap and uncertainty, us',gap['duration_us'],gap['uncertainty_us'])
        except ValueError as e:print('rejected',e)
test('control',[(101,[10,11,12,13]),(102,[20,21])])
test('forward_jump',[(101,[10,11,15,16]),(102,[20,21])])
test('forward_day',[(101,[10,11,211,212]),(102,[220,221])])
test('reverse_tail',[(101,[10,11,4]),(102,[20,21])])
test('reverse_pair',[(101,[10,11,4,5]),(102,[20,21])])
test('same_boot_overlap',[(101,[10,11]),(101,[20,21])])
test('power_tail',[(101,[10,11]),(102,[20,21])])
