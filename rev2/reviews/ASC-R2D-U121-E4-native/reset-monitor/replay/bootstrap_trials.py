"""Measure a local bootstrap capacitor and optional asymmetric gate slew on the powered regulator."""
import argparse
import hashlib
import json
import re
import shutil
from pathlib import Path

def build(a):
    a.out.mkdir(parents=True, exist_ok=True)
    src = a.src / 'trial.cir'
    deck = src.read_text()
    def change(pattern, replacement):
        nonlocal deck
        deck, n = re.subn(pattern, lambda _: replacement, deck, flags=re.M)
        if n != 1:
            raise ValueError(pattern)
    change(r'^Rboot_damp .*$', f'Rboot_damp bst damp_land {a.esr}')
    change(r'^Lboot_damp .*$', f'Lboot_damp damp_land damp_cap {a.nh}n')
    change(r'^Cboot_damp .*$', f'Cboot_damp damp_cap sw {a.nf}n IC=6.7')
    change(r'\([0-9.]+-v\(auxreg\)\)/\.5',f'({a.bias}-v(auxreg))/.5')
    deck = re.sub(r'^(Cauxreserve .* IC=)[0-9.]+$',lambda m:m[1]+str(a.bias),deck,flags=re.M)
    old, = re.findall(r'^Rgh ho gh (\S+)$',deck,re.M)
    gate = [f'Rexternal_high ho highgatepad {a.rg}', f'Rgh highgatepad gh {old}']
    if a.freewheel:
        gate += ['Dhoff highgatepad offpath dout','Lhoff offpath offland 2n','Rhoff offland ho 0.68']
    change(r'^Rgh ho gh \S+$','\n'.join(gate))
    if a.diode_nh:
        change(r'^Drelease padgate diode_k dout$',f'Drelease padgate die_cathode dout\nLdischarge die_cathode discharge_land {a.diode_nh}n\nRdischarge discharge_land diode_k {a.diode_ohm}')
    if a.clock=='high':
        change(r'^Vsync .*$', 'Vsync sync 0 3.3')
    extra=' v(highgatepad,sw)'+(' v(padgate,die_cathode)' if a.diode_nh else '')
    deck='\n'.join(line+extra if line.startswith(('.save ','wrdata ')) else line for line in deck.splitlines())+'\n'
    (a.out/'trial.cir').write_text(deck)
    shutil.copyfile(a.src/'vendor.lib',a.out/'vendor.lib')
    meta={k:v for k,v in vars(a).items() if k not in ('src','out')}
    meta.update(source_sha256=hashlib.sha256(src.read_bytes()).hexdigest(),sha256=hashlib.sha256(deck.encode()).hexdigest())
    (a.out/'binding.json').write_text(json.dumps(meta,indent=2)+'\n')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for s in ('src','out'):p.add_argument(s,type=Path)
    for s in ('nf','esr','nh','rg','bias','diode-nh'):p.add_argument('--'+s,type=float,required=True)
    p.add_argument('--diode-ohm',type=float,default=.07)
    p.add_argument('--freewheel',action='store_true')
    p.add_argument('--clock',choices=['high','locked'],required=True)
    build(p.parse_args())
