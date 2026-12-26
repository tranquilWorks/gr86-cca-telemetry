"""Independent 256 oil-port analysis. All results carry HOLD status."""
from pathlib import Path
import argparse
import csv
import hashlib
from io import StringIO
import math
import os
import subprocess
import sys

if not __debug__:
    raise SystemExit('Assertions must be enabled')
sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
E = HERE.parent
sys.path.insert(0, str(E / 'auxiliary'))

import bleed
import conditions
import four_site
import gain
import ground
import pmgate
import rectifier
import selected
import square

DEPS = (
    'cad/GR86_Rev1.kicad_pcb parts.json checks/native.xml '
    'buck/sensor-oil-charge-HOLD.csv buck/watch-stroke-HOLD.csv '
    'buck/watch-warm-HOLD.csv buck/watch-bleed-HOLD.csv buck/input_sensor_control.py '
    'checks/oil-span-HOLD.csv checks/oil-shunt-signs-HOLD.csv '
    'auxiliary/oil-paired-HOLD.csv auxiliary/oil_ratio.py auxiliary/oil_decay.py '
    'auxiliary/oil_launch.py auxiliary/board_readback.py auxiliary/run_quartets.py '
    '../E912/checks/sensors/oil-wiring.csv.gz '
    'design/foil.cpp design/foil.py design/metrology.py design/fit_budget.py '
    'design/probe.py ../E912/tools/analog.py '
    'oil_study/oil-ground-0.1.csv oil_study/oil-ground-0.115.csv '
    'oil_study/oil-ground-0.125.csv oil_study/oil-ground-0.135.csv '
    'tools/bench.py tools/native_stage.py operator/product.py operator/fit_limits.py '
    'inspection/binding-HOLD.json images/cca_telemetry.ino.bin '
    'firmware-source/firmware/rev1/SOURCE_MANIFEST.json '
    '../E9/station/trim.py ../E9/station/host/commands.cpp '
    'oil_study/four_site.py oil_study/fitted.py oil_study/fitted_limit.py oil_study/gain.py '
    'oil_study/station_trials.py oil_study/station-HOLD.csv'
).split()


def records(relative):
    with (E / relative).open(newline='') as f:
        return list(csv.DictReader(f))


def cell(value):
    if isinstance(value, float):
        assert math.isfinite(value), value
        return format(value, '.10g')
    return str(value)


def validate_charge(emit):
    rows = []
    for name, size in (('stroke',1440), ('warm',2304)):
        plate = [r for r in records('buck/watch-'+name+'-HOLD.csv') if r['design']=='True']
        assert len(plate)==size
        fb = ([float(r['Vout'])-float(r['Vff']) for r in plate] if name=='stroke'
              else [float(r['before_fb']) for r in plate])
        rows.append(dict(name=name, cases=len(plate), min_V=min(fb), max_V=max(fb),
                         mean_V=sum(fb)/len(fb), upper_V=.037, spare_mV=1000*(.037-max(fb))))
        assert max(fb) < .037, rows[-1]
    emit('trace', rows)


def run():
    ap = argparse.ArgumentParser(description=__doc__)
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument('--quick', action='store_true', help='replay all but station compilation and mesh generation')
    mode.add_argument('--full', action='store_true', help='include compiled station cases')
    ap.add_argument('--ground', action='store_true', help='also rebuild the four large ground meshes')
    ap.add_argument('--write', action='store_true', help='only in a disposable copy, with --full')
    args = ap.parse_args()
    if args.write and not args.full:
        ap.error('--write requires --full')
    def write_or_compare(file, raw):
        if args.write:
            file.write_bytes(raw)
        else:
            assert file.read_bytes()==raw, file.name
    def manifest():
        return ''.join(hashlib.sha256((E / ref).read_bytes()).hexdigest()+'  '+ref+'\n'
                       for ref in sorted(DEPS)).encode()
    pin = HERE / 'inputs.sha256'
    if not args.write:
        write_or_compare(pin, manifest())
    counts = {}
    def emit(name, data):
        rows = list(data)
        assert name not in counts and rows, name
        counts[name] = len(rows)
        fields = list(rows[0])
        out = StringIO(newline='')
        table = csv.writer(out, lineterminator='\n')
        table.writerow(fields)
        for row in rows:
            assert list(row)==fields, (name, row)
            table.writerow([cell(row[k]) for k in fields])
        write_or_compare(HERE / (name+'-HOLD.csv'), out.getvalue().encode())
        print(name, counts[name], flush=True)
    if args.ground:
        flags=['--write'] if args.write else []
        subprocess.run([os.environ.get('CAM',sys.executable), '-B', str(HERE / 'reextract.py'), *flags], check=True)
    validate_charge(emit)
    bleed.summarize(emit, records)
    bleed.pulse(emit)
    pmgate.evaluate(emit, records)
    gain.compare(emit)
    ground.summary(emit)
    square.sweeps(emit)
    rectifier.generate(emit)
    gain.search(emit)
    selected.check_legs(emit)
    selected.paired(emit)
    selected.dynamics(emit)
    conditions.surface(emit, selected.thermal(emit))
    selected.permitted(emit)
    four_site.compare(emit)
    if args.full:
        from station_trials import station
        station(emit)
    write_or_compare(pin, manifest())
    expected = set(counts) | {'station'}
    assert expected == {f.name[:-9] for f in HERE.glob('*-HOLD.csv')}
    print('Oil circuit and alternatives. HOLD.', len(counts), sum(counts.values()))


if __name__=='__main__':
    run()
