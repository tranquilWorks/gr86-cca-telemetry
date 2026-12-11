"""Start a matched settled-only fixture in the specified fixed clock state; retain a full 24 µs terminal window."""
import argparse,hashlib,json,re,shutil
from pathlib import Path
def prepare(src,out,level):
    s=(src/'trial.cir').read_text()
    if level=='high':
        s,k=re.subn(r'(?m)^Vsync sync 0 PWL\(.*$', 'Vsync sync 0 3.3',s);assert k==1
    out.mkdir(parents=True,exist_ok=True);(out/'trial.cir').write_text(s);shutil.copyfile(src/'vendor.lib',out/'vendor.lib')
    (out/'binding.json').write_text(json.dumps(dict(parent_sha256=hashlib.sha256((src/'trial.cir').read_bytes()).hexdigest(),input_sha256=hashlib.sha256(s.encode()).hexdigest(),clock=level),indent=2)+'\n')
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('src','out'):p.add_argument(n,type=Path)
    p.add_argument('level',choices=['high','locked']);prepare(**vars(p.parse_args()))
