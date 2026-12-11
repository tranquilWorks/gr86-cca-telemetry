"""Repeat the discharged E4.22 bootstrap run with continuous MOS channels at the same on-resistance."""
import argparse,json,math,re,shutil
from pathlib import Path

def build(src,fits,out,method):
    d=(src/'cold.cir').read_text();models=json.loads(fits.read_text());record={}
    for side,nodes in [('upper','vin gh sw sw'),('lower','sw gl ls ls')]:
        p=models[side];vt=1.7;kp=10/(p['plateau']-vt)**2
        m=re.search(r'(?m)^\.model '+side+r'_channel SW\(Ron=(\S+) .*$',d);assert m
        ron=float(m[1]);drop=(5-vt)-math.sqrt((5-vt)**2-10/kp);rd=ron-drop/5;assert rd>0
        d=d.replace(m[0],f'.model {side}_channel NMOS(Level=1 VTO={vt} KP={kp:.12g} RD={rd:.12g} IS=1e-30 CBD=0 CBS=0 CGSO=0 CGDO=0 LAMBDA=0)')
        d,n=re.subn(r'(?m)^S'+side+r' .*$',f'M{side} {nodes} {side}_channel W=10u L=10u',d);assert n==1
        k='Rgh' if side=='upper' else 'Rgl'
        d,n=re.subn(r'(?m)^('+k+r' \S+ \S+) 1.7$',lambda m:m[1]+f' {p["rg"]:g}',d);assert n==1
        record[side]=dict(MPN=p['part'],Ron_5V_5A_ohm=ron,threshold_V=vt,plateau_at_5A_V=p['plateau'],gate_resistance_ohm=p['rg'],series_R_ohm=rd)
    assert d.count('method=gear')==1
    if method=='damped':d=d.replace('method=gear','method=trap xmu=.49')
    out.mkdir(exist_ok=True,parents=True);(out/'cold.cir').write_text(d);shutil.copyfile(src/'controller.lib',out/'controller.lib')
    (out/'channel.json').write_text(json.dumps(record,indent=2)+'\n')
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for key in ('src','fits','out'):p.add_argument(key,type=Path)
    p.add_argument('--method',choices=['gear','damped'],default='gear');build(**vars(p.parse_args()))
