"""Match all trials by stimulus identity including deliberate failures."""
import csv,collections,json
from pathlib import Path
def read(f):
 with open(f+'.csv') as h:return list(csv.DictReader(h))
def key(q):return q['suite'],q['line'],q['corner']
old=read('results/fullCorrected')
required={key(q):q['expected']=='True' for q in old}
rows=[]
for label,name in [('E5',old),('candidate',read('review/trial'))]:
 assert len(name)==len(required)==13664 and set(map(key,name))==set(required)
 r=[q for q in name if required[key(q)]]
 negative=sum(q['pass']=='False' for q in name if not required[key(q)])
 rows.append([label,'all','issued',len(r),sum(q['pass']=='False' for q in r),negative,min(min(float(q[k]) for k in ['min_V','pre_min_V'])for q in r)-.0005,max(max(float(q[k])for k in ['max_V','pre_max_V'])for q in r)+.0005,min(float(q['ripple_mV'])for q in r),min(float(q['short_ns'])for q in r)])
env=read('review/envelopes')
assert len(env)==784
for method in ['base','midpoint']:
 for group in ('238','others'):
  for dt in ('1.25','0.3125','0.15625','0.078125'):
   r=[q for q in env if q['integrator']==method and q['dt_ns']==dt and (q['line']=='238')==(group=='238')]
   assert len(r)==(68 if group=='238' else 30)
   rows.append([method,group,dt,len(r),sum(q['passed']=='False' for q in r),'',min(float(q['guarded_low_V'])for q in r),max(float(q['guarded_high_V'])for q in r),min(float(q['ripple_mV'])for q in r),min(float(q['shortest_ns'])for q in r)])
with open('review/solver-summary.csv','w')as h:
 w=csv.writer(h,lineterminator='\n')
 w.writerow('model subset dt_ns cases misses controls_rejected guarded_low_V guarded_high_V ripple_min_mV shortest_ns'.split())
 w.writerows(rows)
with open('review/search-summary.csv','w')as h:
 w=csv.writer(h,lineterminator='\n')
 w.writerow('grid variants stimuli_each total passes_for_all_sampled'.split())
 for file in ['alternatives','tune5','scale','coilScreen','ceramic','available']:
  r=read('review/'+file)
  groups=collections.defaultdict(list)
  for q in r:groups[tuple(list(q.values())[:8])].append(q)
  count=len(set(map(key,r)))
  assert all(len(row)==count and len(set(map(key,row)))==count for row in groups.values()),file
  w.writerow([file,len(groups),count,len(r),sum(all(q['pass']=='True'for q in row)for row in groups.values())])
