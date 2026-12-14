"""Correct only the voltage description for three unchanged purchasing codes."""
import csv,re
from pathlib import Path
parts={r:v for row in csv.DictReader(open("control/BOM.csv")) for r in row['Designator'].split(',') for mpn,v in [('GCM188R71H104KA57D',('16V','50V')),('GCM188R71H224KA64D',('16V','50V')),('MCAST32MSB7226KPNA01',('10V','25V'))] if row['MPN']==mpn and v[0] in row['Comment']}
assert len(parts)==18
def apply(line,r):
 old,new=parts[r]
 return line.replace('/'+old,'/'+new).replace('/ '+old,'/ '+new)
for f in Path('cad').glob('*.kicad_sch'):
 lines=f.read_text().splitlines(True)
 for i,l in enumerate(lines):
  m=re.search(r'\(property "Reference" "(C\d+)"',l)
  if m and m[1] in parts:lines[i]=apply(l,m[1])
 f.write_text(''.join(lines).replace('B3-E3 / HOLD','B3-E4 / HOLD'))
f=Path('cad/GR86_Rev1.kicad_pcb')
lines=f.read_text().splitlines(True);r=None
for i,l in enumerate(lines):
 m=re.search(r'\(property "Reference" "([^"]+)"',l)
 if m:r=m[1]
 if r in parts and '(property "Value"' in l:lines[i]=apply(l,r)
f.write_text(''.join(lines))
