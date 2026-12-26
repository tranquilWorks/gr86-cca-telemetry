"""Verify isolated schematic edits, split lands, BOM identities and filled copper."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

from overlay import HERE, E, MARK, ISSUE, XML

sys.path.insert(0, str(E/'design'))
from continuity import by_net, check_net, CASES

# Canonical extraction identities from independent trial builds. KiCad assigns new
# UUIDs to added segments, pads and vias. Retain every operand and polygon,
# sorting only unordered object lists before meshing.
EXPECTED = {
    'film': ('358c3d567b8a329bfba3e7057a1137885886843a52945fa6708c90239c3735a8',
             (508, 5006, 903, 1570, 99, 324, 502, 1398)),
    'bank': ('b3415d96f3261201aac08b4267c8e12814f99c22405b3bb9754031782a732490',
             (509, 5016, 907, 1572, 99, 325, 503, 1400)),
    'oil': ('b8a08c052e5b47e9178858e6dada043948226653348fde6773b2ce25cc01bee8',
            (508, 5006, 903, 1570, 99, 324, 502, 1398)),
    'launch': ('1f13818da14d09b0d42b0685efafea7fd60fb68b73bb3e929f276e51ece26e23',
               (507, 5013, 907, 1568, 99, 325, 501, 1396)),
}
ADDED = {
    'oil': dict(R516=('OIL_FB','GND'), R517=('OIL_FB','GND'),
                R526=('OIL_EXC_FB','GND'), R527=('OIL_EXC_FB','GND')),
    'launch': dict(R1410=('SENSOR_DUMP_FOOT','GND'), R1411=('SENSOR_DUMP_FOOT','GND'),
                   C1416=('SENSOR_REG','EXC_FB')),
}
CHANGED = {
    'oil': dict(R511='P2TC0805D2002LNTA', R513='P2TC0805D2002LNTA', R512='RNCF0603TKW499R',
                R521='P2TC0805D2002LNTA', R523='P2TC0805D2002LNTA', R522='RNCF0603TKW499R',
                R1218='TNPW060333K2BEEA', R516='RNCF0603TKW2K00', R526='RNCF0603TKW2K00',
                R517='RNCF0603TKW10K0', R527='RNCF0603TKW10K0'),
    'launch': dict(R1404='TNPW060310R0BEEA', R1408='RT0603BRD0720KL', R1409='CRCW120616R0FKEAHP',
                   C1409='C1210C224F3GACTU', C1416='C1210C184F3GACTU', C1411='C0603C272F5GACAUTO',
                   R1410='TNPW06038R20BEEA', R1411='TNPW06038R20BEEA'),
}


ADDED['film'] = ADDED['oil']
CHANGED['film'] = dict(CHANGED['oil'], **{r:'RU73X2A20KLTDF' for r in 'R511 R513 R521 R523'.split()})
ADDED['bank'] = dict(ADDED['launch'], C1417=('SENSOR_REG','EXC_FB'),
                     C1418=('SENSOR_REG','EXC_FB'))
CHANGED['bank'] = dict(CHANGED['launch'], **{
    ref:'GCM31C5C1H104FA16L' for ref in ('C1409','C1416','C1417','C1418')})


def packed(obj):
    return json.dumps(obj, sort_keys=True, separators=(',',':'))


def extract(path):
    doc = ET.parse(path)
    pins = [(p.get('ref')+'.'+p.get('pin'),net.get('name'))
            for net in doc.findall('nets/net') for p in net.findall('node')]
    assert len(pins) == len(dict(pins))
    comps = {p.get('ref'):p for p in doc.findall('components/comp')}
    mpns = {r:p.findtext('fields/field[@name="MPN"]') for r,p in comps.items()}
    return dict(pins), comps, mpns


def trial(study, folder):
    assert not folder.is_relative_to(E) and (folder/MARK).is_file()
    assert sha256((folder/'parent.xml').read_bytes()).hexdigest() == XML
    b = json.loads((folder/'evidence/board.json').read_bytes())
    from wing import canonical
    norm = canonical(b)
    ordered = {k:v if k=='fp' else sorted(v,key=packed) for k,v in norm.items()}
    raw = packed(ordered).encode()
    digest = sha256(raw).hexdigest()
    assert digest == EXPECTED[study][0], digest
    if study == 'launch':
        # Both the original 21k control and 20k gate trial must have
        # exactly the same normalized copper, pours, pads and geometry.
        base_value = ordered['fp']['R1408']['value']
        assert base_value == '20k /0.1% 25ppm'
        ordered['fp']['R1408']['value'] = '21k /0.1% 25ppm'
        assert sha256(packed(ordered).encode()).hexdigest() == 'f996d4a7ca365fafea8e0edac958b10459de213f0c4463b73c5af4f3034154c0'
        ordered['fp']['R1408']['value'] = base_value
    pins, comps, mpns = extract(folder/'native.xml')
    old_pins, old_comps, old_mpns = extract(folder/'parent.xml')
    changed = CHANGED[study]
    assert mpns == dict(old_mpns, **changed)
    assert set(comps) - set(old_comps) == set(ADDED[study])
    expect = dict(old_pins)
    if study in ('launch','bank'):
        for key in ('Q1402.2','R1404.2'):
            assert expect[key] == 'GND'
            expect[key] = 'SENSOR_DUMP_FOOT'
    for r,pair in ADDED[study].items():
        expect[r+'.1'], expect[r+'.2'] = pair
    assert pins == expect
    for p in b['p']:
        if p['n']:
            assert pins[p['ref']+'.'+p['num']] == p['n']
    pads = {p['ref']+'.'+p['num'] for p in b['p'] if p['n']}
    assert pads == pins.keys()
    for r in changed:
        f = b['fp'][r]
        assert (f['part'],f['value']) == (comps[r].findtext('footprint'),comps[r].findtext('value'))
        assert not (f['dnp'] or f['exc'] or f['nopos']) and f['models'] == 1
    erc = json.loads((folder/'erc.json').read_bytes())
    assert erc['kicad_version'] == '9.0.9' and len(erc['sheets']) == 23
    assert not any(s['violations'] for s in erc['sheets'])
    for item,ver in [('drc9','9.0.9'),('drc10','10.0.6')]:
        drc = json.loads((folder/(item+'.json')).read_bytes())
        assert drc['kicad_version'] == ver and set(drc['included_severities']) == {'error','warning','exclusion'}
        assert not any(drc[k] for k in ('violations','unconnected_items','schematic_parity'))
    nets = by_net(ordered)
    tally = tuple(len(b[k]) for k in ('fp','t','v','p','z'))+(len(nets),len(comps),len(pins))
    assert tally == EXPECTED[study][1], tally
    for name in ('as_drawn','foil80','extra75'):
        for n,items in sorted(nets.items()):
            groups,stubs = check_net(items,CASES[name])
            assert len(groups)==1 and not stubs,(n,name,groups,stubs)
        print(study,name,len(nets),'connected nets',flush=True)
    if norm is not b:
        # A second etched connectivity check uses the raw KiCad fill.
        raw_nets = by_net(b)
        assert raw_nets.keys()==nets.keys()
        for name in ('as_drawn','foil80','extra75'):
            groups,stubs = check_net(raw_nets['GND'],CASES[name])
            assert len(groups)==1 and not stubs, (name,groups,stubs)
    rec = dict(study=study, status='UNFITTED / HOLD', parent=ISSUE, extracted=digest,
               counts=dict(zip('footprints tracks vias pads fill_layers nets components pin_keys'.split(),tally)),
               tools=['9.0.9','10.0.6'], erc=0, opens=0, drc=0, parity=0,
               etch=['as_drawn','foil80','extra75'], pins_added=ADDED[study],
               trial_parts={r:dict(mpn=mpns[r], xy=b['fp'][r]['xy'], side=b['fp'][r]['l'],
                    deg=b['fp'][r]['angle'], body=b['fp'][r]['part'], value=b['fp'][r]['value']) for r in changed})
    (folder/'sorted.json').write_bytes(raw)
    (folder/'audit.json').write_text(json.dumps(rec,indent=2,sort_keys=True)+'\n')


if __name__ == '__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('name',choices=tuple(EXPECTED))
    p.add_argument('root',type=Path)
    args=p.parse_args()
    if not __debug__:
        raise SystemExit('Enable assertions')
    trial(args.name,args.root.resolve())
