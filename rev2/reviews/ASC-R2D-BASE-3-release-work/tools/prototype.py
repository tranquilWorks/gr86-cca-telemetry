"""Build a schematic-only gate-feedback prototype. Run from the review root."""
import re,uuid,shutil
from pathlib import Path
o=Path('prototype');o.mkdir(exist_ok=True)
for p in Path('cad').glob('*.kicad_sch'):shutil.copy(p,o/p.name)
for file in ['GR86_Rev1.kicad_pro','BASE3.kicad_wks']:shutil.copy('cad/'+file,o/file)
for file in ['sym-lib-table','fp-lib-table']:shutil.copy('cad/'+file,o/file)
shutil.copytree('cad/libraries',o/'libraries',dirs_exist_ok=True)
p=o/'Input_Protection.kicad_sch';lines=p.read_text().splitlines()
def find(s):
 a=[l for l in lines if s in l];assert len(a)==1,s
 return a[0]
def uid(s):return str(uuid.uuid5(uuid.NAMESPACE_URL,'gr86-proto/'+s))
def dup(s,key,dx=0,dy=0):
 s=re.sub(r'uuid "([\da-f-]+)"',lambda m:'uuid "'+uid(key+m[1])+'"',s)
 return re.sub(r'\(at ([\d.]+) ([\d.]+) ',lambda m:f'(at {round(float(m[1])+dx,5)} {round(float(m[2])+dy,5)} ',s)
def resistor(ref,src,value,x,y):
 s=find('property "Reference" "'+src+'"')
 a,b=map(float,re.search(r'\(at ([\d.]+) ([\d.]+) ',s).groups())
 q=dup(s,ref,x-a,y-b) if ref!=src else s
 q=q.replace('"'+src+'"','"'+ref+'"')
 for k,v in {'Value':value,'Drawing':value,'LCSC':'','MPN':'','SupplierMPN':'','Datasheet':'','Manufacturer':'','Qualification':'Prototype only. Pending qualification.','ProcurementURL':'','Assembly':'ENGINEERING_HOLD','ProcurementRoute':'UNQUOTED','Description':'P01 scaled feedback prototype'}.items():
  q=re.sub(r'("'+k+r'" )"[^"]*"',lambda m:m[1]+'"'+v+'"',q)
 return q
def wire(x,y,end):
 return f'(wire (pts (xy {x} {y}) (xy {x} {end})) (stroke (width 0.23) (type default)) (uuid "{uid(str((x,y,end)))}"))'
def label(n,x,y):
 q=find('(global_label "'+n+'"');a,b=map(float,re.search(r'\(at ([\d.]+) ([\d.]+) ',q).groups())
 return dup(q,n,x-a,y-b)
add=[resistor('R114','R102','576k /0.1%',38.1,187.96),resistor('R115','R102','20M /1%',96.52,177.8),resistor('R116','R102','20M /1%',96.52,198.12),
 label('REV_BLOCKED_12V',38.1,170.18),wire(38.1,170.18,182.88),wire(38.1,193.04,205.74),label('INPUT_OV',38.1,205.74),
 label('INPUT_GATE_DRIVE',96.52,162.56),wire(96.52,162.56,172.72),wire(96.52,182.88,193.04),wire(96.52,203.2,213.36),label('INPUT_UV',96.52,213.36),
 wire(167.64,213.36,217.17),dup(find('Rail_GND") (at 167.64 251.46'),'R103G',dy=-34.29).replace('#PWR03002','#PWR03999')]
s='\n'.join(lines)
for ref,v,y in [('R102','3.32M /0.1%',167.64),('R103','169k /0.1%',208.28)]:
 s=s.replace(find('property "Reference" "'+ref+'"'),resistor(ref,ref,v,167.64,y))
s=s.replace(find('(xy 167.64 213.36) (xy 167.64 226.06)'),'\n'.join(add)).replace(find('(junction (at 167.64 226.06)'), '')
s=s.replace('R102, R103 and R104 form one threshold ladder.','R102 and R103 set UV. R114 and R104 set OV.').replace('Use the ladder input for threshold measurements.','R115 and R116 feed the gate state back to UV.').replace('Vehicle input protection and ignition control','P01    /    Gate feedback prototype    /    DO NOT BUILD').replace('the model can cycle. Check U123 and U121 together.','check both approach directions and the new trip band.').replace('BASE-3 / E1','P01 / HOLD')
p.write_text(s+'\n')

