"""Clear reviewed copper obstructions for a proposed local reroute and apply the new trace."""
import argparse,json,re,tempfile
from pathlib import Path
from types import SimpleNamespace
from routing_io import apply
def go(a):
    trial=json.loads(a.path.read_text());wanted={cut[2] for cut in trial['cuts']};removed=set()
    def remove(m):
        uid=re.search(r'\(uuid "([^"]+)"\)',m[0])[1]
        if uid not in wanted:return m[0]
        removed.add(uid);return ''
    copper=re.sub(r'^\t\((?:segment|via)\n.*?^\t\)\n',remove,a.board.read_text(),flags=re.M|re.S)
    if removed!=wanted:raise ValueError('displaced copper differs from baseline')
    a.out.write_text(copper)
    with tempfile.NamedTemporaryFile(mode='w',suffix='.json') as f:
        json.dump({'routed':trial['routed']+trial.get('retained',[])},f);f.flush()
        apply(SimpleNamespace(board=a.out,paths=Path(f.name),out=a.out))
if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    for k in ('board','path','out'):ap.add_argument(k,type=Path)
    go(ap.parse_args())
