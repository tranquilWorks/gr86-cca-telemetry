"""Re-stage the observation sketch and validate profile values. No compilation or target access."""
from pathlib import Path
from hashlib import sha256
import json, tempfile, subprocess, sys
trace=Path('bench/first-article/trace')
profile=json.loads((trace/'profile.json').read_text())
with tempfile.TemporaryDirectory() as folder:
    stage=Path(folder)/'observe'
    subprocess.run([sys.executable, str(trace/'stage.py'), str(stage)],check=True)
    sources={p.name:sha256(p.read_bytes()).hexdigest() for p in stage.iterdir()}
    assert sources==profile['sources']
    print('Bench source hashes match:',len(sources))
blob=(trace/'GR86RX10-bench-only.bin').read_bytes()
assert blob[32:36]==bytes.fromhex('3254cdab')
assert sha256(blob).hexdigest()==profile['application_sha256']
assert blob[176:208].hex()==profile['elf_sha256']
assert sha256(Path('checks/images/dash.ino.partitions.bin').read_bytes()).hexdigest()==profile['partition_sha256']
print('Bench application, embedded ELF digest and partition match profile.')
lines=sorted(set(x for x in Path('checks/f45/build.txt').read_text().splitlines() if '  checks/images/' in x))
assert len(lines)==4
for line in lines:
    h,f=line.split()
    assert sha256(Path(f).read_bytes()).hexdigest()==h
    print(h,f)
print('Issued applications and partitions match predecessor build record.')
