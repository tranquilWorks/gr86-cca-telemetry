import csv,sys,collections
def stats(f):
 d=collections.defaultdict(list)
 for x in csv.DictReader(open('results/'+f+'.csv')):
  if x['expected']=='True':d[tuple(x[k] for k in list(x)[:9])].append(x)
 for g in sorted({k[5] for k in d}):
  rows=[]
  for k,a in d.items():
   if k[5]!=g:continue
   bad=collections.Counter(x['reason'] or 'legacy' for x in a if x['pass']!='True')
   v=[round(min(float(x[w]) for x in a),4) for w in ['lower_mV','upper_mV','short_ns','ripple_mV']]
   rows.append(((sum(bad.values()),-min(v[:2])),','.join(k),len(a),v,dict(bad)))
  print('count',len(rows),'ok',sum(r[0][0]==0 for r in rows))
  for r in sorted(rows)[:6]:print(*r[1:])
for f in sys.argv[1:]:stats(f)

