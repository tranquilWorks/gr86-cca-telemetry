"""Independent dense reduction, with the same eligibility as the model. Run in power/."""
import csv,json,sys,os,subprocess,tempfile
from pathlib import Path
sys.argv=['parity','..']
os.environ['ISSUED_CASES']='issued'
from regulated import read,conditions,bind
from model import arguments
from fa26 import analyze
import numpy as np
v=bind('../evidence/native.xml','../evidence/BOM.csv')
source=Path('passives.cpp').read_text()
i=source.index('if(wave.is_open()');j=source.index('double current=',i)
source=source[:i]+"""if(which>=0 && wave.is_open()){
            const double row[]={t,out,il,sw,fb,double(on),double(limit_latched),double(which)};
            wave.write((const char*)row,sizeof(row));
        }
        """+source[j:]
i=source.index('wave.open(path)');j=source.index('}',i)
source=source[:i]+'wave.open(path,std::ios::binary);'+source[j:]

out=read('../results/dense.csv') if os.getenv('RESUME') else []
with tempfile.TemporaryDirectory() as td:
 root=Path(td);src=root/'dense.cpp';src.write_text(source)
 subprocess.run(['c++','-O3','-std=c++17',src,'-o',root/'dense'],check=True)
 for trial,values in [('E5',dict(v,C131=v['C131']+v['C136']))]:
  for suite,n in [('timing',205),('main',3534),('main',2977),('uvlo',1721)]:
   for dt in [5,.625]:
    if trial=='layout' and os.getenv('RESUME'):continue
    if trial=='trial2' and os.getenv('RESUME') and (suite=='timing' or suite=='main' and dt==5):continue
    case,env=conditions(read(Path('issued')/(suite+'.csv'))[n-2],'hot');case['dt_ns']=dt
    env['U121_WAVE']=str(root/'data')
    res=subprocess.run([root/'dense',*map(str,arguments(values,case))],env=env,text=True,capture_output=True,check=True)
    a=np.fromfile(root/'data',dtype='float64').reshape((-1,8))
    expected,shortest,onmin,onmax,ripple,premin,premax,cutoffs=map(float,res.stdout.splitlines()[0].split())
    bounds=np.where(np.diff(np.r_[False,a[:,2]>.010,False]))[0].reshape(-1,2)
    splits=np.where(np.diff(a[:,7]))[0]+1
    bounds=[(u,v) for x,y in bounds for z in [[x,*[i for i in splits if x<i<y],y]] for u,v in zip(z,z[1:])]
    phases=set(); saved=False
    total=skipped=failed=0;bad=set()
    for x,y in bounds:
     if y-x<10:skipped+=1;continue
     win=a[x:y]
     t=[float(win[0,0]),float(win[-1,0])]
     s=dict(probe_ids='model',scope='simulation',serial='none',trigger='load',case=suite,pcb_sha256=__import__('hashlib').sha256(Path('../cad/GR86_Rev1.kicad_pcb').read_bytes()).hexdigest(),
      regulated_s=t,settled_ccm_s=t,rail_uncertainty_V=.0005,fb_uncertainty_V=.0005,current_uncertainty_A=.010,edge_uncertainty_s=.5e-9,sw_thresholds_V=[3.,6.])
     # Feed native numeric columns through a lightweight sequence to avoid expanding millions of dicts.
     names='time_s tp122_V inductor_A sw_V fb_V'.split()
     class Samples:
      def __iter__(self):return (dict(zip(names,row)) for row in win[:,:5])
      def __len__(self):return len(win)
     try:analyze(Samples(),s)
     except ValueError as exc:
      if 'Fewer than three' in str(exc):skipped+=1;continue
      if 'guarded limits' not in str(exc):raise
      if suite=='timing' and n==205 and 'frequency' in str(exc) and not saved:
       rises=np.flatnonzero((win[1:,3]>=6.) & (win[:-1,3]<=3.))+1
       if len(rises)>=4 and min(np.diff(win[rises,0]))*1e9<1000:
        file='witness-'+str(dt).replace('.','_')
        settings=dict(s,case='E5 timing 205 hot',cycles=len(rises)-1,dt_ns=dt,min_period_ns=float(min(np.diff(win[rises,0]))*1e9),error=str(exc))
        Path(file+'.json').write_text(json.dumps(settings,indent=2)+'\n')
        np.savetxt(file+'.csv',win[:,:5],delimiter=',',header=','.join(names),comments='',fmt='%.17g')
        saved=True
      failed+=1;phases.add(int(win[0,7]));bad.add(str(exc))
     total+=1
    if suite=='timing':assert saved
    from limits import checks
    rail=a[a[:,7]==0,1]
    assert abs(rail.min()-premin)<1e-8 and abs(rail.max()-premax)<1e-8
    reasons=checks(a[:,1].min(),a[:,1].max(),shortest,onmin,onmax,ripple,dt,.5,.5,.5,expected)
    rail_bad=bool(a[:,1].min()-.0005<4.9 or a[:,1].max()+.0005>5.1)
    if rail_bad:bad.add('rail outside limits over settled windows')
    assert total>0 and (bool(failed) or rail_bad)==bool(reasons),(suite,n,dt,bad,reasons)
    row=dict(trial=trial,suite=suite,line=n,dt_ns=dt,pre_min_V=premin,pre_max_V=premax,ccm_runs=total,short_runs=skipped,periods=int(expected),min_ns=shortest,min_on_ns=onmin,max_on_ns=onmax,min_mV=ripple,
             command_rises=int(sum(np.diff(a[:,5])>0)),limit_entries=int(sum(np.diff(a[:,6])>0)),failed_phases=" ".join(map(str,sorted(phases))),model=' '.join(reasons) or 'pass',analyzer_bad_runs=failed,analyzer=' / '.join(sorted(bad)) or 'pass')
    out.append(row)
    with open('../results/dense.csv','w') as f:
     w=csv.DictWriter(f,row,lineterminator='\n');w.writeheader();w.writerows(out)

