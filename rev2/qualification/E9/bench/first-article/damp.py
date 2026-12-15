"""Replay the unchanged E9 coupled-line circuit with additional source resistance."""
from pathlib import Path
import csv,shutil,tempfile,subprocess,sys
p=Path(__file__).resolve().parent
base=p.parents[1]
with tempfile.TemporaryDirectory() as d:
    w=Path(d)
    (w/'results').mkdir()
    for name in ['parallel','modes','runs']:
        shutil.copy(base/'checks'/(name+'.csv'),(w/'results' if name=='runs' else w))
    code=(base.parent/'transients.py').read_text().replace('E8','E9').replace('E7','E8')
    code=code.replace(".1505 if ver=='E8' else .3505",".3505")
    assert '(15,30,45,60)' in code
    code=code.replace('(15,30,45,60)','tuple(r+d for d in (0,22,33,47) for r in (15,30,45,60))')
    code=code.replace("cases+=list(itertools.product(('E8','E9')","# cases+=list(itertools.product(('E8','E9')")
    (w/'run.py').write_text(code)
    subprocess.run([__import__('os').getenv('CAM',sys.executable),str(w/'run.py'),d],check=True)
    rows=list(csv.DictReader((w/'steps.csv').open()))
    before=[x for x in csv.DictReader((base/'checks/steps.csv').open()) if x['target']=='SPI']
    assert len(rows)==576 and len(before)==144 and before==rows[:144]
    with (p/'damping.csv').open('w',newline='') as f:
        out=csv.DictWriter(f,fieldnames=['series_ohm','driver_ohm',*rows[0]])
        out.writeheader()
        for i,r in enumerate((0,22,33,47)):
            subset=rows[144*i:144*(i+1)]
            for x in subset:out.writerow(dict(x,series_ohm=r,driver_ohm=int(x['source_ohm'])-r))
            print(r,'ohm worst peak, coupled V, 5% settling ns, midpoint crossings',
                  *(max(float(x[k]) for x in subset) for k in ('peak_V','victim_peak_V','settled_5pct_ns','mid_crossings')))
