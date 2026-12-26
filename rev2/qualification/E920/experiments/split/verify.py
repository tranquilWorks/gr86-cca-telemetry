"""Read-only audit of the fault-opening, routing and current alternatives."""
import argparse
import csv
from hashlib import sha256
from math import isfinite, isclose
from pathlib import Path
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from circuits import (HERE, ROOT, cut, rx, solve_cut, cut_plan, held_plan,
                      timing_plan, full, SPLITS, STUBS, MOVED)
from generate import encode
from limits import budgets, gate, aperture, wait_low, overview


def table(name):
    with (HERE/(name+'-HOLD.csv')).open(newline='') as stream:
        return list(csv.DictReader(stream))


def inputs():
    # Keep the upstream handover experiment separate. During assembly
    # the calling harness can supply these modules from its own mirror.
    rows = {}
    for file in ('cad/GR86_Rev1.kicad_pcb', 'checks/native.xml', 'parts.json',
                 'design/receive.py', rx.receive.DIVIDERS):
        rows[file] = ROOT/file
    for file in ('clock_line.py', 'clock_return.py', 'clock_gate.py', 'clock_route.py',
                 'drive_budget.py', 'copper-HOLD.csv', 'din-routes-HOLD.csv',
                 'clock-din-HOLD.csv', 'din-aperture-HOLD.csv', 'din-grid-HOLD.csv',
                 'din-decks-HOLD.csv', 'clock-charge-HOLD.csv', 'clock-bleed-HOLD.csv',
                 'monitor-combined-HOLD.csv'):
        rows['interlock/'+file] = ROOT/'interlock'/file
    for module in (cut, rx):
        source = Path(module.__file__).resolve()
        rows['experiments/'+source.name] = source
    for file in ('circuits.py','limits.py','generate.py','verify.py'):
        rows['experiments/split/'+file] = HERE/file
    for name in ('cuts','receive','held','overview','pads','gate','aperture','wait'):
        f = name+'-HOLD.csv'
        rows['experiments/split/'+f] = HERE/f
    assert not any(path.is_symlink() for path in rows.values())
    return ''.join(f'{sha256(path.read_bytes()).hexdigest()}  {key}\n'
                   for key,path in sorted(rows.items())).encode()


def exact(a, b, note):
    if str(a) == str(b):
        return
    x,y = float(a),float(b)
    assert isfinite(x) and isfinite(y)
    assert isclose(x,y,abs_tol=1e-8,rel_tol=2.e-9), (note,a,b)


def verify_fast(rows, plan):
    checked = set()
    for record, job in zip(rows,plan,strict=True):
        expected = solve_cut(job,write_wave=False)
        assert record['status']=='HOLD'
        for key,value in expected.items():
            exact(record[key],value,key)
        tag = (record['series'], record['deck'])
        assert tag not in checked
        checked.add(tag)
        f = lambda k: float(record[k])
        for period in ('break','held','clamped','floating','late'):
            level = f(period+'_mV')
            low = f(period+'_low_ns')
            high = f(period+'_peak_ns')
            assert 0. <= level <= 1000.*.375*(f('v')-.05)+1.e-6
            assert -1e-6-f('delay') <= low <= high <= 100.0001
            if level > 0.:
                rail = f('v')-.05
                middle = f(period+'_threshold_V')
                assert .25*rail - 1.e-7 <= middle - .0005*level
                assert middle + .0005*level <= .625*rail + 1.e-7
                assert high > low and f(period+'_quiet_ns')>=0.
            if period in ('floating','late') and not f('gap'):
                assert not level
        assert f('break_mV')+1e-6 >= f('held_mV')
        assert f('held_mV')+1e-6 >= max(f('clamped_mV'),f('floating_mV'))
        assert f('floating_mV')+1e-6 >= f('late_mV')
        assert f('settle_spare_ns')>0.
        if record['series']=='static-H':
            assert f('start_V')>3.4 and f('opened_V')>3.4
            # A static host does not force a static loaded socket as
            # conductance decays. Preserve the 4.5 ns load release.
            sag = abs(f('opened_V')-f('start_V'))
            assert sag < (.001 if f('delay')<=.25 else .010)
        if record['series']=='static-L':
            assert f('start_V')<.01 and not f('held_mV')


