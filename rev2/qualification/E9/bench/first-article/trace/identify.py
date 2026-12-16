"""Pin the actual bench build and its running app descriptor."""
from pathlib import Path
import hashlib
import json
import sys

directory,source=map(Path,sys.argv[1:])
def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()
image=directory/'observe.ino.bin'
elf=directory/'observe.ino.elf'
blob=image.read_bytes()
if blob[32:36]!=bytes.fromhex('3254cdab') or blob[176:208].hex()!=sha(elf):
    raise ValueError('unexpected ESP-IDF image or ELF fingerprint')
profile=dict(target='GR86RX10',role='characterization only',application_sha256=sha(image),
             elf_sha256=sha(elf),partition_sha256=sha(directory/'observe.ino.partitions.bin'),
             sources={p.name:sha(p) for p in sorted(source.iterdir()) if p.is_file()})
out=directory/'profile.json'
out.write_text(json.dumps(profile,indent=2)+'\n')
print(out.read_text())
