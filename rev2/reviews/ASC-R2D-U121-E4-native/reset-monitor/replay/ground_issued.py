"""Replay every issued row across a specified load split using measured positive and return copper."""
import argparse,csv,hashlib,json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from distributed_issued import solve_job,copper_model
from return_replay import ground_circuit,apply_ground,rows
from native import read,verify
from extracted_output import fixture
from input_ports import connect as connect_input

def run(a):
    parts=read(a.xml);verify(parts,json.loads(a.contract.read_text()))
    issued=rows(a.issued/'issued.csv');mat,bank,g=map(rows,[a.matrix,a.bank,a.ground]);a.out.mkdir(exist_ok=True,parents=True)
    if len(issued)!=4784 or not 0<=a.fraction<=1:raise ValueError('invalid matrix or load split')
    p,l,rb=copper_model(mat,bank,a.corner);ports,gl=ground_circuit(g,a.corner)
    inputs=rows(a.input_matrix) if a.input_matrix else None
    def one(key):
        raw=(a.issued/key/'board.cir').read_bytes()
        if hashlib.sha256(raw).hexdigest()!=key:raise ValueError('issued deck differs')
        d=fixture(raw.decode(),parts,p,l,'joined-cap-branches','R151.1',rb)
        d=apply_ground(d,parts,ports,gl,a.fraction,a.input_case=='complete')
        if inputs:d=connect_input(d,inputs,a.corner)
        if a.accepted:
            assert d.count("\nlinearize\n")==1
            d=d.replace("\nlinearize\n","\n")
        return key,solve_job((key,d),a)
    with ThreadPoolExecutor(a.jobs) as pool:results=dict(pool.map(one,dict.fromkeys(v['deck_sha256'] for v in issued)))
    allrows=[]
    for row in issued:
        r=results[row['deck_sha256']]
        want=row['bank']!='hard_connected'
        allrows.append(dict(source=row['source'],source_row=row['source_row'],bank=row['bank'],copper=a.corner,main_load_fraction=a.fraction,input_cap=a.input_case,issued_deck=row['deck_sha256'],**r,as_expected=r['solve']=='measured' and r['screen']==want))
    with (a.out/'ground-issued.csv').open('w') as f:
        w=csv.DictWriter(f,fieldnames=list(dict.fromkeys(k for r in allrows for k in r)),lineterminator='\n');w.writeheader();w.writerows(allrows)
    print('as expected',sum(r['as_expected'] for r in allrows),'of',len(allrows))
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('xml','contract','matrix','bank','ground','issued','out'):p.add_argument(k,type=Path)
    p.add_argument('--input-matrix',type=Path)
    p.add_argument('--accepted',action='store_true',help='Screen every accepted solver step')
    p.add_argument('--jobs',type=int,default=6);p.add_argument('--spice',default='ngspice');p.add_argument('--corner',choices=['hot','nominal'],default='hot');p.add_argument('--fraction',type=float,default=.5);p.add_argument('--input-case',choices=['complete','C122-open'],default='C122-open');run(p.parse_args())
