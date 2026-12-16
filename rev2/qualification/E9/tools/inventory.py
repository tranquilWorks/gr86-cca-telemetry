from pathlib import Path
import hashlib,csv
root=Path(__file__).resolve().parents[1]
baseline=root.parent/'E8'
def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()
def inventory(d):
    return {p.relative_to(d):digest(p) for p in d.rglob('*') if p.is_file() and
        '__pycache__' not in p.parts and p.suffix not in ('.kicad_prl','.pyc','.lck') and
        not p.name.startswith('~') and p.relative_to(d).as_posix() not in ('SHA256SUMS','changes.csv')}
a,b=inventory(baseline),inventory(root)
with (root/'changes.csv').open('w',newline='') as f:
    w=csv.writer(f,lineterminator='\n')
    w.writerow(['path','E8_sha256','E9_sha256','status'])
    for p in sorted(b):
        if a.get(p)!=b[p]:w.writerow([p,a.get(p,''),b[p],'changed' if p in a else 'new'])
b[Path('changes.csv')]=digest(root/'changes.csv')
(root/'SHA256SUMS').write_text(''.join(f'{b[p]}  {p}\n' for p in sorted(b)))