def timing(rows):
    refs=rx.originals()
    for r,(source,extra,witness,mode,step) in zip(rows,timing_plan(),strict=True):
        field,n,base,metric,prior,p,loads = refs[witness]
        assert r['status']=='HOLD' and (field,n)==(('setup',110),('hold',33))[witness]
        assert len(r['deck'])==64
        for k,value in dict(source_ohm=source,added_ohm=extra,loading=mode,
                           step_ps=step,check=field,case=n,position=base['record'],
                           former_spare_ns=base[field+'_spare_ns'],former_ns=prior).items():
            exact(r[k],value,k)
        added = .32 if extra else 0.
        exact(r['total_pF'],loads['clk_pF']+(added if mode=='as_loaded' else 0.),'total')
        exact(r['card_pF'],loads['clk_media_pF']-(added if mode=='same_total' else 0.),'card')
        adjusted = base[field+'_spare_ns'] + (float(r['now_ns'])-prior)*(-1. if field=='setup' else 1.)
        exact(r['new_spare_ns'],adjusted,field)
        assert adjusted>0.


def derived(edges, timing_rows):
    return dict(overview=list(overview(edges,timing_rows)), pads=list(budgets()),
                gate=list(gate()), aperture=list(aperture()), wait=list(wait_low()))


def boundaries(edges, held, data):
    assert len(edges)==302 and len(held)==48
    decisions=data['overview']
    assert len(decisions)==len(SPLITS)+len(STUBS)*len(MOVED)
    assert all(q['post0_mV']>0 and q['post30_mV']>0 for q in decisions)
    base, = (q for q in decisions if q['series']=='as_routed' and q['extra_ohm']==0)
    assert 431.<base['post30_mV']<432. and base['coasting_late_mV']>301.
    assert 436.<base['static_post_mV']<437.
    assert all(q['late30_mV']>17. for q in decisions)
    lead = [q for q in decisions if q['series']=='as_routed' and q['extra_ohm']>0.]
    best = min(lead,key=lambda q:q['post30_mV'])
    assert (best['R807_ohm'],best['extra_ohm'])==(36.,43.)
    assert best['post30_mV']>119. and best['setupSameCard_ns']<.16
    assert min(q['port_min_V'] for q in decisions)<-.4
    assert max(q['port_max_V'] for q in decisions)>3.87
    dc = [q for q in held if float(q['damp'])==0.]
    assert len(dc)==12
    # Delayed conductance can reverse the nominal result. Preserve both
    # outcomes even where every case clears the independent 80 ns check.
    assert max(float(q['held_mV']) for q in dc)>600.
    assert min(float(q['held_mV']) for q in dc)==0.
    refined = [q for q in dc if q['ps']=='1.25']
    assert len(refined)==1 and 438.<float(refined[0]['held_mV'])<439.
    for q in held:
        if float(q['damp'])>=39.:
            assert not float(q['held_mV'])
    primary = [q for q in data['pads'] if q['tcr_ppm_K']==5 and q['upper_MHz']==20.1]
    assert len(primary)==4
    assert all((q['above20_uA']>0.)==(q['added_pad_pF']==0.) for q in primary)
    assert min(q['veto_spare_uA'] for q in primary)>20.
    assert max(q['remaining_uA'] for q in data['gate'] if q['MHz']==20.1)<0.
    assert all(q['primary_1300_ns']<0. for q in data['wait'] if q['nominal_MHz']==.32)
    aperture={(r['APB'],r['skew_ns']):r for r in data['aperture'] if r['kHz']=='all'}
    assert .56<aperture['opposite',2]['delay_lt_ns']<.58
    assert not aperture['opposite',5]['positive_solution']
    assert aperture['single',2]['positive_solution'] and not aperture['single',5]['positive_solution']


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--full',action='store_true',help='Repeat ngspice in private temporary directories.')
    parser.add_argument('--jobs',type=int,default=1,help='Maximum simultaneous ngspice processes.')
    args=parser.parse_args()
    assert __debug__ and args.jobs>=1
    assert (HERE/'inputs.sha256').read_bytes()==inputs(), 'Changed experiment input or result'
    files=('cuts','receive','held')
    recorded=[table(k) for k in files]
    edges,clocks,held=recorded
    verify_fast(edges,cut_plan())
    verify_fast(held,held_plan())
    timing(clocks)
    data=derived(edges,clocks)
    boundaries(edges,held,data)
    for k,rows in data.items():
        assert encode(rows)==(HERE/(k+'-HOLD.csv')).read_bytes(),k
    if args.full:
        for name,original,rerun in zip(files,recorded,full(args.jobs),strict=True):
            for old,new in zip(original,rerun,strict=True):
                assert set(old)==set(new)
                for key in old:
                    exact(old[key],new[key],(name,key,old['deck']))
    print('Clock split.',[len(r) for r in recorded], 'waveform/receive/refinement cases.',
          'Full replay.' if args.full else 'Saved waves and regenerated deck checks.', 'HOLD.')


if __name__ == '__main__':
    main()
