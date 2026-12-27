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
  for k in 'il_min il_max source_low source_high esp_low esp_high in_low in_high aux_low aux_high card_low card_high sd_min_A sd_max_A feed_A steady_low steady_high error variation recovery skew_lo skew_hi pins_lo pins_hi'.split():
   fn=min if 'min'in k or 'low'in k or k.endswith('_lo') else max
   r[k]=fn(x[k]for x in (s if k.startswith(('card','sd_')) else b))
  for event,tag in [(11,'old206'),(12,'dbv135')]:
   v=[x for x in s if x['event']==event]
   r[tag+'_A']=max(x['sd_max_A'] for x in v)
   r[tag+'_mV']=max(x['contact_ohm']*x['sd_max_A']*1000 for x in v)
  r['path_mV']=max(x['contact_ohm']*x['sd_max_A']*1000 for x in s if x['event']!=11)
  r['service_mV']=1000*max(x['pins_hi'] for x in s if x['event']!=11)
  r['stress_mV']=1000*max(x['pins_hi'] for x in s if x['event']==11)
  r['service_lo']=min(x['card_low'] for x in s if x['event']!=11)
  r['service_skew_mV']=1000*max(x['skew_hi'] for x in s if x['event']!=11)
  yield r
out=None
for p in sys.argv[1:]:
 for r in rows(p):
  if not out:
   out=csv.DictWriter(sys.stdout,r,lineterminator='\n');out.writeheader()
  out.writerow({k:round(y,7)for k,y in r.items()})
