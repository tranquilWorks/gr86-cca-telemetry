import sys,csv,subprocess,struct,tempfile
from pathlib import Path
from xml.etree import ElementTree as XML
from itertools import combinations
pdftotext=sys.argv[1] if len(sys.argv)>1 else 'pdftotext'
pdftoppm=sys.argv[2:] if len(sys.argv)>2 else ['pdftoppm']
file='results/Service-insert.pdf'
root=XML.fromstring(subprocess.check_output([pdftotext,'-bbox',file,'-']))
pages=root.findall('.//{*}page')
assert len(pages)==3
with tempfile.TemporaryDirectory() as folder,open('results/print.csv','w')as h:
 dst=Path(folder)/'page'
 subprocess.run([*pdftoppm,'-r','300','-png',file,str(dst)],check=True)
 w=csv.writer(h,lineterminator='\n');w.writerow('page width_px height_px words minimum_word_box_height_pt conflicts'.split())
 for j,p in enumerate(pages,1):
  with open(str(dst)+'-'+str(j)+'.png','rb')as f:x,y=struct.unpack('>II',f.read(24)[16:])
  assert (x,y)==(2480,3509)
  boxes=[tuple(float(i.get(k)) for k in ('xMin','yMin','xMax','yMax')) for i in p.findall('.//{*}word')]
  assert len(boxes)>65
  assert all(28<a<b<568 and 24<c<d<816 for a,c,b,d in boxes)
  conflicts=sum(min(x2,b2)-max(x1,b1)>.1 and min(y2,d2)-max(y1,d1)>.1 for (x1,y1,x2,y2),(b1,d1,b2,d2) in combinations(boxes,2))
  assert not conflicts,(j,conflicts)
  w.writerow([j,x,y,len(boxes),round(min(d-c for a,c,b,d in boxes),3),conflicts])

