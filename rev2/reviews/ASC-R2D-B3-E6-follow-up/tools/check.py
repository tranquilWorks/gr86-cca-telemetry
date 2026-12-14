import hashlib,csv,sys,tempfile,os
from pathlib import Path
from check_returns import ROOT,read,check
os.chdir(ROOT)
base=Path(sys.argv[1]).resolve()
def require(q):
 if not q:raise ValueError("Evidence verification failed")
for d in [ROOT,base]:
 manifest=d/'SHA256SUMS'
 for line in manifest.read_text().splitlines():
  h,p=line.split('  ',1)
  require(hashlib.sha256((d/p).read_bytes()).hexdigest()==h)
a=read('assessment.csv');source=read(base/'review/open-actions.csv')
require(len(a)==len(source)==51 and [q['id']for q in a]==[q['id']for q in source])
for r,i in zip(a,source):
 require(r['acceptance']==i['original_acceptance'] and Path(r['supplemental_evidence']).is_file())
require([q['id'] for q in a if q['result']!='Open']==['D05'])
require(len(check(Path('returns')))==50)
require(set(check(Path('returns')))=={r['id'] for r in a if r['result']=='Open'})
require('Packet checks passed.' in Path('results/packet.log').read_text())
require(len(read('results/print.csv'))==3 and all(q['conflicts']=='0'for q in read('results/print.csv')))
with tempfile.TemporaryDirectory()as tmp:
 t=Path(tmp);rows=read('returns/evidence.csv')
 def save():
  with open(t/'evidence.csv','w')as f:
   w=csv.DictWriter(f,list(rows[0]));w.writeheader();w.writerows(rows)
 for field in ['id','tests','pcb']:
  old=rows[0][field];rows[0][field]=rows[1]['id'] if field=='id' else 'mismatch';save()
  try:check(t)
  except ValueError:pass
  else:raise AssertionError('changed input accepted')
  rows[0][field]=old
 # Metadata alone cannot substitute for missing or altered files.
 rows[0].update(disposition='PASS',observed_result='synthetic',serial_or_lot='fixture',reviewer='fixture',reviewed_date='2025-01-01')
 save();require(len(check(t))==50)
 for k in ['report','raw']:
  (t/k).write_text(k)
  rows[0][k+'_path']=k;rows[0][k+'_sha256']=hashlib.sha256(k.encode()).hexdigest()
 save();require(len(check(t))==49)
 (t/'raw').write_text('changed');require(len(check(t))==50)
 rows[0]['raw_path']='../raw';save();require(len(check(t))==50)
print('Verified both manifests and all 51 original criteria. D05 drawing review completed. 50 open. HOLD.')
