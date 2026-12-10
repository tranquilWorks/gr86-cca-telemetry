"""Screen a proposed damped output bank and precision feedback network against the issued inputs."""
import argparse
import csv
import hashlib
import json
import re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from issued import FIELDS, HASHES, fixture, simulate
from native import read, verify
from rail_corners import apply_dc


def replace_value(deck, name, new_value):
    pattern = r'(?m)^(' + name + r' \S+ \S+) [^\n]+'
    deck, count = re.subn(pattern, lambda match: f'{match[1]} {new_value}', deck)
    if count != 1:
        raise ValueError(f'Expected one {name}, found {count}')
    return deck


def proposed(parts, row, extrema, trim, ilim):
    parts = parts.copy()
    for ref, new_value in [('R130', str(ilim)+'R'), ('R140', '2.2k'), ('R143', '10k'), ('C131', '220u'), ('C148', '220u')]:
        parts[ref] = (new_value, *parts[ref][1:])
    deck, stop, clock, zener = fixture(parts, row)
    cold = float(row['reference_V']) < 1.2
    deck = apply_dc(deck, parts, 'cold' if cold else 'hot', extrema)
    sign = -1 if cold else 1
    upper = 1 / (1 / (4680 * (1 + .0006 * sign)) + 1 / (trim * (1 + .004125 * sign)))
    lower = 2490 * (1 - .0006 * sign) / 3
    deck = replace_value(deck, 'Rauxupper', upper)
    deck = replace_value(deck, 'Rauxlower', lower)
    deck = replace_value(deck, 'Ccer', 88e-6 * float(row['C_fraction']))
    deck = deck.replace('Rpoly rail ', 'Rdamping rail polyfeed .022\nRpoly polyfeed ')
    deck = deck.replace('Rpoly2 rail ', 'Rpoly2 polyfeed ')
    return deck, stop, clock, zener


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for field in ('xml', 'contract', 'issued_directory', 'dc_extrema', 'work'):
        parser.add_argument(field, type=Path)
    parser.add_argument('--spice', default='ngspice')
    parser.add_argument('--jobs', type=int, default=8)
    parser.add_argument('--trim', type=int, default=63400)
    parser.add_argument('--ilim', type=int, default=523)
    parser.add_argument('--stride', type=int, default=1)
    args = parser.parse_args()
    parts = read(args.xml)
    verify(parts, json.loads(args.contract.read_text()))
    with args.dc_extrema.open() as handle:
        extrema = list(csv.DictReader(handle))
    cases = {}
    index = []
    for source, expected in HASHES.items():
        path = args.issued_directory / (source + '.csv')
        if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
            raise ValueError(source)
        with path.open() as handle:
            for number, row in enumerate(csv.DictReader(handle), 1):
                if number % args.stride and number not in (10, 110, 211, 1654, 2506, 3425):
                    continue
                trial = proposed(parts, row, extrema, args.trim, args.ilim)
                key = hashlib.sha256(trial[0].encode()).hexdigest()
                cases[key] = trial
                index.append([source, number, row['bank_start'], key])
    print(len(index), 'rows;', len(cases), 'distinct decks', flush=True)
    args.work.mkdir(exist_ok=True, parents=True)
    with ThreadPoolExecutor(args.jobs) as pool:
        results = dict(pool.map(lambda item: simulate(item, args), cases.items()))
    with (args.work / 'issued.csv').open('w') as handle:
        writer = csv.writer(handle, lineterminator='\n')
        writer.writerow(['source', 'source_row', 'bank', 'deck_sha256', 'solve', *FIELDS, 'averaged_screen'])
        writer.writerows(row + results[row[-1]] for row in index)
