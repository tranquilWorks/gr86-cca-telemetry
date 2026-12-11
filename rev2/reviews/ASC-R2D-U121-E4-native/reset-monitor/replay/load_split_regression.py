"""Repeat prior voltage failures and limiting rows with all load placed at either regulator input."""
import argparse,csv,hashlib,json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from distributed_issued import copper_model,solve_job
from extracted_output import fixture
from ground_issued import connect_input
from return_replay import apply_ground,ground_circuit,rows
from native import read,verify

def run(a):
    old=rows(a.previous)
    assert len(old)==4784 and all(r['solve']=='measured' for r in old)
    op=[r for r in old if r['bank']!='hard_connected']
    failed=[r for r in op if r['as_expected']!='True'];assert len(failed)==144
    identity=lambda r:(r['source'],r['source_row'])
    selection=set(map(identity,failed+rows(a.limiting)))
    for metric,rev in [('reg_min_V',False),('whole_peak_V',True),('min_shunt_mA',False),('winding_max_A',True)]:
        selection.update(map(identity,sorted(op,key=lambda r:float(r[metric]),reverse=rev)[:16]))
    native=read(a.cad/'candidate.xml');verify(native,json.loads((a.cad/'contract.json').read_text()))
    pos,lines,rb=copper_model(rows(a.rail/'dc-transfer.csv'),rows(a.rail/'bank-transfer.csv'),'hot')
    g,gl=ground_circuit(rows(a.ground/'ground-transfer.csv'),'hot');inputs=rows(a.rail/'input-transfer.csv')
    selected=[r for r in rows(a.issued/'issued.csv') if identity(r) in selection]
    a.out.mkdir(exist_ok=True,parents=True)
    def solve(job):
        key,fraction=job
        source=(a.issued/key/'board.cir').read_bytes();assert hashlib.sha256(source).hexdigest()==key
        d=fixture(source.decode(),native,pos,lines,'joined-cap-branches','R151.1',rb)
        d=connect_input(apply_ground(d,native,g,gl,fraction,True),inputs,'hot')
        if getattr(a,'accepted',False):
            assert d.count('\nlinearize\n')==1
            d=d.replace('\nlinearize\n','\n')
        return job,solve_job((key,d),a)
    jobs=dict.fromkeys((r['deck_sha256'],f) for r in selected for f in (0,1))
    with ThreadPoolExecutor(a.jobs) as pool:measure=dict(pool.map(solve,jobs))
    out=[]
    for r in selected:
        for f in (0,1):
            result=measure[r['deck_sha256'],f]
            out.append(dict(source=r['source'],source_row=r['source_row'],bank=r['bank'],main_fraction=f,
                            previous_failure=identity(r) in set(map(identity,failed)),**result,
                            expected=result['solve']=='measured' and (result['screen']==(r['bank']!='hard_connected'))))
    with (a.out/'splits.csv').open('w') as f:
        w=csv.DictWriter(f,fieldnames=list(dict.fromkeys(k for r in out for k in r)),lineterminator='\n');w.writeheader();w.writerows(out)
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('cad','rail','ground','issued','previous','limiting','out'):p.add_argument(k,type=Path)
    p.add_argument('--accepted',action='store_true')
    p.add_argument('--jobs',type=int,default=4);p.add_argument('--spice',default='ngspice');run(p.parse_args())
