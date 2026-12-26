"""E9.21 regressions adapted from 1eaaa67/replay/probes/e920_inspection.py. Disposable units only."""
import argparse
from decimal import Decimal as D
import os
from pathlib import Path
import sqlite3
import sys
import tempfile

if not __debug__:
    raise SystemExit('Run with Python assertions enabled.')
sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
os.environ.pop('GR86_I05_CUSTODY', None)
os.environ.pop('GR86_A08_RAW', None)
from gate_test import Unit, station, openssl
from receipt_test import authorized, erased_short
from custody import observe, registered, DENY
from prewrite import record
from evidence import draft, pack
from dry_unit import charge_trace
import rails


def a03(mode, case):
    rows = list(charge_trace(mode))
    g = rows[0]
    if case == 'low-source':
        g.update(gps_peak_ua=12000, gps_100ns_ua=11000, gps_1us_ua=10000, gps_peak_error_ua=100)
    if case == 'low-average':
        g.update(gps_100ns_ua=10000, gps_1us_ua=1000, gps_peak_error_ua=100)
    d = lambda x: D(str(x))
    delay = D(2 if mode == 'first' else 300)
    en = (d(g['gps_first_ns']) - d(g['gps_epoch_error_ns'])) / 10**9
    assert D('.299999') < en <= D('.300')
    assert en + d(g['gps_window_ns'] - 2*g['gps_probe_error_ns']) / 10**9 > D('.303')
    draw = D(0)
    span = D(0)
    state = {}
    for r in rows:
        a, b = d(r['start_s']), d(r['end_s'])
        if a + delay >= D('.301') and b + delay <= D('.303'):
            draw += (d(r['r413_min_uA']) - d(r['r413_error_uA'])) * (b - a)
            span += b - a
            assert d(r['u405_out_min_V']) - D('.01') >= D('3.42')
        if b + delay == D('.300'):
            assert d(r['u405_out_max_V']) + D('.01') < D('.011')
        if case == 'small-cap':
            r.update(c409_max_uF='1.55')
        if a >= 0:
            if case == 'old-current':
                r.update(r412_drop_min_mV='15.20', r412_drop_max_mV='15.20', r412_error_mV='.10')
                for end in ('min', 'max'):
                    r[f'backup_{end}_V'] = d(r[f'c407_{end}_V']) - D('.0152')
            if case == 'old-drop':
                for end, t in (('min', b), ('max', a)):
                    change = D('.2') * t / 1500 if t <= D('1500.01') else 0
                    for point in ('c407', 'u405_out', 'backup'):
                        key = f'{point}_{end}_V'
                        r[key] = d(r[key]) + change
        rails.reserve(r, mode, a, b, D('.01'), state)
    assert span == D('.002')
    assert case=='base'
    print('healthy',mode,len(rows),'bins')


def direct(self, action, *args, why=None):
    """Route the supplied synthetic Unit through the actual I05 functions."""
    os.environ['GR86_I05_CUSTODY'] = str(self.station)
    try:
        if action == 'draft':
            return draft(self.folder, list(args))
        if action == 'pack':
            return pack(self.folder, Path(args[0]))
        return record(self.folder, args[0], action, args[2], args[4])
    except ValueError as exc:
        if why != str(exc):
            raise
    return None


