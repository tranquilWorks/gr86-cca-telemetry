"""Join the previous and replacement results on issued stimulus and switch corner."""
import csv,collections
from pathlib import Path
def read(name):
 with open(name+'.csv') as f:return list(csv.DictReader(f))
def table(p):
 a=read(p);d={(x['suite'],x['line'],x['corner']):x for x in a}
 assert len(a)==len(d)==13664
 return d
def compare():
 a,b,c,d,e=map(table,('history/E5','history/proposal','history/offset-full','history/offset-low','results/fullE6'))
 assert a.keys()==b.keys()==c.keys()==d.keys()==e.keys()
 for k,r in e.items():
  assert all(d[k][m]==r[m] for m in d[k].keys()&r.keys()),k
  assert r['expected']==a[k]['expected']==r['pass']
  if r['expected']=='False':continue
  yield [*k,*[t[k]['pass'] for t in (a,b,c,d,e)],a[k]['reason'] or ('primary conditions' if a[k]['pass']=='False' else ''),r['pre_starts'],r['short_ns'],r['ripple_mV'],r['lower_mV'],r['upper_mV']]
def phase():
 for name in ('shift-low','extended','refined'):
  data=read('review/'+name)
  for method,dt in sorted(set((r['integrator'],float(r['dt_ns']))for r in data)):
   z=[r for r in data if r['integrator']==method and float(r['dt_ns'])==dt]
   for label,rows in [('all',z),('238',[r for r in z if r['suite']=='timing'and r['line']=='238'])]:
    v=lambda k:[float(i[k])for i in rows]
    yield [name,method,dt,label,len(rows),sum(i['passed']!='True'for i in rows),min(v('guarded_low_V')),max(v('guarded_high_V')),min(v('ripple_mV')),min(v('shortest_ns'))]
def run(check):
 data=list(compare())
 assert [sum(r[i]=='False'for r in data) for i in range(3,8)]==[4734,972,512,0,0]
 for path,head,rows in [('case-comparison','suite line corner E5 first_trial second_trial prototype E6 E5_guard_fail E6_pre_starts E6_min_period_ns E6_min_ripple_mV E6_lower_mV E6_upper_mV',data),('solver-summary','study integrator dt_ns subset cases misses guarded_min_V guarded_max_V ripple_mV short_ns',list(phase()))]:
  if check:
   assert [dict(zip(head.split(),map(str,q))) for q in rows]==read('review/'+path)
  else:
   with open('review/'+path+'.csv','w') as f:
    w=csv.writer(f,lineterminator='\n');w.writerow(head.split());w.writerows(rows)
if __name__=='__main__':run(False)
