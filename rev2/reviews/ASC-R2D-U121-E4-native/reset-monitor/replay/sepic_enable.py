"""Delay main switching until the auxiliary output reaches the 21 kΩ / 10 kΩ threshold."""
import argparse,hashlib,json,re,shutil
from pathlib import Path
from cold_gate_nodes import build as bypass_probe

def bind(src,out,corner):
    bypass_probe(src,out,0,0)
    f=out/'cold.cir';s=f.read_text();assert 'uv_ref25' in s and 'Vlogic logic 0 1' in s
    # Reuse the populated reference and comparator type. The positive-feedback resistor provides hysteresis.
    rt,rb,offset,delay={'early':(20958,10020,-.004,.04),'late':(21042,9980,.004,.8)}[corner]
    extra=f"""Rbias_ok_top auxreg okin {rt}
Rbias_ok_bottom okin 0 {rb}
Rbias_ok_hys en okin 1Meg
Vbias_err okref uv_ref25 {offset:g}
Sbias_sense logic rawok okin okref bias_comp
Rbias_raw rawok 0 10k
Ebias_buf bufok 0 rawok 0 1
Rbias_prop bufok okdel 1k
Cbias_prop okdel 0 {delay*1e-9/.693:g}
Bbias_bad badbias 0 V={{v(okdel)<.5 && v(clock)>1.65}}
Sbias_clamp en 0 badbias 0 bias_sink
.model bias_comp SW(Ron=.1 Roff=1e10 Vt=0 Vh=.0005)
.model bias_sink SW(Ron=65 Roff=1e9 Vt=.5 Vh=.005)
"""
    assert s.count('.options ')==1
    s=s.replace('.options ',extra+'.options ')
    f.write_text(s);(out/'enable.json').write_text(json.dumps(dict(candidate_comparator='TLV9020QDBVRQ1',corner=corner,parent_sha256=hashlib.sha256((src/'cold.cir').read_bytes()).hexdigest(),deck_sha256=hashlib.sha256(s.encode()).hexdigest(),top_ohm=rt,bottom_ohm=rb,offset_V=offset,delay_us=delay),indent=2)+'\n')
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('src','out'):p.add_argument(n,type=Path)
    p.add_argument('corner',choices=['early','late']);bind(**vars(p.parse_args()))
