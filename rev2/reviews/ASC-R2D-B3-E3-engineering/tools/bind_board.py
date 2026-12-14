"""Generate the factory BOM and CPL from the opened native source and an independent board export."""
from xml.etree import ElementTree as ET
from pathlib import Path
import json,sys,csv,collections
d=Path(sys.argv[1]);doc=ET.parse(d/'native.xml')
refpos={r['Ref']:r for r in csv.DictReader((d/'placements.csv').open())}
group=collections.defaultdict(list);cpl=[];owner=[]
for c in doc.findall('components/comp'):
 r=c.get('ref');p={x.get('name') for x in c.findall('property')};f={x.get('name'):(x.text or '') for x in c.findall('fields/field')}
 if p&{'dnp','exclude_from_bom'}:continue
 if f['Assembly']=='OWNER':owner.append(r);continue
 assert f['MPN']==f['SupplierMPN'] or (r in {'F1','J701','J702','J703','J704','J706'} and f['MPN']=='0'+f['SupplierMPN']);v=c.findtext('value');foot=c.findtext('footprint');slot=refpos[r]
 assert v==slot['Val'] and foot.split(':')[-1]==slot['Package']
 group[v,foot,f.get('LCSC',''),f['SupplierMPN'],f['Manufacturer']].append(r)
 cpl.append(dict(Designator=r,**{'Mid X':slot['PosX']+'mm','Mid Y':slot['PosY']+'mm','Layer':slot['Side'].capitalize(),'Rotation':slot['Rot']}))
def write(name,rs):
 with (d/name).open('w') as f:w=csv.DictWriter(f,rs[0],lineterminator='\n');w.writeheader();w.writerows(rs)
assert set(refpos)=={r for rs in group.values() for r in rs} and len(refpos)==320 and owner==['U401']
write('BOM.csv',[{'Comment':v,'Designator':','.join(sorted(rs)),'Footprint':foot,'LCSC Part #':code,'MPN':mpn,'Manufacturer':m} for (v,foot,code,mpn,m),rs in sorted(group.items())])
write('CPL.csv',sorted(cpl,key=lambda x:x['Designator']))
