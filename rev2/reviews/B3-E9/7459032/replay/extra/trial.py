"""Optional 3,072-case study. Run from E919 with a new external output directory as the only argument."""
import sys,subprocess,tempfile,csv
from pathlib import Path
sys.path.insert(0,str(Path("auxiliary").resolve()))
from experiment import trial,margins
from frequency import linearize
from itertools import product
def run(items):
 data=[]; params=[]
 for i,args in enumerate(items):
  info,line=trial('G%04d'%i,**args)
  data.append(info); params.append(line)
 with tempfile.TemporaryDirectory() as td:
  td=Path(td)
  subprocess.run(["g++","-std=c++17","-ffp-contract=off","-O3","auxiliary/pcmc.cpp","-o",td/"sim"],check=True)
  (td/"stim").write_text('\n'.join(params)+'\n')
  subprocess.run([td/'sim',td/'stim',td/'out',td/'sample'],check=True)
  for info,res in zip(data,csv.DictReader((td/'out').open()),strict=True):
   assert info['id']==res['id']
   info.update({k:float(v) for k,v in res.items() if k!='id'})
   info.update(margins(info))
 return data
if __name__=="__main__":
 if len(sys.argv)!=2:
  raise SystemExit("Pass a new, external directory for the CSV outputs.")
 dest=Path(sys.argv[1]).resolve()
 if dest.is_relative_to(Path.cwd().resolve().parents[2]):
  raise SystemExit("Select storage outside the Git worktree.")
 dest.mkdir(parents=True,exist_ok=False)
 for cff in (330.,270.,220.):
  items=[dict(L=L,vin=vin,esr=esr,esl=esl,temperature=t,cff=cff*m,card=card,kind='simultaneous',pulses=1,hold=1000.,phase=phase,level=l,freq=360.,link=link) for L,vin,(esr,esl),m,card,phase,l,t,link in product((4.352,8.16),(4.55,5.10),[(.001,.00025),(.01,.002),(.001,.002),(.01,.00025)],(.98,1.02),(8.,12.),(.05,.50),(-1,1),(-40,125),(.092,.108))]
  rows=run(items)
  with open(dest/('tested'+str(cff)+'.csv'),'w') as f:
   w=csv.DictWriter(f,rows[0].keys(),lineterminator='\n'); w.writeheader();w.writerows(rows)
  for card in (8.,12.):
   subrows=[r for r in rows if r["SD_uF"]==card]
   print("TOTAL",cff,card,len(subrows),sum(not r['rail_screen'] for r in subrows),flush=True)
   for a in ['lower_guard_mV','upper_guard_mV']:
    r=min(subrows,key=lambda r:r[a])
    print(a,r['id'],items[int(r['id'][1:])],r[a],flush=True)