def i05(case):
    with tempfile.TemporaryDirectory() as name:
        root = Path(name)
        key, public = root/'synthetic.private', root/'synthetic.pub'
        openssl('genpkey', '-algorithm', 'Ed25519', '-out', key)
        openssl('pkey', '-in', key, '-pubout', '-out', public)
        unit = station(root, public)
        hold = erased_short(unit)
        fresh = authorized(unit, 2, hold, key)
        rid = hold.parent.name

        def extra_observation(when):
            if case != when:
                return
            # Model a station-side sibling unrelated to the two valid logger
            # copies. Do not alter the ledger, signature or hold inventory.
            source = root/'unexpected_read'
            source.mkdir()
            (source/'display-initial.bin').write_bytes(bytes([0, 255]))
            (source/'journal.json').write_bytes(unit.path.read_bytes())
            result = observe(unit.station, source, rid, 'display')
            assert result['display-initial.bin']['all_ff'] is False
            extra = unit.station/(rid+'-display-initial')/'display-initial.bin'
            assert extra.read_bytes() == bytes([0, 255])

        extra_observation('before_begin')
        fresh.begin('logger')
        fresh.cmd('preflight', *fresh.opt('logger'))
        extra_observation('before_logger_claim')
        fresh.claim('logger')
        extra_observation('before_display_begin')
        fresh.begin('display')
        fresh.cmd('preflight', *fresh.opt('display'))
        extra_observation('before_display_claim')
        fresh.claim('display')
        archive = root/'provision'
        extra_observation('before_pack')
        fresh.cmd('pack', str(archive))
        os.environ['GR86_I05_CUSTODY'] = str(unit.station)
        extra_observation('before_registered')
        registered(fresh.folder, fresh.doc, archive.read_bytes())
        assert case=='intact'
        print('healthy I05 parent, claims, pack and review')
        # Separate old negative control, touching the disposable ledger only.
        with sqlite3.connect(unit.station/'ledger.sqlite3') as db:
            db.execute('DELETE FROM owners')
            db.commit()
        try:
            registered(fresh.folder, fresh.doc, archive.read_bytes())
        except ValueError as exc:
            assert str(exc) == 'missing station ownership history', exc
            print('  Removed owners correctly rejected')
        else:
            raise AssertionError('Missing owner control accepted')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cli', action='store_true', help='use full I05 entry point in a complete checkout')
    parser.add_argument('--only', choices=('A03', 'I05'))
    args = parser.parse_args()
    if args.only != 'I05':
        for mode in ('first', 'retained'):
            a03(mode,'base')
            for case,reason in [('low-source','GNSS startup supply deficit'),
                    ('low-average','GNSS startup supply deficit'),
                    ('small-cap','C409 multiple charges or inconsistent startup')]:
                try:
                    a03(mode,case)
                except ValueError as e:
                    assert str(e)==reason,e
                    print('refused',mode,case,reason)
                else:
                    raise AssertionError(case)
        granular()
        for case, expected in (('old-current', 'R412 current envelope'), ('old-drop', 'C407 excess decay')):
            try:
                a03('retained', case)
            except ValueError as exc:
                assert str(exc) == expected, exc
                print(case, 'correctly rejected', exc)
            else:
                raise AssertionError(case)
    if args.only != 'A03':
        if not args.cli:
            Unit.cmd = direct
        print('I05', 'full CLI' if args.cli else 'direct function replay, product.load not executed')
        i05("intact")
        for case in ("before_begin","before_logger_claim","before_display_begin",
                     "before_display_claim","before_pack","before_registered"):
            try:
                i05(case)
            except ValueError as exc:
                # Unit.cmd reports the real CLI exit code and stderr.
                if args.cli and case!="before_registered":
                    assert exc.args[0][1]=="REJECT "+DENY+"\n", exc
                else:
                    assert str(exc)==DENY,exc
                print('refused extra parent display read',case)
            else:
                raise AssertionError('extra observation accepted '+case)


def granular():
    # A 1 us plus 100 ns plus 1 ns record. No rounding to a full slide.
    assert rails.available(D('0.000001101'),400000,200000,100000)==D('.1204')
    # Three contiguous bins. Each bin can borrow 0.147 uC from C409.
    # The entire trace cannot borrow that charge three times.
    tail=(0,0,0,D('1.55'),D('7.282'),D('.05'),0,D('.001'),0,0,0,0,0,0,1000,1)
    g=dict(tail=tail,gps_kcl=(D(0),D('.0003'),20000,19500,19000))
    for i in range(3):
        try:
            rails.startup_balance(g,D(i)/10000,D(i+1)/10000,
                D('3.43'),D('3.43'),D('.01'),19600,19601,1)
        except ValueError as exc:
            assert i==2 and str(exc)=='GNSS startup supply deficit', exc
            break
    else:
        raise AssertionError("storage re-used")
    print('refused sustained deficit with plausible single bins')


if __name__ == '__main__':
    main()
