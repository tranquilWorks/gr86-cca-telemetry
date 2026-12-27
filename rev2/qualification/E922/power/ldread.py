from pathlib import Path
import sys,csv
def rows(p):
 a=[{k:float(y)for k,y in r.items()} for r in csv.DictReader(open(p))]
 for x in a:
  x['error']=max(abs(x[k]-x['set'])for k in ('source_low','source_high'))
  x['variation']=max(abs(x[k]-x['set'])for k in ('steady_low','steady_high'))
  x['recovery']=max(abs(x['recover']),abs(x['plateau']))
 for latency in sorted(set(t['delay_us']for t in a)):
  b=[x for x in a if x['delay_us']==latency]
  s=[x for x in b if x['event'] not in (3,4)]
  r=dict(dt_us=b[0]['dt_us'],delay_us=latency,n=len(b))
  for k in 'il_min il_max source_low source_high esp_low esp_high in_low in_high aux_low aux_high card_low card_high sd_min_A sd_max_A steady_low steady_high error variation recovery'.split():
   fn=min if 'min'in k or 'low'in k else max
   r[k]=fn(x[k]for x in (s if k.startswith(('card','sd_')) else b))
  yield r
out=None
for p in sys.argv[1:]:
 for r in rows(p):
  if not out:
   out=csv.DictWriter(sys.stdout,r,lineterminator='\n');out.writeheader()
  out.writerow({k:round(y,7)for k,y in r.items()})
