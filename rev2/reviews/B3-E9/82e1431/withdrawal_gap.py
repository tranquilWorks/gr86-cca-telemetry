"""Reproduce a retraction 110 ms after a 10 Hz fix on one mount.
From E9 run PYTHONPATH=desktop python3 /path/to/withdrawal_gap.py
Use --fixed to assert the intended post-correction behavior.
"""
from test_replay import Writer, run, gr
from pathlib import Path
import json, csv, tempfile, sys
fixed='--fixed' in sys.argv
for source in ('GZ1','GG1'):
  for mode in ['clean','rollover','drop','rollover+drop']:
    with tempfile.TemporaryDirectory() as d:
        root=Path(d)
        w=Writer(root,1)
        for i in range(42):
            t=4000000+i*100000
            if i%10==0:
                w.add('GP1',t,1,1000000,1,4+i//10)
            if i:
                w.add('GZ1',t+110000,1,20261214,10000+(i-1)*100,i)
            w.add('GT2',t+110000,1,20261214,10000+i*100,i+1)
            w.add('GL1',t+110000,1,332000000,-1120000000,i+1,fmt='iiI')
            w.add('GV1',t+110000,1,10000,0,i+1)
            if i==11:
                if 'rollover' in mode: w.start(1)
                if 'drop' in mode: w.seq+=1  # Queue overflow advances the sequence, even for a dropped record.
                if source=='GZ1':
                    w.add('GZ1',t+120000,0,20261214,11000,11)
                else:
                    w.add('GG1',t+120000,0,11000,gr.MISSING,0,0,0,fmt='IiBHB')
        out=root/'out'
        idx,=run([p for p in root.iterdir() if p.is_file()],out,100)
        report=out/idx['folder']
        meta=json.loads((report/'manifest.json').read_text())
        with (report/'channels.csv').open() as f:
            data=list(csv.DictReader(f))
        withdrawn=data[30:33]
        row=withdrawn[0]
        anchors=json.loads((report/'anchors.json').read_text())
        pairs=[(i['first_count'],i['last_count'])for x in anchors.values() for i in x]
        print(source,mode,'review',idx['review'],'latitude',row['value'] or 'blank','quality',row['quality'],'UTC',row['utc_us'] or 'blank','PPS intervals',pairs)
        assert row['stream']=='latitude' and idx['review']
        assert bool(meta['gaps'])==('drop' in mode) and (7,8) in pairs
        if fixed or 'drop' not in mode:
            assert all(not c['value'] and not c['utc_us'] for c in withdrawn)
            assert (4,5) not in pairs
        else:
            assert row['value']=='33.2' and row['quality']=='observed' and row['utc_us']
            assert (4,5) in pairs
