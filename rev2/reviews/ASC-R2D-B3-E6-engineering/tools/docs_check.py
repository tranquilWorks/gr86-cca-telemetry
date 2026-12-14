"""Check direct destinations in the actual KiCad PDF and index both assembly faces."""
import csv,json,re,sys,subprocess,xml.etree.ElementTree as ET
from pathlib import Path
P=Path('qualification')
def table(n):
 with open(n+'.csv')as f:return list(csv.DictReader(f))
def extract(p):
 return subprocess.check_output([sys.argv[1] if len(sys.argv)>1 else 'pdftotext','-layout',p,'-']).decode().split('\f')
def seen(t,r):return re.search(r'(?<![0-9A-Za-z_])'+re.escape(r)+r'(?![0-9A-Za-z_])',t) is not None
s='cam/drawings/schematic.pdf'
pdf=Path(s).read_bytes()
targets=re.findall(rb'/GoTo\s*/D\s*\[(\d+) 0 R',pdf)
ids=set(re.findall(rb'(\d+) 0 obj\s*<<\s*/Type /Page\b',pdf))
assert pdf.count(b'/GoTo')==len(targets)==536 and set(targets)<=ids
doc=ET.parse('evidence/native.xml')
sheets={s.get('name'):int(s.get('number'))for s in doc.findall('design/sheet')}
texts=extract(s)
assert len(ids)==len(sheets)==21
parts=[(c.get('ref'),sheets[c.find('sheetpath').get('names')]) for c in doc.findall('components/comp')]
assert len(parts)==411
miss=[(r,n)for r,n in parts if not seen(texts[n-1],r)]
assert not miss,miss
locations=table('qualification/location-index')
labels={r['reference']:r for r in table('evidence/labels')}
assert len(locations)==len(labels)==369
maps=extract('qualification/Service.pdf')
def report():
 for i,q in enumerate(locations):
  r=q['reference'];page=4+i//90
  assert seen(maps[page-1],r),r
  assert labels[r]['side']==('top' if q['side']=='F.Cu' else 'bottom')
  yield r,q['side'],q['population'],q['visible'],q['grid'],page
with open(P/'cross-check.csv','w') as f:
 w=csv.writer(f,lineterminator='\n')
 w.writerow('ref face population visible cell service_page'.split());w.writerows(report())
print(len(ids),'pages,',len(targets),'direct destinations,',len(parts),'refs on assigned sheets,',len(locations),'assembly marks indexed,',sum(q['population']=='factory'and q['visible']=='False'for q in locations),'hidden fitted references')

