"""Record accepted startup samples for the bias source and BST on each actual gate turn-on."""
import argparse,csv,hashlib,json
from pathlib import Path
import numpy as np
def run(src,out,ms):
    out.mkdir(parents=True,exist_ok=True)
    path=src/'stream.raw'
    with path.open('rb') as f:
        fields=[]
        while True:
            line=f.readline()
            if line==b'Binary:\n':break
            if not line:raise ValueError('missing binary header')
            if line.startswith(b'\t'):fields.append(line.split()[1].decode())
        offset=f.tell();count=(f.seek(0,2)-offset)//(8*len(fields))
    values=np.memmap(path,mode='r',dtype='d',offset=offset,shape=(count,len(fields)))
    if values[-1,0]<ms/1000:raise ValueError('requested horizon beyond completed simulation')
    count=np.searchsorted(values[:,0],ms*1e-3,side='right')
    a=values[:count]
    def col(k):return a[:,fields.index(k)]
    t=col('time');sw=col('v(sw)');bst=col('v(bst)')-sw;ho=col('v(ho)')-sw
    turn=np.flatnonzero((ho[1:]>=2.4)&(ho[:-1]<2.4))+1
    conducting=ho>=2.4
    aux=col('v(auxreg)');bias=col('v(vcc)');rail=col('v(rail)')
    result=dict(deck_sha256=hashlib.sha256((src/'cold.cir').read_bytes()).hexdigest(),
                stop_requested_ms=ms,last_s=t[-1],samples=int(count),BST_abs_min_V=bst.min(),BST_abs_max_V=bst.max(),
                excursions=int(np.sum((bst<-.3)|(bst>14))),switch_edges=len(turn),
                min_BST_while_HO_above_2p4_V=bst[conducting].min() if np.any(conducting) else None,
                edges_below_7V=int(np.sum(bst[turn]<7)),first_edge_ms=t[turn[0]]*1e3 if len(turn) else None,
                first_edge_BST_V=bst[turn[0]] if len(turn) else None,
                first_edge_aux_V=aux[turn[0]] if len(turn) else None,
                max_rail_V=rail.max(),last_rail_V=rail[-1],peak_aux_input_A=col('i(vboostload)').max())
    with (out/'edges.csv').open('w') as f:
        w=csv.writer(f,lineterminator='\n');w.writerow(['accepted_s','HO_minus_SW_V','BST_minus_SW_V','VCC_V','aux_V','TP122_V'])
        w.writerows((t[i],ho[i],bst[i],bias[i],aux[i],rail[i]) for i in turn)
    (out/'summary.json').write_text(json.dumps(result,indent=2)+'\n')
    print(src.parent.name,json.dumps(result),flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('src',type=Path);p.add_argument('out',type=Path);p.add_argument('ms',type=float)
    run(**vars(p.parse_args()))
