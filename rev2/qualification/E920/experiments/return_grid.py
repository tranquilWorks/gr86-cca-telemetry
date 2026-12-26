"""Re-extract the split source, ground, feed and sense on trial and issued designs.

Use the issued foil solver and the terminal meshes of input_sensorac and
port_cold. Export the full reciprocal matrix. Every value is in milliohms.
"""
from pathlib import Path
import argparse
import csv
import json
import subprocess
import sys
from tempfile import TemporaryDirectory

BASE = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(BASE/'buck'), str(BASE/'design')]
from foil import resistance, box
from input_sensorac import NETWORKS

# temperature, corner, line factor, thickness factor, offset, pitch factor
CASES = {
    'nominal': (100, False, 1., 1., 0., 1.),
    'thin': (125, True, .8, 1., .25, 1.),
    'fine': (125, True, .8, 1., .5, .8),
    'wide': (-40, False, 1.2, 1.2, 0., 1.),
    'grid': (-40, False, 1.2, 1.2, .5, .8),
}
FOOT = 'SENSOR_DUMP_FOOT'


def solves(b, mode, solver):
    temp, hot, scale, thick, offset, factor = CASES[mode]
    if scale > 1:
        b = dict(b, t=[dict(t, w=t['w']*scale) for t in b['t']])
    networks = ((FOOT, 'Q1402.2', 'R1410.1 R1411.1 R1404.2', .03),
                ('EXC_FB', 'U1401.5', 'C1409.2 C1416.2 R1402.2 R1403.1', .04),
                ('EXC_DIV_TOP', 'R1401.2', 'R1402.1', .03),
                ('EXC_DIV_BOT', 'R1403.2', 'R1404.1', .03), *NETWORKS)
    issued = len(b['fp']) == 504
    array = len(b['fp']) == 509
    if issued:
        networks = networks[1:]
    for net, ref, pins, pitch in networks:
        if issued and net == 'EXC_FB':
            pins = pins.replace('C1416.2 ', '')
        if array and net == 'EXC_FB':
            pins += ' C1417.2 C1418.2'
        # Keep all of the original output terminals. Replace only Q1402.S
        # on the ground network. Include both returns and the Cff pads.
        if net == 'GND':
            assert pins.startswith('Q1402.2 ')
            if issued:
                pins += ' R1404.2'
            else:
                pins = pins.replace('Q1402.2 ', 'R1410.2 R1411.2 ')
            pins += ' U1401.4 U1401.10 U1401.15'
        if net == 'SENSOR_REG':
            sense = ['R1401.1', 'C1409.1']
            if not issued:
                sense.append('C1416.1')
            if array:
                sense.extend(['C1417.1','C1418.1'])
            pins = ' '.join(dict.fromkeys(pins.split() + sense))
        assert len(set(pins.split())) == len(pins.split())
        ends = pins.split()
        h = round(pitch*factor, 6)
        print(mode, net, len(ends), h, flush=True)
        more = {'clip': box(2., -9., 95., 94.)} if net == 'GND' else {}
        q, info = resistance(solver, b, net, ref, ends, h=h, temp=temp,
                             corner=hot, stack='7628B' if hot else 'nominal',
                             offset=offset, track_width=min(1., scale), **more)
        for i, pin in enumerate(ends):
            for j, other in enumerate(ends):
                yield (mode, net, ref, pin, other, h, scale, thick, offset, temp,
                       f'{q[i,j]/thick:.12g}', int(info[i,0]), f'{info[i,1]:.10g}')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('geometry', type=Path)
    p.add_argument('corner', choices=CASES)
    p.add_argument('output', type=Path)
    args = p.parse_args()
    if not __debug__ or BASE in args.output.resolve().parents:
        raise SystemExit('Use scratch storage outside E920 with assertions enabled')
    b = json.loads(args.geometry.read_bytes())
    assert (len(b['fp']), len(b['v']), len(b['t'])) in ((507,907,5013),(509,907,5016),(504,903,4994))
    with TemporaryDirectory() as td:
        solver = Path(td)/'foil'
        subprocess.run(['g++', '-O3', '-std=c++17', '-ffp-contract=off',
                        str(BASE/'design/foil.cpp'), '-o', solver], check=True)
        with args.output.open('x', newline='') as f:
            writer = csv.writer(f, lineterminator='\n')
            writer.writerow('case net source pin other mesh_mm width vertical offset T_C transfer_mOhm iterations err_A'.split())
            writer.writerows(solves(b, args.corner, solver))


if __name__ == '__main__':
    main()
