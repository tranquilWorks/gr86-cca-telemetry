"""Check return packets for completeness. No authority to release an order."""
from pathlib import Path
import hashlib,csv,math,json,datetime,sys
def digest(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def rows(p):
 with p.open(newline='') as f:return list(csv.DictReader(f))
def filled(v):return bool(v and v.strip() and v.upper() not in {'TBD','REPLACE','UNTESTED','NONE','N/A'})
def proof(base,path,h):
 p=(base/path).resolve()
 return p.is_relative_to(base.resolve()) and p.is_file() and p.stat().st_size>0 and digest(p)==h
def valid(name,r,base,firmware):
 if r['disposition']!='PASS':return False
 if name=='article':
  return all(filled(r[k]) for k in 'board_serial loom_revision instrument_id measured_value_and_units operator_date witness'.split()) and r['firmware_sha256']==firmware and proof(base,r['raw_capture_path'],r['raw_sha256'])
 if not filled(r['reviewer']):return False
 if name=='approvals':return proof(base,r['evidence_path'],r['evidence_sha256'])
 if name=='orientation':
  if r['returned_side']!=r['side'] or not proof(base,r['preview_path'],r['preview_sha256']):return False
  for a in 'xy':
   if not abs(float(r['returned_contact_'+a+'_mm'])-float(r['contact_'+a+'_mm']))<=.001:return False
  if r['method']=='TH':return True
  return filled(r['cm_library']) and all(math.isfinite(float(r[k])) for k in ['cm_zero_deg','pick_x_mm','pick_y_mm','rotation_deg'])
 loss=int(r['feeder_loss']);price=float(r['unit_USD'])
 return (r['mpn']==r['confirmed_mpn'] and loss>=0 and int(r['allocated'])>=int(r['net_1'])+loss and int(r['MOQ'])>0 and
  math.isfinite(price) and price>0 and int(r['lead_days'])>=0 and datetime.date.fromisoformat(r['expires'])>=datetime.date.today()
  and filled(r['supplier']) and filled(r['lot_trace']) and proof(base,r['proof_path'],r['proof_sha256']))
from power_check import score
def check(base):
 pcb=digest(Path('cad/GR86_Rev1.kicad_pcb'));fw=digest(Path('service/firmware/cca_telemetry.ino.bin'))
 d=json.loads(Path('service/control-identity.json').read_text())
 if pcb!=d['pcb_sha256'] or fw!=d['fw']['image_sha256']['cca_telemetry.ino.bin']:raise ValueError('Identity changed')
 for k,p in [('bom','evidence/BOM.csv'),('cpl','evidence/CPL.csv'),('native_xml','evidence/native.xml'),('ipc','cam/electrical-test.d356')]:
  if d[k+'_sha256']!=digest(Path(p)):raise ValueError(k+' changed')
 for f,h in d['films_sha256'].items():
  if digest(Path('cam/factory')/f)!=h:raise ValueError('CAM changed')
 power=score()
 if power!=json.loads(Path('evidence/power.json').read_text()):raise ValueError('Power evidence changed')
 result={'power':power,'board':pcb,'authority':'Engineering review only','status':'HOLD'}
 for name,key,n in [('material','mpn',137),('orientation','reference',320),('article','test_id',35),('approvals','item',6)]:
  expected=rows(Path('forms')/(name+'.csv'));actual=rows(base/(name+'.csv'))
  index={r[key]:r for r in actual}
  if len(index)!=n or len(actual)!=n or len(expected)!=n or {r[key] for r in expected}!=set(index):raise ValueError('Invalid inventory '+name)
  missing=[]
  for t in expected:
   r=index[t[key]]
   if t['pcb']!=pcb or any(r.get(k)!=v for k,v in t.items() if v and k!='disposition'):raise ValueError('Changed template '+t[key])
   try:passed=valid(name,r,base,fw)
   except (TypeError,ValueError,KeyError,OSError):passed=False
   if not passed:missing.append(t[key])
  if name=='article' and len({(r['board_serial'],r['loom_revision']) for r in actual})!=1:raise ValueError('Use one serial and loom per review')
  result[name]=dict(total=n,incomplete=len(missing),open=missing)
 if power['status']=='PASS' and all(result[k]['incomplete']==0 for k in ['material','orientation','article','approvals']):result['status']='Complete packet for independent review'
 return result
if __name__=='__main__':
 result=check(Path(sys.argv[1]));print(json.dumps(result,indent=2));sys.exit(2 if result['status']=='HOLD' else 0)

