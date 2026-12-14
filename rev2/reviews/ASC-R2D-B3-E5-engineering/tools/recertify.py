"""Compare a fresh build directory to the exact four service images."""
from pathlib import Path
import json,sys,hashlib,subprocess
def hashes(folder):
 return {p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(Path(folder).glob('*.bin'))}
def pinned():
 f=Path('service/firmware')
 d=json.loads((f/'build-identity.json').read_text())
 sid=subprocess.check_output([sys.executable,'-B','firmware-source/firmware/rev1/tools/build_source_id.py'],text=True).strip()
 if sid!=d['source_id'] or (d['pcb_profile'],d['harness_contract'])!=(6,2) or hashes(f)!=d['image_sha256'] or len(hashes(f))!=4:
  raise ValueError('source, profile or service image drift')
 return dict(source_id=sid,profile=6,harness=2,rebuilt_sha256=hashes(f))
if __name__=='__main__':
 d=pinned()
 if hashes(sys.argv[1])!=d['rebuilt_sha256']:raise ValueError('fresh build mismatch')
 Path('review/rebuild.json').write_text(json.dumps(d,indent=2)+'\n')
