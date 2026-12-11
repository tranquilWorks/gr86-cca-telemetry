"""Connect the controller's bootstrap rectifier to the protected auxiliary output."""
import argparse
import hashlib
import json
import shutil
from pathlib import Path

def build(source, destination, resistance, inductance):
    original = (source / 'trial.cir').read_text()
    old = 'Dexternal_boot vcc bst dout'
    assert original.count(old) == 1
    circuit = original.replace(old, '\n'.join([
        'Dexternal_boot auxreg boot_rectified dout',
        f'Rexternal_boot boot_rectified boot_land {resistance:g}',
        f'Lexternal_boot boot_land bst {inductance:g}n',
    ]))
    destination.mkdir(parents=True, exist_ok=True)
    (destination / 'trial.cir').write_text(circuit)
    shutil.copyfile(source / 'vendor.lib', destination / 'vendor.lib')
    report = dict(source_sha256=hashlib.sha256(original.encode()).hexdigest(),
                  deck_sha256=hashlib.sha256(circuit.encode()).hexdigest(),
                  charging_resistance_ohm=resistance, charging_inductance_nH=inductance)
    (destination / 'binding.json').write_text(json.dumps(report, indent=2) + '\n')

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('destination', type=Path)
    parser.add_argument('resistance', type=float)
    parser.add_argument('inductance', type=float)
    build(**vars(parser.parse_args()))
