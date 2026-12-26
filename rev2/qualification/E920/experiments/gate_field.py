"""Trial source-to-gate reference shifts reconstructed from the full-board return."""
from pathlib import Path
import argparse
import csv
import hashlib
import json
import subprocess
import sys
import tempfile

E=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(E/'oil_study'))
from reextract import SITES as HOST,mesh,solve

FIXED=['C1411.2','U1403.3','Q1401.2','U1401.10']
TRIAL=['R1410.2','R1411.2']+FIXED
ISSUED=['R1404.2','Q1402.2']+FIXED
REF='U1401.4'
EXTRA=['J705.2','U1402.2','U1401.15','U502.4','C1404.2','C1405.2','C1406.2','C1407.2',
       'C502.2','R1406.2','C534.2','C535.2','C536.2','C537.2']
def electrodes(issued):
    sense=ISSUED if issued else TRIAL
    sites=sense+[s for s in HOST if s!=REF]+EXTRA
    assert len(set(sites+[REF]))==len(sites)+1
    return sense,sites
CORNERS={'thin':(.135,.17),'fine':(.115,.00),'shift':(.10,.31)}


def generate(board,target,label,outlets=False):
    raw=board.read_bytes()
    b=json.loads(raw)
    h,offset=CORNERS[label]
    issued=len(b['fp'])==504
    SENSE,SITES=electrodes(issued)
    if outlets:
        assert issued
        SENSE=['J701.2','J702.2','J703.2','J704.2']
        assert set(SENSE)<=set(SITES)
        SITES=SENSE+[s for s in SITES if s not in SENSE]
    print('Board',hashlib.sha256(raw).hexdigest(),'sites',len(SITES),label,flush=True)
    expected=(504,903,4994) if issued else (507,907,5013)
    if len(b['fp'])==509:
        expected=(509,907,5016)
    assert tuple(len(b[k]) for k in ('fp','v','t'))==expected
    with tempfile.TemporaryDirectory() as td:
        solver=Path(td)/'foil'
        subprocess.run(['g++','-O3','-std=c++17','-ffp-contract=off',
                        str(E/'design/foil.cpp'),'-o',solver],check=True)
        n,edges=mesh(b,'GND',REF,SITES,h=h,temp=125,corner=True,stack='7628B',
                     offset=offset,track_width=.8)
        print(label,'cells',n,'edges',len(edges),flush=True)
        mat,info=solve(solver,n,edges,len(SITES),range(len(SENSE)))
        print(label,info,flush=True)
        assert max(info[:,1])<1.e-8
    assert abs(mat[:,:len(SENSE)]-mat[:,:len(SENSE)].T).max()<1.e-6
    with target.open('x',newline='') as out:
        writer=csv.writer(out,lineterminator='\n')
        writer.writerow(['GND_at_mOhm',*SENSE])
        for i,pin in enumerate(SITES):
            writer.writerow([pin,*(f'{v:.12g}'for v in mat[:,i])])
        writer.writerow([REF,*[0]*len(SENSE)])


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('board',type=Path)
    cli.add_argument('mode',choices=CORNERS)
    cli.add_argument('target',type=Path)
    cli.add_argument('--outlets',action='store_true')
    opt=cli.parse_args()
    if not __debug__ or opt.target.resolve().is_relative_to(E):
        raise SystemExit('Use scratch data outside E920 and enable assertions')
    generate(opt.board,opt.target,opt.mode,opt.outlets)
