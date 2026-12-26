"""Prove the visible test point schedule against native routing and station references."""
import csv
import re
from pathlib import Path
import xml.etree.ElementTree as ET

E = Path(__file__).resolve().parents[1]
CAD = E / 'cad'
C = E / 'checks'
COLUMNS = ('reference', 'sheet', 'net', 'side', 'X_native_mm', 'Y_native_mm',
           'connection', 'function')


def rows(name):
    with (C / name).open(newline='') as f:
        return list(csv.DictReader(f))


def schedule(text):
    # Read actual cell positions. The right and left tables share Y values.
    entries = re.findall(r'^\(text "([^"]+)" \(at ([\d.]+) ([\d.]+) 0\)', text, re.M)
    cells = {(float(x), float(y)): value for value, x, y in entries}
    assert len(cells) == len(entries), 'overprinted cell'
    probes = {}
    for dx in (0., 284.48):
        for i in range(20):
            y = round(73.914 + 10.414 * i, 3)
            values = tuple(cells[round(x + dx, 3), y]
                           for x in (22.86, 45.72, 66.04, 114.3, 134.62, 154.94, 175.26, 203.2))
            ref = values[0]
            assert re.fullmatch(r'TP[0-9]+', ref) and ref not in probes, ref
            probes[ref] = values
    assert len(probes) == sum(bool(re.fullmatch(r'TP[0-9]+', s)) for s in cells.values()) == 40
    return probes


def analog(xml,pins):
    """Prove the reported physical gain and TP506 value independently of CAL."""
    from fractions import Fraction
    channels=[]
    for start in (510,520):
        values=[]
        for i in range(1,5):
            ref=f'R{start+i}'
            component=xml.find(f"components/comp[@ref='{ref}']")
            mark=component.findtext('value').split()[0]
            assert mark[-1] in 'kR'
            values.append(Fraction(mark[:-1])*(1000 if mark[-1]=='k' else 1))
        assert values==[20000,499,16000,499]
        a,b,c,d=values
        channels.append(b/(a+b)*(1+c/d))
    gain,other=channels
    assert gain==other==Fraction(16499,20499)
    assert pins['TP505','1']==pins['R521','1']=='OIL_5V'
    assert pins['TP506','1']==pins['U905','9']=='ADC_EXC_REFP'
    ratio=f'{float(gain):.5f}'
    reference=f'{float(gain*5):.3f}'
    checks=[
        ('Oil_Pressure',f'DC gain = (499 / 20499) × (1 + 16000 / 499) = {ratio} V/V.','0.8029'),
        ('Oil_Pressure',f'At 5.00 V on TP505, expect {reference} V nominal on TP506.','4.015 V'),
        ('Analog_Acquisition',f'Oil and excitation DC gain = {ratio} V/V.','0.8029'),
        ('Display_Interface','F1101 limits including error are 0.900 A peak and 0.750 A hot RMS.',
         'intended 1 A display load')]
    for name,required,old in checks:
        notes=re.findall(r'^\(text "([^"]+)" ',(CAD/(name+'.kicad_sch')).read_text(),re.M)
        def correct(lines):
            return lines.count(required)==1 and not any(old in line for line in lines)
        assert correct(notes) and not correct([old if line==required else line for line in notes])
    print('Two physical gains',ratio,'V/V, TP506',reference,'V and F1101 peak and RMS. Four stale notes rejected.')


def audit():
    data = (CAD / 'Test_Points.kicad_sch').read_text()
    probes = rows('probe-access-HOLD.csv')
    target = {r['reference']: tuple(r[c] for c in COLUMNS) for r in probes}
    assert len(probes) == len(target) == 40 and schedule(data) == target
    xml = ET.parse(C / 'native.xml')
    pins = {(p.get('ref'), p.get('pin')): n.get('name')
            for n in xml.findall('nets/net') for p in n.findall('node')}
    names = {c.get('ref'): c.find('sheetpath').get('names').strip('/')
             for c in xml.findall('components/comp')}
    sheet = (CAD / 'GR86_Rev1.kicad_sch').read_text()
    pages = dict(re.findall(r'^\(sheet .*\(property "Sheetfile" "([^"]+)\.kicad_sch".*\(page "(\d+)"', sheet, re.M))
    placement = rows('placement-index-HOLD.csv')
    positions = {r['ref']: r for r in placement}
    assert len(positions) == len(placement)
    assert {r for r in positions if r.startswith('TP')} == set(target)
    for r in probes:
        key = r['reference']
        pos = positions[key]
        assert names[key] == r['name'] and pages[names[key]].zfill(2) == r['sheet'], key
        assert pins[key, '1'] == r['net'] == pins[tuple(r['connection'].split('.'))], key
        assert pos['face'] == {'Top': 'F', 'Bottom': 'B'}[r['side']], key
        for axis in 'xy':
            assert float(pos[axis + '_mm']) == float(r[axis.upper() + '_native_mm']), key
    assert pins['U501', '7'] == pins['R531', '2'] == pins['R532', '1'] == 'OIL_ON'
    assert pins['R532', '2'] == pins['TP509', '1'] == 'OIL_EFUSE_RTN'
    assert pins['TP507', '1'] == 'CORE_RAILS_GOOD'
    analog(xml,pins)
    assert 'R532.1 and TP509' in data
    for ref, value, label in [('R128', 39, '39m'), ('R507', 20, '0.020R')]:
        part = xml.find(f"components/comp[@ref='{ref}']")
        assert part.findtext('value').split()[0] == label
        assert re.search(fr'\b{value} mOhm (?:shunt )?{ref}\.', data)
    # Use the incorrect pin and coordinate pairs that survived ERC.
    wrong = [('U151.17', 'U151.10'), ('U151.14', 'U151.8'), ('28.95', '29.00'),
             ('9.30', '9.90'), ('R509.1', 'U501.7')]
    for good, bad in wrong:
        token = '(text "' + good + '"'
        assert data.count(token) == 1
        assert schedule(data.replace(token, '(text "' + bad + '"')) != target
    print('All 40 probe rows match the board, pin, face, page and coordinate index. Five stale controls rejected.')


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Assertions required')
    audit()
