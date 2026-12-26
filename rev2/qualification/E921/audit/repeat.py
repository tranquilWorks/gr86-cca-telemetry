"""Compare two complete *scopes* on HOLD. This cannot create or amend a passing kit result."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys

E=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(E.parents[2]/'rev2/reviews/B3-E9/1eaaa67/tools'))
import cycle

def read(folder):
    doc=json.loads((folder/'summary.json').read_bytes())
    assert doc['mode']=='audit' and doc['release']=='HOLD'
    assert set(doc['results'])=={'native',*cycle.GATES}
    assert doc['results']['native']['status']=='PASS'
    assert doc['head']==subprocess.check_output(['git','rev-parse','HEAD'],cwd=E,text=True).strip()
    assert not subprocess.check_output(['git','status','--porcelain'],cwd=E)
    for name in cycle.GATES:
        r=cycle.receipt(folder/(name+'.json'),name,doc['head'],E)
        assert r==doc['results'][name] and r['status'] in cycle.STATES
        assert r['evidence']
        for path,h in r['evidence'].items():
            p=(E/path).resolve()
            assert p.is_relative_to(E) and p.stat().st_size and sha256(p.read_bytes()).hexdigest()==h
    pack=folder/'factory.work/internal-HOLD'
    assert (pack/'HOLD.sha256').read_bytes()==(E/'quote/internal-HOLD.sha256').read_bytes()
    subprocess.run(['sha256sum','--quiet','-c','HOLD.sha256'],cwd=pack,check=True)
    return doc

if __name__=='__main__':
    assert __debug__ and len(sys.argv)==3
    a,b=map(Path,sys.argv[1:])
    x,y=read(a),read(b)
    assert x['run']!=y['run'] and x['utc']!=y['utc']
    for name,record in x['results'].items():
        assert record==y['results'][name], name
    print(x['head'], Counter(r['status'] for r in x['results'].values()))
    print('Matching scoped results and verified packets. No release or promotion of blocked checks.')
