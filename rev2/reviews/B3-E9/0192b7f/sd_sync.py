"""Run from current E9 with Python 3.11+ and host tools. No writes to source."""
from pathlib import Path
import tempfile,shutil,subprocess,sys,os
e=Path.cwd()
with tempfile.TemporaryDirectory() as d:
    target=Path(d)/'rev2/qualification/E9'
    shutil.copytree(e,target)
    shutil.copyfile(e.parent/'procurement.py',target.parent/'procurement.py')
    shutil.copytree(e.parents[1]/'ASC-R2C',target.parents[1]/'ASC-R2C')
    path=target/'bench/first-article/test.py'
    src,mark,_=path.read_text().partition("    if '--challenge' in sys.argv:")
    assert mark
    path.write_text(src+"""
    events=trial.doc('attempts')
    for case,t in [('normal',4077000),('40 ms following mount',3109000),('25 ms following mount',3094000)]:
        attempt=events['B'][0]
        assert attempt['mount']==3069000
        attempt['sync']=t
        rows=trial.rows('reset_and_bulk')
        for row in rows:
            if row['cycle']=='B':
                row['recording_ready']=int(int(row['t_us'])>=t)
        trial('Restored sync '+case, changes={'attempts':events, 'reset_and_bulk':rows},
              sd_s=max(1.87302,(t-1999000+20)/1e6))
    for delay in (25,1008):
        rows=list(csv.DictReader(trace(bw=4184,lag=delay-15)))
        attempt.update(mount=6169000,write=6184000,sync=6169000+1000*delay)
        for row in rows:
            if row['cycle']=='B':
                row['card_ready']=int(int(row['t_us'])>=6169000)
        trial('Late mount, sync after '+str(delay)+' ms','late recording' if delay>=1008 else '',
              changes={'attempts':events,'reset_and_bulk':rows},sd_s=(4170020+1000*delay)/1e6 if delay==25 else 5)
""")
    subprocess.run([sys.executable,path],cwd=target,check=True,env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1'))
