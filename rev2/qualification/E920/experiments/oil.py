"""Unfitted precision-divider experiment on the issued board."""
from pathlib import Path
import re

from native import P, at, copy_symbol, dot, fields, one, props, wire

NAME = 'OIL INPUTS'
HI = ('R511', 'R513', 'R521', 'R523')
LO = ('R512', 'R522')
DUMP = 'R1218'
DRAW = {DUMP: '33k2 0.1%'}
EXTRA = ('R516', 'R517', 'R526', 'R527')
EXISTING = ('R514', 'R524')
ALL = HI + LO + EXTRA + EXISTING + (DUMP,)
BODY = 'OIL_TRIAL_P2TC0805'

BACK = ALL
REWIRE = ()
NETS = ()
ALLOWED = {'GND': 5, 'OIL_AMP_OUT': 2, 'OIL_EXC_AMP_OUT': 7, 'OIL_EXC_FB': 9,
           'OIL_EXC_FILTERED': 13, 'OIL_FB': 5, 'OIL_FILTERED': 8, 'OIL_SIG': 6}


def trial_sheet():
    from native import scratch
    scratch()
    lib = Path('cad/libraries/RevB.pretty')
    doc = (lib / 'R_0805_2012Metric.kicad_mod').read_text()
    doc = one(doc, '(footprint "R_0805_2012Metric"', '(footprint "' + BODY + '"')
    doc = re.sub(r'  \(descr .*', '  (descr "Unfitted P2TC0805 trial. Vishay 53080 p2. 2.76 outer, 0.74 gap, 1.40 transverse")', doc)
    assert doc.count('0.9125 0) (size 1.025 1.4)') == 2
    doc = doc.replace('0.9125 0) (size 1.025 1.4)', '0.875 0) (size 1.01 1.4)')
    doc = doc.replace('0.227064', '0.18')
    (lib / (BODY + '.kicad_mod')).write_text(doc)
    sources = {}
    for sheet in P.parent.glob('*.kicad_sch'):
        for line in sheet.read_text().splitlines():
            if not line.startswith('(symbol (lib_id '):
                continue
            r = props(line)['Reference']
            if r in ALL + ('R156', 'R813', 'R826', '#PWR10008'):
                assert r not in sources and r not in EXTRA
                sources[r] = line
    oil = Path('cad/Oil_Pressure.kicad_sch')
    s = oil.read_text().rstrip()
    add = []
    # Pressure feedback. Separate rails preserve pin polarity and keep
    # junctions clear of the two adjacent input networks.
    for ref, y in [('R516', 218.44), ('R517', 205.74)]:
        sources[ref] = copy_symbol(sources['R514'], ref, 195.58, y)
        add += [wire(180.34, y, 190.5, y), wire(200.66, y, 210.82, y)]
    s = one(s, '(xy 200.66 231.14) (xy 220.98 231.14)', '(xy 210.82 231.14) (xy 220.98 231.14)')
    add += [wire(180.34, 231.14, 190.5, 231.14), dot(190.5, 231.14),
            wire(200.66, 231.14, 210.82, 231.14), dot(210.82, 231.14)]
    for x in (180.34, 210.82):
        add += [wire(x, 205.74, x, 218.44), wire(x, 218.44, x, 231.14), dot(x, 218.44)]
    # Excitation feedback.
    add += [wire(137.16, 345.44, 166.37, 345.44), wire(166.37, 345.44, 203.2, 345.44),
            dot(166.37, 345.44), dot(203.2, 345.44)]
    for r, x in [('R526', 137.16), ('R527', 166.37)]:
        sources[r] = copy_symbol(sources['R524'], r, x, 355.6)
        add += [wire(x, 345.44, x, 350.52), wire(x, 360.68, x, 365.76)]
    s = one(s, '20.32 337.82 0', '20.32 359.41 0')
    assert s.count('(xy 195.58 320.04)') == 2
    s = s.replace('(xy 195.58 320.04)', '(xy 203.2 320.04)')
    s = one(s, '(xy 195.58 330.2)', '(xy 203.2 345.44)')
    s = one(s, '(xy 195.58 340.36) (xy 195.58 342.9)', '(xy 203.2 360.68) (xy 203.2 365.76)')
    add += [wire(203.2, 345.44, 203.2, 350.52), wire(137.16, 365.76, 166.37, 365.76),
            wire(166.37, 365.76, 203.2, 365.76), dot(166.37, 365.76), dot(203.2, 365.76)]
    s = one(s, sources['#PWR10008'], at(sources['#PWR10008'], 203.2, 365.76))
    s = one(s, '20.32 347.98 0', '20.32 369.57 0')
    s = one(s, '20.32 351.917 0', '20.32 373.507 0')
    gain = 33 * 499 / 20499
    s = one(s, '(1k / 13.7k) × (1 + 10k / 1k) = 0.8029', f'(499 / 20499) × (1 + 20000 / 625) = {gain:.5f}')
    s = one(s, 'about 4.015 V', f'about {5*gain:.3f} V')
    s = one(s, 'Matched transfer', 'Unfitted trial   /   625 Ω = 1k || 2k || 10k')
    fb = 'Noise gain 33 trial. Check ratio, headroom, bandwidth and bias after calibration.'
    for ref in ALL:
        src = sources.get(ref)
        if not src:
            raise KeyError(ref)
        d = {}
        if ref in HI:
            d = dict(Value='20k /0.01% 2ppm', MPN='P2TC0805D2002LNTA', LCSC='C4184852',
                     Datasheet='https://www.vishay.com/docs/53080/p2tc.pdf',
                     Footprint='RevB:' + BODY, Manufacturer='Vishay Sfernice', Height='0.75 mm review envelope')
        elif ref in LO:
            d = dict(Value='499R /0.01% 2ppm', MPN='RNCF0603TKW499R', LCSC='C2601957')
        elif ref in EXTRA or ref == DUMP:
            template = 'R826' if ref == DUMP else ('R156' if ref.endswith('6') else 'R813')
            v = props(sources[template])
            d = {a: v[a] for a in ['Value', 'MPN', 'LCSC', 'Datasheet', 'Manufacturer', 'Footprint']}
        if d:
            d.update(SupplierMPN=d['MPN'], ProcurementRoute='JLC_LIBRARY_RECHECK',
                     ProcurementURL='https://jlcpcb.com/partdetail/' + d['LCSC'])
        d.update(Qualification='Experimental only. No JLC offer, approval, placement or qualification.',
                 Description=fb if ref != DUMP else 'Oil rail bleed trial. Recheck load and discharge.')
        dst = fields(src, d)
        if ref in EXTRA:
            add.append(dst)
        elif ref == DUMP:
            host = Path('cad/Host_and_Flex.kicad_sch')
            dst = one(dst, '(property private "Drawing" "100k  1%"', '(property private "Drawing" "' + DRAW[ref] + '"')
            host.write_text(one(host.read_text(), src, dst))
        else:
            s = one(s, src, at(dst, 203.2, 355.6) if ref == 'R524' else dst)
    assert s.endswith('\n)')
    oil.write_text(s[:-1] + '\n'.join(add) + '\n)\n')


