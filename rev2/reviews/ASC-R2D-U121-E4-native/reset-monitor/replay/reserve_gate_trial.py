"""Bind effective output-storage and compensation sensitivities to the auxiliary-drive operating fixture."""
import argparse,hashlib,json,re,shutil
from pathlib import Path
def bind(src,dest,storage,compensation,line,load,clock):
    old=(src/'trial.cir').read_text()
    deck=old
    if storage:
        block=''
        for i in range(storage):
            block+=f'Rnewbulk{i} rail nb{i} .136\nCnewbulk{i} nb{i} 0 160u IC=5\n'
        deck=deck.replace('Co rail ',block+'Co rail ')
    deck,n=re.subn(r'(?m)^Ccomp z fb \S+',f'Ccomp z fb {compensation:g}n',deck);assert n==1
    deck,n=re.subn(r'(?m)^Vline in 0 \S+',f'Vline in 0 {line:g}',deck);assert n==1
    deck,n=re.subn(r'(?m)^Bload rail 0 I=\{[.\d]+\*',f'Bload rail 0 I={{{load:g}*',deck);assert n==1
    deck,n=re.subn(r'(?m)^(Lcoil sw winding \S+ IC=)\S+',lambda m:m[1]+str(load),deck);assert n==1
    if clock=='locked':
        deck,n=re.subn(r'(?m)^Vsync sync 0 .+', 'Vsync sync 0 PULSE(0 3.3 1u 2n 2n 588n 1.17994u)',deck);assert n==1
    # Additional diagnostic values follow the existing audit columns.
    deck='\n'.join(row+' @dh[id] @dl[id] v(ia) v(startbias) v(filt) v(thr)' if row.startswith(('.save ','wrdata ')) else row for row in deck.splitlines())+'\n'
    dest.mkdir(exist_ok=True,parents=True);(dest/'trial.cir').write_text(deck);shutil.copyfile(src/'vendor.lib',dest/'vendor.lib')
    (dest/'binding.json').write_text(json.dumps(dict(parent_sha256=hashlib.sha256(old.encode()).hexdigest(),deck_sha256=hashlib.sha256(deck.encode()).hexdigest(),additional_160uF_branches=storage,series_ohm_per_added_branch=.136,compensation_nF=compensation,line_V=line,load_A=load,clock=clock),indent=2)+'\n')
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('src','dest'):p.add_argument(n,type=Path)
    p.add_argument('storage',type=int)
    for n in ('compensation','line','load'):p.add_argument(n,type=float)
    p.add_argument('clock',choices=('frozen','locked'));bind(**vars(p.parse_args()))
