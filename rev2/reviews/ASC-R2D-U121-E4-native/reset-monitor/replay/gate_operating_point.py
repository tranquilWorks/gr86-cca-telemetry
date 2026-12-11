"""Set line, clock and load on a bound gate-driver fixture before solver replay."""
import argparse
import hashlib
import json
import re
from pathlib import Path
from shutil import copyfile

def bind(src, dest, line, load, clock):
    original = (src / 'trial.cir').read_text()
    clocks = {'locked': 'PULSE(0 3.3 1u 2n 2n 588n 1.17994u)', 'high': '3.3', 'low': '0'}
    substitutions = [
        (r'^Vline in 0 \S+$', f'Vline in 0 {line:g}'),
        (r'^Bload rail 0 I=\{[.\d]+\*', f'Bload rail 0 I={{{load:g}*'),
        (r'^(Lcoil sw winding \S+ IC=)\S+', lambda m: m[1] + f'{load:g}'),
        (r'^Vsync sync 0 .+$', 'Vsync sync 0 ' + clocks[clock]),
    ]
    deck = original
    for pattern, value in substitutions:
        deck, count = re.subn(pattern, value, deck, flags=re.M)
        if count != 1:
            raise ValueError(pattern)
    dest.mkdir(exist_ok=True, parents=True)
    (dest / 'trial.cir').write_text(deck)
    copyfile(src / 'vendor.lib', dest / 'vendor.lib')
    meta = dict(parent_sha256=hashlib.sha256(original.encode()).hexdigest(), line_V=line, load_A=load, clock=clock)
    (dest / 'operating-point.json').write_text(json.dumps(meta, indent=2) + '\n')

if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('src', type=Path)
    p.add_argument('dest', type=Path)
    p.add_argument('line', type=float)
    p.add_argument('load', type=float)
    p.add_argument('clock', choices=('locked', 'high', 'low'))
    bind(**vars(p.parse_args()))
