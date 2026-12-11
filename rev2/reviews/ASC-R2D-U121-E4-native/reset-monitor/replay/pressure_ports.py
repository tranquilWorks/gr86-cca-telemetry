"""Evaluate the issued ratiometric oil-pressure budget on a routed PCB."""
import argparse
import csv
from itertools import product
from pathlib import Path


def calculate(ports, voltage_floor):
    # Use the worst connector voltage across the whole dynamic sweep as the
    # input to the static ratio at every port. The reference senses R507.2.
    for port in ports:
        drops = [0.075 * float(port[key]) for key in ('positive_branch_ohm','ground_ohm')]
        sense = voltage_floor + sum(drops)
        for loom, psi, ground_share in product((.095/.075, .24, .20), range(0,151,25), (0,.5,1)):
            drop = .075 * loom
            output_ratio = .1 + .8 * psi / 150
            remote = voltage_floor - drop
            ratio = (drops[1] + drop*ground_share + output_ratio*remote) / sense
            error = (ratio-.1)*150/.8 - psi
            yield dict(port=port['port'], loom_loop_ohm=loom, psi=psi, ground_share=ground_share,
                       remote_V=remote, electrical_error_psi=error, total_bound_psi=abs(error)+2.,
                       within_proposed_3psi=abs(error)+2. <= 3.)


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    for label in ('ports','sensor','output'):
        cli.add_argument(label,type=Path)
    args=cli.parse_args()
    with args.sensor.open() as file:
        floor=min(float(r['low_V']) for r in csv.DictReader(file))
    with args.ports.open() as file:
        data=list(calculate(csv.DictReader(file),floor))
    with args.output.open('w') as file:
        writer=csv.DictWriter(file,fieldnames=data[0],lineterminator='\n')
        writer.writeheader()
        writer.writerows(data)
