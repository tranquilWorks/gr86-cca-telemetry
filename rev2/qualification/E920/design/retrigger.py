"""Challenge recovery when U1404 crosses its falling threshold more than once.

Use the loaded U154 deck, the issued field matrix and the separately bounded
return motion. No output-pulse filtering credit. This test prices downstream
consequences, leaving actual hysteresis and output latency as measurements.
"""
import argparse
import csv
from itertools import product
import json
from math import isfinite
import os
from pathlib import Path
import re
import subprocess
import tempfile
from threshold import E, DECK, FIELDS, circuit, seal, encode, sha256

HYST = E / 'auxiliary/RUN-hysteresis-HOLD.csv'
OUT = E / 'checks/si/reset-retrigger-HOLD.csv'
REPORT = OUT.with_suffix('.json')
OFFSETS = (2., 8., 20., 50., 100., 250.)
STEPS = (10., 2.5)
# Threshold limits in V relative to U1404.2. A positive 80 mV offset in
# the adverse deck means a .4096 V trace can trip a .4896 V threshold.
FALL, RISE = .4896 - .080, .490 - .080
SECURE = .4704 - .080 - .100
# Active removal after reaching secure overdrive. Both are allocations.
COMP, MR_TO_OFF = 2., 4.1
RELEASE_US = 12000.


def challenges():
    with FIELDS.open(newline='') as f:
        rows = {r['stack']:r for r in csv.DictReader(f) if r['revision']=='issued'}
    assert len(rows) == 17
    # Include same-sign injection from the output as a hostile independent
    # launch. The normal falling transition on RUN_OK aids shutdown.
    for mode in ('fine', 'flood wall'):
        r = rows[mode]
        mutual = sum(float(r[key + '_fF']) for key in ('UART0_RX', 'ESP_EN', 'RUN_OK')) * .001
        assert .003 < mutual < .040
        yield mode, mutual, 26.46 + float(r['RUN_DIV_fF']) * .001


def offsets():
    with HYST.open(newline='') as f:
        by = {r['material']:r for r in csv.DictReader(f)
              if float(r['C_pF']) == 26.46 and r['motion'] == '5mV-50mV-50nA'
              and float(r['per_endpoint_error_mV']) == .25}
    assert len(by) == 3
    # Deliberately apply the *entire* peak-to-peak excursion in one
    # direction throughout shutdown. Do not infer the observed board has a
    # constant displacement. Even the 4 x .25 mV observation debit is kept.
    for material in ('air', 'flood', 'extra'):
        for kind, key in [('pair', 'measured_gap_must_exceed_mV'),
                          ('independent', 'independent_gap_mV')]:
            yield material + '_' + kind, float(by[material][key]) * .001


def netlist(case, rg, cgd, total, mutual, age, dt, trigger, limits):
    body = circuit(True,case,rg,cgd,total,mutual,None,dt).split('.meas')[0]
    if age == 5.:
        assert body.count('458250.0') == 1
        body = body.replace('458250.0', '446500.0')
    if trigger is not None:
        # 8 full-swing simultaneous 2 ns edges in the wrong direction,
        # 20 MHz repetition. No idle cable or fixture shutdown credit.
        assert body.count('Vaggressor step 0 0') == 1
        body = body.replace('Vaggressor step 0 0',
                            f'Vaggressor step 0 PULSE(0 3.49 {trigger:.9f}u 2n 2n 23n 50n 8)')
        body += f'.meas tran peak MAX v(input{case}) FROM={trigger:.9f}u TO=140u\n'
    body += (f'.meas tran anchor WHEN v(raw{case})=2.523 FALL=1\n'
             f'.meas tran first WHEN v(input{case})={FALL:.8f} FALL=1\n'
             f'.meas tran last WHEN v(input{case})={FALL:.8f} FALL=LAST\n'
             f'.meas tran down WHEN v(input{case})={SECURE:.8f} FALL=LAST\n'
             f'.meas tran endv FIND v(input{case}) AT=149u\n')
    if trigger is None:
        # Earliest possible falling trip under a negative disturbance, then
        # the last time the opposite displacement can remove 100 mV OD.
        for k, shift in limits.items():
            body += (f'.meas tran a_{k} WHEN v(input{case})={FALL + shift:.10f} FALL=1\n'
                     f'.meas tran z_{k} WHEN v(input{case})={SECURE - shift:.10f} FALL=LAST\n')
    return body + f'.tran {dt:g}n 150u 0 {dt:g}n\n.end\n'


