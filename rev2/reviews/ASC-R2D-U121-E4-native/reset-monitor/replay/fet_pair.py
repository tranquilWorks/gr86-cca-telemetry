"""Screen active LFPAK33 MOSFET combinations against the original fitted pair at issued limiting cases."""
import argparse,csv,hashlib,json,re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from issued import HASHES,FIELDS,fixture,simulate
from native import read,verify
def run(a):
    parts=read(a.xml);verify(parts,json.loads(a.contract.read_text()));a.output.mkdir(parents=True,exist_ok=True)
    a.work=a.output;rows=[];jobs=[]
    for suite,ids in [('main',[2494,3711,3723,2367]),('timing',[14,71,130])]:
        source=a.issued/(suite+'.csv')
        if hashlib.sha256(source.read_bytes()).hexdigest()!=HASHES[suite]:raise ValueError(suite)
        with source.open() as h:issued=list(csv.DictReader(h))
        for i in ids:
            original,stop,hz,vz=fixture(parts,issued[i-1]);orig=float(re.search(r'^Rloss drive sw (\S+)',original,re.M)[1])
            for label,high,low in [('fitted',orig,orig),('120E-120E-hot',.340,.340),('43E-120E-hot',.121,.340),('120E-43E-hot',.340,.121),('43E-43E-hot',.121,.121)]:
                # The averaged switch spends the measured fraction of the period in the high-side state.
                # This replaces only the power channel loss. Gate charge and bootstrap need switching tests.
                value=str(high) if high==low else f'R={{ {low}+({high}-{low})*v(act) }}'
                circuit,n=re.subn(r'^Rloss drive sw \S+','Rloss drive sw '+value,original,flags=re.M);assert n==1
                name=f'{suite}-{i}-{label}'
                jobs.append(((name,(circuit,stop,hz,vz)),[suite,i,label,high,low,hashlib.sha256(circuit.encode()).hexdigest()]))
    def one(item):
        args,meta=item
        return meta+simulate(args,a)[1]
    with ThreadPoolExecutor(a.jobs) as pool:rows=list(pool.map(one,jobs))
    with (a.output/'pairs.csv').open('w') as f:
        w=csv.writer(f,lineterminator='\n');w.writerow(['suite','row','Q121_Q122','Q121_ohm','Q122_ohm','deck_sha256','solve',*FIELDS,'pass']);w.writerows(rows)
if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    for k in ('xml','contract','issued','output'):ap.add_argument(k,type=Path)
    ap.add_argument('--spice',default='ngspice');ap.add_argument('--jobs',type=int,default=6);run(ap.parse_args())
