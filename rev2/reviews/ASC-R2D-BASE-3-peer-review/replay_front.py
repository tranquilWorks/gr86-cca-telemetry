"""Run from unpacked BASE-3-verification with NumPy and ngspice on PATH.
Print CSV. No writes to the release. Only the last group changes the design.
"""
import csv
from concurrent.futures import ProcessPoolExecutor
from itertools import product
import json
import os
from pathlib import Path
import sys

root = Path.cwd()
os.environ.update(json.loads((root / 'front/config.json').read_text()))
sys.path.insert(0, str(root / 'front'))
import full_input as model

original = model.make
directions = ('falling', 'rising')


def cases():
    # mV fall/rise refer to TPS3701 INA. R135 in kOhm. The duty model is unchanged.
    for d, floors in zip(directions, [(8.256, 8.257), (8.257, 8.258)]):
        for v in floors:
            yield 'control', 400, 405.5, 1500, 5, v, d, .99, .25
    for r, step, d in product((1500, 1515, 1534), (5, 1), directions):
        group = {1500:'nominal', 1515:'R135_plus_1pct',1534:'archived_corner'}[r]
        yield group, 400, 405.5, r, step, 8.26, d, .99, .25
    for v, d, step in product((8.20, 8.23, 8.25), directions, (5, 1.25)):
        yield 'min_hys', 400, 402, 1500, step, v, d, .99, .25
    for v, d in product((8.25, 8.254, 8.257), directions):
        yield 'R135_plus_1pct', 400, 405.5, 1515, 5, v, d, .99, .25
    for load, path in ((.85, .25), (.99, .025)):
        for v, d in product((8.20, 8.23, 8.25), directions):
            yield 'reduced_stress', 400, 402, 1500, 5, v, d, load, path
    # Exploration only. Keep the comparator at minimum hysteresis.
    for v, d in product((8.15, 8.20, 8.23, 8.25, 8.30, 8.40), directions):
        yield 'trial_only', 400, 402, 1200, 5, v, d, .99, .25


def run(job):
    label, fall, rise, r135, step, v, direction, load, path = job
    os.environ.update(INPUT_CAP_SCALE='0.5', FRONT_C134='10n', FRONT_C135='470p')
    if label == 'archived_corner':
        os.environ.update(INPUT_CAP_SCALE='0.35', FRONT_C134='10.13n', FRONT_C135='496p')
    def make(j):
        s = original(j)
        mods = [
            ('Vt=-.40275 Vh=.00275', f'Vt=-{(rise+fall)/2000:.9g} Vh={(rise-fall)/2000:.9g}'),
            ('R135 RELEASE SENSE 1.5Meg', f'R135 RELEASE SENSE {r135}k'),
            ('.tran 5u 200m 0 5u', f'.tran {step}u 200m 0 {step}u'),
        ]
        for before, after in mods:
            assert s.count(before) == 1, before
            s = s.replace(before, after)
        return s
    model.make = make
    result = model.one((v, load, path, 1, direction))
    return dict(group=label, fall_mV=fall, rise_mV=rise, R135_kohm=r135, max_step_us=step,
                cap_scale=os.environ['INPUT_CAP_SCALE'], C134=os.environ['FRONT_C134'],
                C135=os.environ['FRONT_C135'], **result)


if __name__ == '__main__':
    with ProcessPoolExecutor(4) as pool:
        for i, row in enumerate(pool.map(run, cases())):
            if not i:
                writer = csv.DictWriter(sys.stdout, row, lineterminator='\n')
                writer.writeheader()
            writer.writerow(row)
            sys.stdout.flush()