def simulate(path, body):
    (path / 'burst.cir').write_text(body)
    run = subprocess.run([os.environ.get('NGSPICE','ngspice'),'-n','-b','burst.cir'],
                         cwd=path, timeout=60, capture_output=True, text=True)
    keys = re.findall(r'^\.meas tran (\w+) ', body, re.M)
    out = [(k,float(v)) for k,v in re.findall(
        r'^(\w+)\s*=\s*([-+0-9.eE]+)',run.stdout,re.M) if k in keys]
    measured = dict(out)
    assert run.returncode == 0 and 'aborted' not in run.stderr + run.stdout, run.stderr[-500:]
    assert len(measured) == len(out) == len(keys), (keys, run.stderr[-500:],run.stdout[-900:])
    assert all(isfinite(x) for x in measured.values())
    return measured


def rows(work, saved=None):
    limits = dict(offsets())
    archive = iter(saved) if saved is not None else None
    for mode, mutual, lowest in challenges():
        for case, rg, cgd, total, age, dt in product((27,59), (-1,1), (100.,157.),
                                                    (lowest,52.54,78.5), (2.5,5.), STEPS):
            for lag in (0., *OFFSETS):
                if lag and (rg == 1 or age == 2.5): continue
                trigger = round(base + lag * .001, 9) if lag else None
                body = netlist(case,rg,cgd,total,mutual,age,dt,trigger,limits)
                keys = re.findall(r'^\.meas tran (\w+) ', body, re.M)
                if archive is None:
                    data = simulate(work,body)
                else:
                    stored = next(archive)
                    data = {k:float(stored[k]) for k in keys}
                assert set(keys) == data.keys() and all(isfinite(x) for x in data.values())
                assert 85.e-6 < data['anchor'] < data['first'] <= data['last'] < data['down'] < 149.e-6
                assert data['endv'] < SECURE
                # A hypothetical instant response followed by any number of
                # reversals. Charge the comparator delay even after the last.
                first, down = (data[k] * 1.e6 for k in ('first', 'down'))
                if not lag:
                    base = first
                    assert data['first'] == data['last']
                else:
                    assert first < trigger and abs(first - base) < .001
                result = dict(case=case, stack=mode, R164_sign=rg, Cgd_pF=cgd, total_pF=total,
                              R831_drift_pct=age, dt_ns=dt, offset_ns=lag,
                              trigger_us=trigger if lag else '', mutual_pF=mutual,
                              deck_sha256=sha256(body.encode()).hexdigest(),
                              guard_us=20.-COMP-MR_TO_OFF-(down-data['anchor']*1e6),
                              disable_before_rearm_us=RELEASE_US-(down-first+COMP+MR_TO_OFF),
                              recross=int(lag and data['peak'] >= RISE),
                              recross_at_typical_gap=int(lag and data['peak'] >= FALL+.020))
                for kind, shift in limits.items():
                    if not lag:
                        assert data['endv'] < SECURE - shift
                        assert data['a_'+kind] <= data['first'] and data['z_'+kind] >= data['down']
                        t = data['z_'+kind] * 1.e6
                        result[kind+'_guard_us'] = 20.-COMP-MR_TO_OFF-(t-data['anchor']*1e6)
                        result[kind+'_rearm_us'] = RELEASE_US-(t-data['a_'+kind]*1.e6+COMP+MR_TO_OFF)
                    else:
                        result[kind+'_guard_us'] = result[kind+'_rearm_us'] = ''
                # Store raw measured seconds exactly to ngspice precision.
                for k in ['anchor','first','last','down','endv','peak',
                          *(p+k for k in limits for p in ('a_', 'z_'))]:
                    result[k] = format(data[k], '.12g') if k in data else ''
                yield result
    if archive is not None: assert next(archive,None) is None


