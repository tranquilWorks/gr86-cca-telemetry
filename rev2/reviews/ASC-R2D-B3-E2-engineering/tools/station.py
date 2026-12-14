from pathlib import Path
import csv,io,zipfile,sys,subprocess,hashlib,json,tempfile
s=Path('service')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def dump(p,o):p.write_text(json.dumps(o,indent=2)+'\n')
ident=s/'control-identity.json';d=json.loads(ident.read_text())
d['prior_pcb_sha256']='c0e5a642e8527b3f0056b8131650be6db397007b44517dee3f27afeeb771423f'
d['scope']='GR86 R2D B3-E2 power and layout review only. Unapproved. Original control commit IDs identify ancestry.'
for key,name in [('pcb','cad/GR86_Rev1.kicad_pcb'),('ipc','cam/electrical-test.d356'),('native_xml','evidence/native.xml'),('bom','evidence/BOM.csv'),('cpl','evidence/CPL.csv')]:
 d[key+'_sha256']=sha(Path(name))
for name in d['films_sha256']:d['films_sha256'][name]=sha(Path('cam/factory')/name)
for name,h in d['fw']['image_sha256'].items():assert sha(s/'firmware'/name)==h
d["positions"]={"top":130,"bottom":190,"owner_fit":["U401"]}
d["native_connectivity_and_electrical_values_match_prior"]=False
d["mark"]="GR86 R2D B3-E2"
d["films_sha256"]={p.name:sha(p) for p in sorted(Path("cam/factory").glob("*")) if p.is_file()}
dump(ident,d)
for p in [s/'protocol/crank-settings.example.json',Path('power/FA26-settings.example.json')]:
 a=json.loads(p.read_text());a['pcb_sha256']=d['pcb_sha256'];dump(p,a)
files=sorted(p for p in s.rglob('*') if p.is_file() and p.name!='SHA256SUMS' and '__pycache__' not in p.parts)
(s/'SHA256SUMS').write_text(''.join(sha(p)+'  '+str(p.relative_to(s))+'\n' for p in files))
dst='H2-station-review.zip'
with zipfile.ZipFile(dst,'w',compression=zipfile.ZIP_DEFLATED) as z:
 for p in files+[s/'SHA256SUMS']:z.write(p,p.relative_to(s))
with tempfile.TemporaryDirectory() as t:
 with zipfile.ZipFile(dst) as z:z.extractall(t)
 with open('evidence/host.log','w') as log:
  print(sha(Path(dst)),file=log,flush=True)
  subprocess.run(['sha256sum','-c','--quiet','SHA256SUMS'],cwd=t,check=True)
  for p in sorted((Path(t)/'tools').glob('test_*.py')):
   print(p.name,file=log,flush=True)
   subprocess.run([sys.executable,'-B',str(p)],cwd=t,check=True,stdout=log,stderr=subprocess.STDOUT)
 raw=subprocess.check_output([sys.executable,'-B','tools/mutations.py','candidate',t],text=True)
 r=list(csv.reader(io.StringIO(raw)));assert len(r)==10 and [a[4] for a in r]==['accepted']+9*['rejected']
 Path('evidence/mutations.csv').write_text('station,event,start_ms,end_exclusive_ms,result,detail\n'+raw)

