import csv,hashlib,json,pathlib,re,collections
from pathlib import Path
def read(p):return list(csv.DictReader(open(p)))
def ass(k):return read('assembly/'+k+'.csv')
parts=json.load(open('parts.json'))
bom={ref:r for r in ass('BOM') for ref in r['Designator'].split(',')}
assert len(bom)==sum(len(x['Designator'].split(',')) for x in ass('BOM'))
for k in ['SMT','manual']:
 print(k, len(ass(k)),collections.Counter(parts[r['Designator']].get('Assembly') for r in ass(k)))
for r in ass('manual'):
 ref=r['Designator']; print(ref,parts[ref]['MPN'],parts[ref]['Assembly'])
def check(expected,actual):
 d={ref:(expected[ref],actual[ref]) for ref in expected if ref in actual and expected[ref]!=actual[ref]}
 assert not d and expected.keys()==actual.keys(), (d,expected.keys()^actual.keys())
for k,f in [('Footprint','Footprint'),('MPN','MPN'),('Manufacturer','Manufacturer'),('LCSC Part #','LCSC')]:
 print('checking',k)
 check({r:x[k] for r,x in bom.items()},{r:parts[r].get(f,'') for r in bom})
sources=ass('sourcing')
check({ref:(r['MPN'],r['code']) for r in sources if r['route']!='owner' for ref in r['refs'].split()},{ref:(r['MPN'],r['LCSC Part #']) for ref,r in bom.items()})
for label,n in [('A',25),('B',25),('pool',50)]:
 r=read(f'checks/46c/lot-{label}.csv')
 print('schedule',label,len(r),'qty',sum(int(x['required']) for x in r if x['refs']!='LOT'),'quotes',sum(bool(x['issuer']) for x in r))
 diff=[]
 for i,row in enumerate(read(f'bench/procurement/RFQ-{n}.csv')):
  for key,x in row.items():
   if r[i][key]!=x:diff.append((key,x,r[i][key]))
 assert not diff,diff[:5]
 for x in r:
  if x['refs']=='LOT':continue
  assert len(x['refs'].split())*n==int(x['required'])
  for ref in x['refs'].split():
   if ref=='U401':continue
   assert bom[ref]['MPN']==x['mpn'] and bom[ref]['LCSC Part #']==x['lcsc']
rfq=Path('bench/procurement/RFQ.md').read_text()
for fname in ('cad/GR86_Rev1.kicad_pcb','checks/plots-HOLD.zip'):assert hashlib.sha256(Path(fname).read_bytes()).hexdigest() in rfq
for fname in re.findall(r'\]\(([^#)]+)',rfq):assert (Path('bench/procurement')/fname).is_file(),fname
print('missing codes',sum(not r['code'] and r['route']!='owner' for r in sources))
print('historical short',[(r['refs'],r['historical_stock'],r['historical_buy25'],r['historical_buy50']) for r in sources if r['historical_stock'] and int(r['historical_stock'])<int(r['historical_buy50'])])
print('coded unpriced',[(r['refs'],r['MPN']) for r in sources if r['code'] and not r['historical_stock']])
print('qty no priced',sum(not r['historical_USD25'] for r in sources))