POSITION = {
    'R511': (83.45, 38.36, 180), 'R512': (80.0, 37.51, 0), 'R513': (84.0, 31.73, 180),
    'R514': (82.48, 34.82, -90), 'R516': (84.04, 35.8, -90), 'R517': (85.22, 33.5, 0),
    'R523': (72.95, 32.25, 0), 'R524': (74.4, 34.0, 180), 'R526': (74.4, 35.8, 180),
    'R527': (76.7, 34.8, -90), 'R522': (75.0, 37.44, 180),
}


def clear(b, k, vec, xy):
    # Replace the two rear feedback paths and excitation input. Keep
    # every original via, inlet, supply, signal and plane outside this patch.
    for s in b.GetDrawings():
        if isinstance(s, k.PCB_TEXT) and s.GetText() == '503' and s.GetLayer() == k.B_SilkS:
            s.SetPosition(vec(87.45, 33.61))
            s.SetTextAngle(k.EDA_ANGLE(90, k.DEGREES_T))
    counts = {}
    for t in list(b.GetTracks()):
        if isinstance(t, k.PCB_VIA) or t.GetLayer() != k.B_Cu:
            continue
        a, end, n = xy(t.GetStart()), xy(t.GetEnd()), t.GetNetname()
        if (n in ('OIL_FB', 'OIL_EXC_FB', 'OIL_EXC_FILTERED') or
                n == 'OIL_AMP_OUT' and max(a[1], end[1]) > 30.5 and min(a[0], end[0]) > 84 or
                n == 'OIL_EXC_AMP_OUT' and max(a[0], end[0]) <= 74.8 or
                n == 'OIL_FILTERED' and max(a[0], end[0]) > 81.3 or
                n == 'OIL_SIG' and max(a[0], end[0]) > 77 or
                n == 'GND' and (a in [(74.775, 34.2), (75.825, 36.5)] or
                                82 < a[0] < 85 and 32 < a[1] < 38)):
            counts[n] = counts.get(n, 0) + 1
            b.Delete(t)
    assert counts == ALLOWED, counts
