"""Restore selected nets from a previously checked four-layer layout, retaining native segment identities."""
import argparse,json,re
from pathlib import Path
def run(a):
    def inventory(src):
        nets={int(n):net for n,net in re.findall(r'^\s*\(net (\d+) "([^"]*)"\)',src,re.M)}
        by={}
        def keep(m):
            block=m[0];num=int(re.search(r'\(net (\d+)\)',block)[1]);name=nets[num]
            if name not in a.nets:return block
            by.setdefault(name,[]).append(block);return ''
        return re.sub(r'^\t\((?:via|segment)\n.*?^\t\)\n',keep,src,flags=re.M|re.S),by,{v:k for k,v in nets.items()}
    rest,old,prior_codes=inventory(a.prior.read_text());dest,new,codes=inventory(a.source.read_text())
    inserts=[]
    for n in a.nets:
        if n not in prior_codes or n not in codes:raise ValueError(n)
        for block in old.get(n,[]):
            inserts.append(re.sub(r'\(net \d+\)','(net '+str(codes[n])+')',block))
    pos=dest.index('\n\t(zone')+1
    a.out.write_text(dest[:pos]+''.join(inserts)+dest[pos:])
if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    for key in ('prior','source','out'):ap.add_argument(key,type=Path)
    ap.add_argument('nets',nargs='+');run(ap.parse_args())
