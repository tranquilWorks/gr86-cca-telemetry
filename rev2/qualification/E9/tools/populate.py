import csv,json,sys
from pathlib import Path
from collections import defaultdict
import pcbnew as p
home=Path(__file__).resolve().parents[1]; q=home.parent
sys.path.insert(0,str(q))
from build_e8 import geometry,NAME
base=q.parent/'reviews/ASC-R2D-B3-E6-engineering'
read=lambda f:list(csv.DictReader(open(base/f)))
def write(file,cols,rows):
 with (home/'assembly'/file).open('w') as f:
  w=csv.writer(f,lineterminator='\n');w.writerow(cols);w.writerows(rows)
delta=json.load(open(home/'delta.json'));d=json.load(open(home/'parts.json'))
pcb=p.LoadBoard(str(home/'cad'/NAME))
b=read('evidence/BOM.csv')
factory={r for a in b for r in a['Designator'].split(',')}
assert len(factory)==321
for r in delta['fitted']+delta['new']:
 a=d[r];assert r not in factory and not a['dnp'] and a['MPN'] and a['Manufacturer']
 factory.add(r); b.append(dict(zip(b[0],[a['Value'],r,a['Footprint'],a['LCSC'],a['MPN'],a['Manufacturer']])))
assert len(factory)==366
for ref in ('R1401','R1403'):
 row,=[a for a in b if ref in a['Designator'].split(',')]
 others=[r for r in row['Designator'].split(',') if r!=ref]
 if others:
  row['Designator']=','.join(others)
  row=dict(row,Designator=ref);b.append(row)
 row['Footprint']=d[ref]['Footprint']
write('BOM.csv',b[0],[a.values() for a in b])
manual={r['Designator'] for r in read('forms/manual.csv')}|{'C407','J705'}
assert len(manual)==10
cpl=[];pos=[];conn={};catalog={}
for a in b:
 for r in a['Designator'].split(','):catalog[r]=a
for r in sorted(factory|{'U401','R306','SJ301'}):
 f=pcb.FindFootprintByReference(r); x,y=f.GetPosition();x=x/1e6;y=-y/1e6;side='Top' if f.GetLayer()==0 else 'Bottom';rot=f.GetOrientationDegrees()
 conn[r]={a.GetNumber():a.GetNetname() for a in f.Pads() if a.GetNumber()}
 if r not in factory:continue
 a=catalog[r]
 assert f and not f.IsDNP() and f.GetValue()==a['Comment'] and f.GetFPIDAsString()==a['Footprint'],r
 assert d[r].get('MPN')==a['MPN'] or d[r].get('SupplierMPN')==a['MPN'],r
 cpl.append([r,f'{x:.6f}mm',f'{y:.6f}mm',side,f'{rot:.6f}'])
 pos.append([r,f.GetValue(),a['Footprint'].split(':')[1],f'{x:.6f}',f'{y:.6f}',f'{rot:.6f}',side.lower()])
cols=read('evidence/CPL.csv')[0]
for file,rows in [('CPL',cpl),('manual',[r for r in cpl if r[0] in manual]),('SMT',[r for r in cpl if r[0] not in manual])]:write(file+'.csv',cols,rows)
write('placements.csv',read('evidence/placements.csv')[0],pos)
assert pcb.FindFootprintByReference('R306').IsDNP() and 'SJ301' not in factory
assert conn['R301']=={'1':'CAN_TX_MCU','2':'CAN_TXD'} and conn['U301']['1']==conn['R303']['2']=='CAN_TXD'
assert 'CAN_TX_MCU' in conn['U201'].values() and conn['R307']['2']=='CAN1_STB'
assert conn['R123']['2']=='5V_SOURCE' and conn['U401']['4']==conn['C406']['1']==conn['R412']['2']=='/GPS/VBACKUP'
assert conn['C407']['1']==conn['R412']['1']=='/GPS/GPS_STORE'
assert conn['J705']['1']=='DISPLAY_VIN_PROTECTED' and conn['R1111']=={'1':'RS485_A','2':'RS485_B'}
(home/'checks/pins.json').write_text(json.dumps(conn,indent=1))
print(len(b),'BOM rows',len(pos),'positions',len(manual),'manual')
for revision,name in [('E8','original'),('E9','geometry')]:
 (Path(sys.argv[1])/(name+'.json')).write_text(json.dumps(geometry(q/revision/'cad'/NAME)))
import xml.etree.ElementTree as ET
pins={(a.attrib['ref'],a.attrib['pin']):n.attrib['name']
      for n in ET.parse(home/'checks/native.xml').findall('./nets/net') for a in n.findall('node')}
assert len(pins)==1145
for r,k,n in [('U153','7','GND'),('U153','5','GND'),('U153','11','GND'),('U153','8','+3V3'),('U152','7','3V3_ENABLE')]:
 assert pins[r,k]==n and conn[r][k]==n
