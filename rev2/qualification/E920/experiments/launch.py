"""Unfitted sensor-rail feedforward and lifted-source discharge experiment."""
from pathlib import Path
import re

from native import P, copy_symbol, dot, fields, one, props, uid, wire

NAME = 'SENSOR STARTUP'
FOOT = 'SENSOR_DUMP_FOOT'
NETS = (FOOT,)
REWIRE = (('Q1402', '2'), ('R1404', '2'))
EXTRA = ('R1410', 'R1411', 'C1416')
ALL = ('Q1402', 'R1404', 'R1408', 'R1409', 'C1409', 'C1411') + EXTRA
BACK = ('C1409', 'C1416')
DRAW = dict(R1404='10R 0.1%', R1408='20k 0.1%', R1409='16R 1% HP',
            R1410='8R2 0.1%', R1411='8R2 0.1%', C1409='220n 1%', C1416='180n 1%', C1411='2n7 1%')
ALLOWED = ('GND', FOOT, 'SENSOR_REG', 'AUX3_SIGNAL_RAW', 'EXC_FB')
BOOT = dict(
    R1404=('10R /0.1% 25ppm', 'TNPW060310R0BEEA', 'C844675'),
    R1408=('20k /0.1% 25ppm', 'RT0603BRD0720KL', 'C723637'),
    R1409=('16R /1% HP', 'CRCW120616R0FKEAHP', 'C3964757'),
    C1409=('220n /25V C0G 1%', 'C1210C224F3GACTU', 'C1950964'),
    C1416=('180n /25V C0G 1%', 'C1210C184F3GACTU', ''),
    C1411=('2.7n /50V C0G 1%', 'C0603C272F5GACAUTO', 'C1865383'),
    R1410=('8.2R /0.1% 25ppm', 'TNPW06038R20BEEA', 'C1716825'),
    R1411=('8.2R /0.1% 25ppm', 'TNPW06038R20BEEA', 'C1716825'),
)


def updated(s, r):
    value, mpn, code = BOOT[r]
    d = dict(Value=value, MPN=mpn, SupplierMPN=mpn, LCSC=code,
             ProcurementRoute='JLC_LIBRARY_RECHECK' if code else 'JLC_GLOBAL',
             ProcurementURL=('https://jlcpcb.com/partdetail/' + code if code else
                             'https://jlcpcb.com/user-center/smtPrivateLibrary/orderParts/?global=1'),
             Qualification='Unfitted voltage ramp trial only. No offer, intake or qualification.')
    if mpn.startswith('TNPW'):
        d.update(Manufacturer='Vishay', Footprint='RevB:E920_TNPW_0603',
                 Datasheet='https://www.vishay.com/docs/28758/tnpw_e3.pdf',
                 Description='Separate Kelvin feedback from the paired discharge resistors. Check pulse and drift.')
    elif r in ('C1409', 'C1416'):
        d.update(Datasheet='https://search.kemet.com/component-documentation/download/specsheet/' + mpn,
                 Height='2.30 mm maximum' if r == 'C1409' else '2.05 mm maximum',
                 Description='Feedforward across R1401 and R1402. Verify prebias, delay and FB excursion.')
    elif code and r != 'R1409':
        d['Datasheet'] = 'https://www.lcsc.com/product-detail/' + code + '.html'
    result, n = re.subn(r'\(property private "Drawing" "[^"]*"',
                        '(property private "Drawing" "' + DRAW[r] + '"', fields(s, d))
    assert n == 1
    return result


def label(name, x, y):
    line = f'(global_label "{name}" (shape bidirectional) (at {x} {y} 0) (effects (font (size 1.2446 1.2446)) (justify left))'
    return line + ' (uuid "' + uid(line) + '"))'


