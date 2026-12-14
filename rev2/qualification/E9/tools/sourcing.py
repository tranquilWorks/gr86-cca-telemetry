"""Reprice the actual E9 reference set only against exact historical matches."""
import csv,sys,json,hashlib
from collections import defaultdict
from pathlib import Path
from decimal import Decimal
q=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(q))
from procurement import catalog,prior,estimate
home=q/'E9'
parts=json.load(open(home/'parts.json'))
groups=defaultdict(list)
for row in csv.DictReader(open(home/'assembly/BOM.csv')):
 groups[row['LCSC Part #'],row['MPN']].extend(row['Designator'].split(','))
groups['','PA1616D'].append('U401')
assert len({r for refs in groups.values() for r in refs})==367
total=[Decimal(0),Decimal(0)];priced=0;low=0
with (home/'assembly/sourcing.csv').open('w') as f:
 w=csv.writer(f)
 w.writerow('review_date refs manufacturer MPN code net25 net50 route lifecycle MOQ lead_days alternate allocation historical_date historical_stock historical_feeder25 historical_tiers_USD historical_buy25 historical_USD25 historical_buy50 historical_USD50 source blocker'.split())
 for key,refs in sorted(groups.items()):
  code,mpn=key
  data=catalog.get(key);p=prior.get(key);qty=25*len(refs)
  a=['']*9
  if data and p:
   extra=int(p['lot_25_allowance_qty'])-25*int(p['per_board'])
   one,n=estimate(qty+extra,data['price_tiers_usd'])
   two,m=estimate(2*(qty+extra),data['price_tiers_usd'])
   if one and two:
    total[0]+=one;total[1]+=min(2*one,two);priced+=1
    a=[data['retrieved_utc'],data['overseas_stock'],extra,json.dumps(data['price_tiers_usd']),n,one,m,two,data['url']]
    low+=int(int(a[1] or 0)<m)
  manufacturer=' / '.join(sorted({parts[r]['Manufacturer'] or 'verify' for r in refs}))
  w.writerow(['2026-12-14',' '.join(sorted(refs)),manufacturer,mpn,code,qty,2*qty,'owner' if 'U401' in refs else 'JLC quote' if code else 'global source or consign','unverified','unknown','unknown','none qualified','unconfirmed',*a,'confirm stock, MOQ, feeder, lifecycle and delivered price' if code else 'verify exact source and assembly route'])
print(len(groups),priced,low,sum(not k[0] for k in groups),total)
with (home/'assembly/budget.csv').open('w') as f:
 w=csv.writer(f);w.writerow(['starts','sales','retail','margin','reserve','historical_subset_per_start','remaining_per_start'])
 for count,cost in zip([25,50],total):
  for price in [100,125,150]:
   w.writerow([count,24*count//25,price,'30%',5,cost/count,(count*24//25*(price*Decimal('.70')-5)-cost)/count])
