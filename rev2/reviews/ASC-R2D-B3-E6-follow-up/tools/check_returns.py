"""Check evidence linkage for a copied return list. This cannot accept a result or release a board."""
from pathlib import Path
from datetime import date
import hashlib,sys,csv,collections
ROOT=Path(__file__).resolve().parents[1]
def read(p):
 with open(p) as f:return list(csv.DictReader(f))
def proof(root,name,sha):
 p=Path(name)
 if not name or p.is_absolute() or '..' in p.parts:return False
 p=(root/p).resolve()
 return p.is_relative_to(root) and p.is_file() and p.stat().st_size>0 and hashlib.sha256(p.read_bytes()).hexdigest()==sha
def check(folder):
 folder=folder.resolve()
 baseline=read(ROOT/'returns/evidence.csv')
 expected={q['id']:q for q in baseline}
 supplied=read(folder/'evidence.csv')
 if len(expected)!=50 or len(supplied)!=50 or {r['id'] for r in supplied}!=set(expected):raise ValueError('Changed finding inventory')
 missing={}
 for row in supplied:
  k=row['id'];prior=expected[k]
  if any(row.get(n)!=prior[n] for n in ['tests','pcb']):raise ValueError('Wrong revision or changed test coverage for '+k)
  issues=[]
  if row.get('disposition')!='PASS':issues.append('no passing review')
  for key in ['serial_or_lot','observed_result','reviewer']:
   if (row.get(key)or'').strip().upper() in ('','N/A','NONE','TBD','REPLACE','UNKNOWN'):issues.append(key)
  try:
   if date.fromisoformat(row.get('reviewed_date',''))>date.today():issues.append('future review')
  except (ValueError,TypeError):issues.append('reviewed_date')
  for prefix in ['report','raw']:
   if not proof(folder,row.get(prefix+'_path')or'',row.get(prefix+'_sha256')):issues.append(prefix)
  if issues:missing[k]=issues
 return missing
if __name__=='__main__':
 q=check(Path(sys.argv[1]))
 for k,r in sorted(q.items()):print(k,', '.join(r))
 print(len(q),'incomplete returns. Independent engineering review required.')
 sys.exit(2 if q else 0)
