"""Rewrite the four fitted Q(V) branches using native charge capacitors or alternate finite bandwidth."""
import argparse,hashlib,json,re,shutil
from pathlib import Path
def build(src,out,form):
    s=(src/'cold.cir').read_text()
    pattern=r'(?m)^B(q\w+) 0 (\w+) I=\{200\*\(1e-3\*\((.+?)\)-v\(\2\)\)\}\nC\1 \2 (\w+) 1n\nV\1 \4 0 0\nF\1 (\w+) (\w+) V\1 1$'
    def convert(m):
        k,node,q,probe,p,n=m.groups()
        return f"C{k} {p} {n} Q='1e-12*({q})'" if form=='native' else m[0].replace('I={200*','I={20*')
    s,n=re.subn(pattern,convert,s);assert n==4,n
    out.mkdir(parents=True,exist_ok=True);(out/'cold.cir').write_text(s);shutil.copyfile(src/'controller.lib',out/'controller.lib')
    (out/'charge-form.json').write_text(json.dumps(dict(source_sha256=hashlib.sha256((src/'cold.cir').read_bytes()).hexdigest(),deck_sha256=hashlib.sha256(s.encode()).hexdigest(),form=form,branches=n),indent=2)+'\n')
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('src',type=Path);p.add_argument('out',type=Path);p.add_argument('form',choices=('native','finite50ps'));build(**vars(p.parse_args()))
