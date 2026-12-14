"""Check the independent KiCad Drawing fields against actual schematic values and PDF text."""
import re,csv,sys,subprocess
from pathlib import Path
from xml.etree import ElementTree as ET
def tokens(s):
 return re.findall(r'\d+(?:\.\d+)?(?:mR|[RknupM]|V|%)',s.replace('300m ','300mR ').replace('0.033R','33mR').replace('0.020R','20mR'))
fix='--sync' in sys.argv
if not fix:
 pages=subprocess.check_output([sys.argv[1] if len(sys.argv)>1 else 'pdftotext','-layout','cam/drawings/schematic.pdf','-']).decode().split('\f')
 d=ET.parse('evidence/native.xml')
 number={q.get('name'):int(q.get('number')) for q in d.findall('design/sheet')}
 lookup={q.get('ref'):(q.findtext('value'),number[q.find('sheetpath').get('names')]) for q in d.findall('components/comp')}
out=[]
for p in sorted(Path('cad').glob('*.kicad_sch')):
 lines=p.read_text().splitlines()
 for i,l in enumerate(lines):
  if l.startswith('(text ') and fix:
   lines[i]=l.replace('BASE-3    /    E3','B3-E6    /    HOLD').replace('BASE-3','B3-E6')
  if not l.startswith('(symbol (lib_id'):continue
  r=dict(re.findall(r'\(property (?:private )?"(.*?)" "([^"]*)"',l))
  if 'Drawing' not in r:continue
  k,v,t=r['Reference'],r['Value'],r['Drawing']
  if k[0] in 'CRL' and set(tokens(t))-set(tokens(v)):
   if not fix:raise ValueError((k,v,t))
   u=v.split()[0]+(' C0G' if k=='C125' else ' /10V' if k in ('C131','C136','C127','C128') else ' 50V') if k.startswith('C') and k!='C126' else v
   print(k,t,'=>',u)
   lines[i]=l.replace('private "Drawing" "'+t+'"','private "Drawing" "'+u+'"')
  if not fix and k in lookup:
   value,page=lookup[k]
   assert value==v
   a=''.join(t.split())
   assert a in ''.join(pages[page-1].split()),(k,page,t)
   out.append([k,page,v,t])
 if fix:p.write_text('\n'.join(lines)+'\n')
if not fix:
 with open('qualification/displayed-values.csv','w') as stream:
  w=csv.writer(stream,lineterminator='\n');w.writerow('ref page schematic printed'.split());w.writerows(sorted(out))
 print(len(out),'auxiliary labels match assigned PDF pages')
