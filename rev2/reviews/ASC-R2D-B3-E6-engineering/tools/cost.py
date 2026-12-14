"""Usage: python3 tools/cost.py returned-material.csv 25 other_lot_USD good_units"""
from decimal import Decimal
from pathlib import Path
import csv,sys
def estimate(rows,lot,other,good):
 if lot not in (1,5,25,50) or not 0<good<=lot or not other.is_finite() or other<0:raise ValueError('lot inputs')
 def index(data):
  a={(r['manufacturer'],r['mpn']):r for r in data}
  if len(a)!=len(data):raise ValueError('duplicate MPN')
  return a
 with open('forms/material.csv') as f:ref=index(list(csv.DictReader(f)))
 d=index(rows)
 if ref.keys()!=d.keys():raise ValueError('material list mismatch')
 cost=other
 for key,base in ref.items():
  row=d[key]
  if row['confirmed_mpn']!=base['mpn'] or row['pcb']!=base['pcb'] or not row['supplier']:raise ValueError('missing exact supplier quote '+base['mpn'])
  loss,moq,allocated=[int(row[k]) for k in ('feeder_loss','MOQ','allocated')]
  qty=max(moq,int(base['net_'+str(lot)])+loss)
  price=Decimal(row['unit_USD'])
  if loss<0 or moq<1 or allocated<qty or not price.is_finite() or price<=0:raise ValueError('incomplete allocation or price '+base['mpn'])
  cost+=qty*price
 return cost/good
if __name__=='__main__':
 cost=estimate(list(csv.DictReader(open(sys.argv[1]))),int(sys.argv[2]),Decimal(sys.argv[3]),int(sys.argv[4]))
 print(f'USD per good unit {cost:.2f}, remaining at $100 {100-cost:.2f}, at $150 {150-cost:.2f}. Estimate only.')

