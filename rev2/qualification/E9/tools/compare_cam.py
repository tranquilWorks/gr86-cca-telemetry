"""Compare a fresh 9.0.9 export to the controlled HOLD package."""
import hashlib,json,sys,zipfile
from pathlib import Path
work=Path(sys.argv[1])
fresh=json.loads(Path(sys.argv[2]).read_text())
issued=json.loads(Path('checks/routing/original-9.json').read_text())
films=fresh.pop('film_sha256')
old=issued.pop('film_sha256')
assert fresh==issued and films.keys()==old.keys()
def normalize(b):
    lines=b.splitlines(keepends=True)
    prefixes=(b'%TF.CreationDate,', b'G04 Created by KiCad (PCBNEW 9.0.9) date ',
              b'; DRILL file {KiCad 9.0.9} date ',b'; #@! TF.CreationDate,')
    kept=[line for line in lines if not line.startswith(prefixes)]
    assert len(lines)-len(kept)==2
    return b''.join(kept)
with zipfile.ZipFile('checks/plots-HOLD.zip') as z:
    count=0
    for p in sorted((work/'films').iterdir()):
        if p.suffix=='.gbrjob':continue
        a=z.read('HOLD/'+p.name)
        b=p.read_bytes()
        if p.name in films:
            assert hashlib.sha256(a).hexdigest()==old[p.name]
            assert hashlib.sha256(b).hexdigest()==films[p.name]
        assert normalize(a)==normalize(b),p
        count+=1
assert count==15
print('PASS 15 issued copper, mask, paste, legend, profile and drill files excluding two timestamp lines each')
print('PASS fresh CAM matches frozen report, including D-356 hash, geometry and electrical comparisons')
