"""Apply the passive discharge diode, R and C trial to the existing clock-loss and powered fixtures."""
import argparse,hashlib,json,shutil
from pathlib import Path

def bind(src,example,out):
    edge=example.read_text();extra=edge[edge.index('Rrise lo padgate '):edge.index('.options ')].replace('.temp 25\n','')
    assert 'Drelease padgate diode_k dout' in extra
    manifest=[]
    for f in sorted(src.glob('balanced-*/*/*/trial.cir')):
        original=f.read_text();assert original.count('Rgl lo gl 1.7')==1 and 'Rparallel rail fb 69800.0' in original
        q=out/f.relative_to(src);q.parent.mkdir(exist_ok=True,parents=True)
        deck=original.replace('Rgl lo gl 1.7','Rgl padgate gl 1.7').replace('.options ',extra+'.options ')
        q.write_text(deck)
        for filename in ('.spiceinit','vendor.lib'):shutil.copyfile(f.parent/filename,q.parent/filename)
        manifest.append(dict(path=q.relative_to(out).as_posix(),source_sha256=hashlib.sha256(original.encode()).hexdigest(),gate_example_sha256=hashlib.sha256(edge.encode()).hexdigest(),sha256=hashlib.sha256(deck.encode()).hexdigest()))
    assert len(manifest)==30
    (out/'binding.json').write_text(json.dumps(manifest,indent=2)+'\n')
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for key in ('src','example','out'):p.add_argument(key,type=Path)
    bind(**vars(p.parse_args()))