def summary(all_rows):
    assert len(all_rows) == 480
    primary = [r for r in all_rows if r['Cgd_pF'] == 100. and r['total_pF'] <= 52.54]
    def group(q):
        held = [r for r in q if not r['offset_ns']]
        pulsed = [r for r in q if r['offset_ns']]
        def result(k):
            m = min(r[k+'_guard_us'] for r in held)
            t = min(r[k+'_rearm_us'] for r in held)
            return dict(worst_guard_us=round(m,7), earliest_rearm_spare_us=round(t,7),
                        misses=sum(r[k+'_guard_us']<0. for r in held))
        return dict(rows=len(q), held=len(held), pulsed=len(pulsed),
                    recross=sum(r['recross'] for r in pulsed),
                    recross_at_typical_gap=sum(r['recross_at_typical_gap'] for r in pulsed),
                    worst_guard_us=round(min(r['guard_us'] for r in q),7),
                    earliest_rearm_spare_us=round(min(r['disable_before_rearm_us'] for r in q),7),
                    excursion={k:result(k) for k,_ in offsets()})
    data = dict(design=group(primary), extended=group(all_rows))
    a,b = data['design'],data['extended']
    assert a['recross'] > 0 and b['recross_at_typical_gap'] == 0
    assert b['worst_guard_us']>0. and b['earliest_rearm_spare_us']>11950.
    assert all(v['earliest_rearm_spare_us']>11950. for v in b['excursion'].values())
    for k in ('air_pair','air_independent','flood_pair'):
        assert b['excursion'][k]['worst_guard_us']>0.
    assert a['excursion']['flood_independent']['worst_guard_us'] > 0.
    assert b['excursion']['flood_independent']['misses'] > 0
    assert a['excursion']['extra_independent']['worst_guard_us'] < 0.
    pairs = {}
    changes = []
    for r in all_rows:
        key = tuple(r[k] for k in ('case','stack','R164_sign','Cgd_pF','total_pF','R831_drift_pct','offset_ns'))
        if r['dt_ns'] == 10.:
            assert key not in pairs
            pairs[key] = r
        else:
            prior = pairs.pop(key)
            for k in r:
                if k.endswith('_guard_us') or k=='guard_us':
                    if r[k] != '': changes.append(abs(r[k]-prior[k]))
    assert not pairs and max(changes) < .05
    data.update(max_refinement_delta_us=round(max(changes),7),
                shifts_mV={k:round(v*1e3,7) for k,v in offsets()},
                inputs={p.relative_to(E).as_posix():seal(p)
                        for p in (DECK,FIELDS,HYST,OUT,Path(__file__).resolve(),
                                  E/'design/threshold.py',E/'cad/GR86_Rev1.kicad_pcb')},
                status='HOLD')
    return data


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--simulate',action='store_true')
    p.add_argument('--write',action='store_true')
    a=p.parse_args()
    if not __debug__ or (a.write and not a.simulate):p.error('require assertions, write only with simulation')
    if a.simulate:
        with tempfile.TemporaryDirectory() as work:
            raw = encode(list(rows(Path(work))))
        if a.write:OUT.write_bytes(raw)
        assert OUT.read_bytes() == raw
    with OUT.open(newline='') as f:
        replay = list(rows(None,csv.DictReader(f)))
    assert OUT.read_bytes() == encode(replay)
    data = summary(replay)
    raw = json.dumps(data, sort_keys=True, indent=2, allow_nan=False)+'\n'
    if a.write:REPORT.write_text(raw)
    assert REPORT.read_text() == raw
    print('RUN retrigger and hostile repeated-motion tests', len(replay), data['extended']['recross'],
          'possible second crossings. Check actual loaded timings. Both lots HOLD.')


if __name__=='__main__':
    main()
