"""Recompute the rail, reservoir and receiver impedance matrices for a chosen etch and barrel tolerance."""
import argparse
import csv
import json
from pathlib import Path
from rail_transfer import solve


def run(args):
    geometry = json.loads((args.board / 'geometry.json').read_text())
    pads = json.loads((args.board / 'pads.json').read_text())
    outputs = {
        'dc-transfer.csv': [('+5V', 'R128.2'), ('5V_SOURCE', 'R142.4')],
        'bank-transfer.csv': [('5V_BANK_A', 'R174.2'), ('5V_BANK_B', 'R175.2')],
        'downstream.csv': [('3V3_ISO_IN', 'R151.2'), ('3V3_VIN', 'U152.9'), ('GPS_5V_IN', 'R401.2')],
    }
    if args.include_input:
        outputs['input-transfer.csv'] = [('5V_VIN_BLOCKED', 'D124.1')]
    args.output.mkdir(parents=True, exist_ok=True)
    for filename, rails in outputs.items():
        rows = []
        for net, source in rails:
            transfer, disconnected = solve(geometry, pads, net, source, args.hot_width_fraction, args.hot_plating_mm)
            if disconnected:
                raise ValueError(f'{net} has disconnected terminals {disconnected}')
            rows.extend(transfer)
        with (args.output / filename).open('w') as out:
            writer = csv.DictWriter(out, fieldnames=list(rows[0]), lineterminator='\n')
            writer.writeheader()
            writer.writerows(rows)

if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('board', type=Path)
    cli.add_argument('output', type=Path)
    cli.add_argument('--include-input', action='store_true')
    cli.add_argument('--hot-width-fraction', type=float, required=True)
    cli.add_argument('--hot-plating-mm', type=float, required=True)
    run(cli.parse_args())
