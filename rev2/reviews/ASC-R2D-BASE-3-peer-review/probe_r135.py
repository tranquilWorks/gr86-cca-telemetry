"""Exploratory protected-feed screen. Use the issued tools/system.cpp as ./system."""
from concurrent.futures import ThreadPoolExecutor
from itertools import product
import csv
import os
from pathlib import Path
import sys
from threading import local

root = Path.cwd()
os.environ['ISSUED_CASES'] = str(root / 'issued')
sys.path.insert(0, str(root / 'tools'))
sys.argv[1:] = ['board', str(root / 'system'), 'unused']
import edge_dips as dip

original = dip.conditions
state = local()


def conditions(row, corner):
    c, env = original(row, corner)
    env.update(state.override)
    return c, env


dip.conditions = conditions


def run(case):
    trial_k, extreme, corner, source, floor = case
    # Two independent envelopes, not implied joint probability or guaranteed timing.
    high = extreme == 'latest_start'
    z = 1 if high else -1
    state.override = dict(
        R135_OHM=str(trial_k * 1000 * (1-.0225)),
        R132_OHM=str(2200 * (1+z*.004125)),
        R133_OHM=str(180000 * (1+z*.004125)),
        R134_OHM=str(10000 * (1-z*.004125)),
        CMP_RISE='.413' if high else '.400', CMP_FALL='.403' if high else '.397',
        CMP_BIAS_NA=str(z*25), CMP_VOL='0', CMP_IQ_UA='11',
    )
    r = dip.run((0, source, floor, 1, .99, corner), timestep=2.5)
    return dict(trial_kohm=trial_k, sweep=extreme, **{k:r[k] for k in (
        'corner', 'start_V','floor_V','starts','resets','hold_state','hold_min_V',
        'hold_max_V','hold_pin_min_V','hold_pin_max_V','min_cycle_ripple_mV','restored_ok','pass_case')})


if __name__ == '__main__':
    cases = [(k, bound, temp, start, floor)
        for k, temp in product((1500,1300,1200,1100), ('hot', 'fast'))
        for bound, start, floors in [('latest_start',8,(8,6.5)),('lowest_stop',13.5,(6.5,6.60,6.65,6.7,6.75,6.80))]
        for floor in floors]
    with ThreadPoolExecutor(6) as pool:
        for n, record in enumerate(pool.map(run, cases)):
            if not n:
                w = csv.DictWriter(sys.stdout, record, lineterminator='\n')
                w.writeheader()
            w.writerow(record)
            sys.stdout.flush()
