"""Integrate simultaneous forward MOSFET current over the same complete cycles used for channel power."""
import argparse
import csv
import json
from pathlib import Path
import numpy as np


def measure(folder):
    with (folder / 'closed.dat').open() as wave:
        names = wave.readline().split()
        fields = ['time', '@mupper[id]', '@mlower[id]', 'v(vin,sw)', 'v(sw,ls)']
        t, high, low, drop_high, drop_low = np.loadtxt(wave, usecols=[names.index(k) for k in fields], unpack=True)
    shared = np.maximum(0, np.minimum(high, low))
    watts = shared * (drop_high + drop_low)
    total = high * drop_high + low * drop_low
    energy = paired = duration = peak = 0.
    with (folder / 'cycles.csv').open() as src:
        cycles = list(csv.DictReader(src))
    for cycle in cycles:
        begin = float(cycle['start_us']) * 1e-6
        end = begin + float(cycle['period_ns']) * 1e-9
        if begin < t[0] or end > t[-1]:
            raise ValueError('incomplete cycle')
        samples = np.r_[begin, t[(t > begin) & (t < end)], end]
        energy += np.trapezoid(np.interp(samples, t, watts), samples)
        paired += np.trapezoid(np.interp(samples, t, total), samples)
        peak = max(peak, np.interp(samples, t, shared).max())
        duration += end - begin
    return dict(cycles=len(cycles), duration_us=duration*1e6, pair_W=paired/duration,
                simultaneous_W=energy/duration, peak_simultaneous_A=peak)


def run(root, output):
    rows = []
    for file in sorted(root.glob('*/*/*/result.json')):
        case = json.loads(file.read_text())
        if case['solve'] != 'measured':
            continue
        folder = file.parent
        rows.append(dict(run=folder.parent.parent.name, group=folder.parent.name, case=folder.name,
                         deck_sha256=case['deck_sha256'], **measure(folder)))
    if not rows:
        raise ValueError('no measured cases')
    with output.open('w') as out:
        writer = csv.DictWriter(out, fieldnames=list(rows[0]), lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)

if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('root', type=Path)
    cli.add_argument('output', type=Path)
    args = cli.parse_args()
    run(args.root, args.output)
