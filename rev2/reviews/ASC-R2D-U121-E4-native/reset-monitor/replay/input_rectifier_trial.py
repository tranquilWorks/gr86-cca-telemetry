"""Add a forward-regulating input MOSFET alongside D124 to screen the lost headroom."""
import argparse,hashlib,json,shutil
from pathlib import Path
def bind(src,out,resistance,drop):
    old=(src/'trial.cir').read_text()
    name='Dblock sensed vin stblock'
    assert old.count(name)==1
    block=f'''{name}
* Powered operating case only. A finite-bandwidth conductance represents the active pass path.
* The fitted Schottky remains available before the MOSFET is enhanced.
Brect_desired cmdrect 0 V={{.5+.5*tanh((v(sensed,vin)-{drop:g})/.006)}}
Rrect_cmd cmdrect rect_cmd 1k
Crect_cmd rect_cmd 0 2.885n IC=.5
Brect_usable gate_ok 0 V={{(.5+.5*tanh((v(sensed)-3.2)/.1))*(.5+.5*tanh((v(sensed,vin)+.011)/.004))}}
Brect_pass sensed vin I={{v(sensed,vin)*v(rect_cmd)*v(gate_ok)/{resistance:g}}}
Irect_bias sensed 0 80u
Crect_ds sensed vin 180p'''
    deck=old.replace(name,block);out.mkdir(parents=True,exist_ok=True)
    (out/'trial.cir').write_text(deck);shutil.copyfile(src/'vendor.lib',out/'vendor.lib')
    (out/'rectifier.json').write_text(json.dumps(dict(parent_sha256=hashlib.sha256(old.encode()).hexdigest(),deck_sha256=hashlib.sha256(deck.encode()).hexdigest(),resistance_ohm=resistance,forward_target_V=drop,controller='LM74700-Q1',FET='BUK7Y12-100E',source='prepowered behavioral forward mode'),indent=2)+'\n')
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('src',type=Path);p.add_argument('out',type=Path);p.add_argument('resistance',type=float);p.add_argument('drop',type=float);bind(**vars(p.parse_args()))
