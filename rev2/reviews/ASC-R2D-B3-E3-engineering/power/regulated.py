"""Replay exact native LM5164 population, keeping both component and inherited pulse limits visible."""
import sys,csv,os
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
root=Path(sys.argv[1]);sys.path.insert(0,str(root/'driver'))
from model import E2,read,bind,simulate
def conditions(row,corner):
    row=dict(row)
    slow= float(row['soft_start_ms'])
    row['soft_start_ms']=1.75 if slow<3 else 4.75 if slow>3.5 else 3.
    for k,limits in {'en_rise':(1.45,1.55),'en_fall':(1.35,1.44)}.items():
        if k in row and row[k]: row[k]=max(limits[0],min(limits[1],float(row[k])))
    if row.get('en_top'):row['en_top']=100000*(1+(.004125 if float(row['en_top'])>100000 else -.004125))
    if row.get('en_bottom'):row['en_bottom']=27400*(1+(.004125 if float(row['en_bottom'])>27400 else -.004125))
    row['switch_ohm']={'room':.725,'hot':1.20,'fast':.45}[corner]
    ls,pk,val={'room':(.33,1.50,1.20),'hot':(.60,1.25,.95),'fast':(.20,1.75,1.40)}[corner]
    return row,os.environ|dict(LS_R=str(ls),I_PEAK=str(pk),I_VALLEY=str(val))
if __name__=='__main__':
    exe=sys.argv[2];out=Path(sys.argv[3]);v=bind(root/'evidence/native.xml',root/'evidence/BOM.csv')
    def run(job):
        s,i,row,corner=job;row,env=conditions(row,corner);rec=simulate(exe,v,row,env=env)
        return dict(suite=s,line=i,corner=corner,bank_start=row['bank_start'],expected_pass=row['bank_start']!='hard_connected',LM5013_legacy_ton_le_1000=rec['regulated_ton_max_ns']<=1000,**rec)
    jobs=[(s,i,r,k) for s in ('timing','uvlo','main') for i,r in enumerate(read(E2/(s+'.csv')),2) for k in ('hot','fast')]
    with ThreadPoolExecutor(10) as pool,out.open('w') as f:
        for i,r in enumerate(pool.map(run,jobs)):
            if i==0:w=csv.DictWriter(f,r,lineterminator='\n');w.writeheader()
            w.writerow(r)
            if i%64==0:f.flush()