def trial_sheet():
    from native import scratch
    scratch()
    supply, recovery = [P.parent / ('Sensor_' + n + '.kicad_sch') for n in ('Supply', 'Recovery')]
    a, b = supply.read_text().rstrip(), recovery.read_text().rstrip()
    src = {props(l)['Reference']: l for l in a.splitlines() + b.splitlines() if l.startswith('(symbol (lib_id ')}
    assert not set(EXTRA) & set(src)
    for r in ('R1404', 'C1409'):
        a = one(a, src[r], updated(src[r], r))
    for r in ('R1408', 'R1409', 'C1411'):
        b = one(b, src[r], updated(src[r], r))
    a = one(a, src['#PWR19004'], label(FOOT, 365.76, 276.86))
    a = one(a, '(xy 325.12 124.46) (xy 365.76 124.46)', '(xy 325.12 124.46) (xy 345.44 124.46)')
    a = one(a, '(xy 325.12 213.36) (xy 365.76 213.36)', '(xy 325.12 213.36) (xy 345.44 213.36)')
    a = one(a, 'R1403 + R1404 = 1.0140 kOhm', 'R1403 + R1404 + (R1410 || R1411) = 1.0141 kOhm')
    a = one(a, '5.350 / 1.0140', '5.350 / 1.0141')
    a = one(a, 'Nominal output = 5.021 V', f'Nominal output = {.8*(1 + 5.350/1.0141):.3f} V')
    a = one(a, 'C1409 bypasses the upper pair at high frequency.', 'C1409 and C1416 bypass the upper pair at high frequency.')
    a = one(a, '"DC setpoint"', '"Unfitted trial   /   DC setpoint"')
    bank = [updated(copy_symbol(src['C1409'], 'C1416', 345.44, 170.18), 'C1416'),
            wire(345.44, 124.46, 345.44, 165.1), wire(345.44, 175.26, 345.44, 213.36)]
    for y in (124.46, 213.36):
        bank += [wire(345.44, y, 365.76, y), dot(345.44, y)]
    # The source terminal is the ONLY FET terminal lifted.
    old = [l for l in b.splitlines() if l.startswith('(global_label "GND" ') and '(at 407.67 241.3 0)' in l]
    assert len(old) == 1
    b = one(b, old[0], label(FOOT, 444.5, 241.3))
    b = one(b, 'Use sheet 19 for the divider, C1409 and the sensor converter.',
            'Check the four-terminal return to R1404 and both feedforward capacitors on sheet 19.')
    legs = [wire(407.67, 241.3, 433.07, 241.3), dot(407.67, 241.3), dot(433.07, 241.3),
            wire(433.07, 241.3, 444.5, 241.3), wire(407.67, 264.16, 433.07, 264.16),
            label('GND', 433.07, 264.16), dot(433.07, 264.16)]
    for r, x in [('R1410', 407.67), ('R1411', 433.07)]:
        legs += [updated(copy_symbol(src['R1409'], r, x, 252.73), r),
                 wire(x, 241.3, x, 247.65), wire(x, 257.81, x, 264.16)]
    assert a.endswith('\n)') and b.endswith('\n)')
    supply.write_text(a[:-1] + '\n'.join(bank) + '\n)\n')
    recovery.write_text(b[:-1] + '\n'.join(legs) + '\n)\n')


POSITION = {
    'R1404': (38.95, 72.13, 0), 'R1410': (39.5, 73.90, 0), 'R1411': (36.05, 73.90, 180),
    'C1409': (40.48, 70.16, 0), 'C1416': (40.48, 73.395, 0),
}


def clear(b, k, vec, xy):
    # Move a single TVS on its existing branch. Keep all connector bores and pads.
    b.FindFootprintByReference('D902').SetPosition(vec(36.03, 74.80))
    for s in b.GetDrawings():
        if isinstance(s, k.PCB_TEXT) and s.GetText() == 'A4' and s.GetLayer() == k.F_SilkS:
            s.SetPosition(vec(33.12, 74.56))
    counts = {}
    for t in list(b.GetTracks()):
        a, q, n = xy(t.GetStart()), xy(t.GetEnd()), t.GetNetname()
        x, y = a
        if isinstance(t, k.PCB_VIA):
            if a == (39.505, 68.45) and n == 'SENSOR_REG':
                t.SetPosition(vec(40.06, 68.48))
            elif a == (37.9314, 73.2625) and n == 'GND':
                t.SetPosition(vec(36.09, 74.87))
            continue
        top = t.GetLayer() == k.F_Cu
        back = t.GetLayer() == k.B_Cu
        if (top and n == 'GND' and a in ((39.775, 72.2692), (38.7518, 73.2924)) or
                top and n == 'SENSOR_REG' and q == (39.505, 68.45) or
                back and n == 'GND' and a == (37.9314, 74.2939) or
                back and n == 'SENSOR_REG' and 36 < x < 45 and 68 < y < 74 or
                back and n == 'AUX3_SIGNAL_RAW' and 31.8 < x < 43.3 and 74 < y < 75.3 or
                back and n == 'EXC_FB' and a == (41.935, 70.6)):
            counts[n] = counts.get(n, 0) + 1
            b.Delete(t)
    assert counts == {'GND': 3, 'AUX3_SIGNAL_RAW': 7, 'SENSOR_REG': 11, 'EXC_FB': 1}, counts
