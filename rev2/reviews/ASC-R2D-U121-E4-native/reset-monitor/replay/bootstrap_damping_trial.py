"""Sweep the external controller bootstrap charging resistor on a bound gate circuit."""
import argparse
import hashlib
import json
import shutil
from pathlib import Path


def change(src, out, resistor, damp, scale):
    out.mkdir(parents=True, exist_ok=True)
    original = (src / 'trial.cir').read_text()
    deck = original
    for key, val in [('Rexternal_boot', resistor), ('Rboot_damp', damp)]:
        line, = [line for line in deck.splitlines() if line.startswith(key + ' ')]
        deck = deck.replace(line, line.rsplit(' ', 1)[0] + f' {val:g}')
    old, = [line for line in deck.splitlines() if line.startswith('Cboot_damp ')]
    cap = float(old.split()[3].removesuffix('n'))
    deck = deck.replace(old, old.replace(old.split()[3], f'{cap * scale:g}n'))
    (out / 'trial.cir').write_text(deck)
    shutil.copyfile(src / 'vendor.lib', out / 'vendor.lib')
    fields = dict(parent_sha256=hashlib.sha256(original.encode()).hexdigest(),
                  R191_ohm=resistor, local_series_ohm=damp, local_cap_scale=scale)
    (out / 'damping.json').write_text(json.dumps(fields, indent=2) + '\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ('src', 'out'):
        parser.add_argument(arg, type=Path)
    for arg in ('resistor', 'damp', 'scale'):
        parser.add_argument(arg, type=float)
    change(**vars(parser.parse_args()))
