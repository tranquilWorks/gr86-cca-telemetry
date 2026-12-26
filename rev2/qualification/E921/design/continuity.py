"""Check every net across six filled layers, including each physical duplicate pad.

The width and edge screens are sensitivity tests. They do not certify etching,
drilling, plating, current capacity or clearance to a different net.
"""
import argparse
from collections import defaultdict
import csv
from hashlib import sha256
import io
import json
import lzma
from pathlib import Path

import shapely as sh
from shapely.geometry import Point, LineString
from foil import shape

DESIGN = Path(__file__).resolve().parent
CONTROL = '9eda69e12bbff267def9ca0df771fc9decd6083e93cc18e71e4b7463badb1e83'
ISSUED = '9a66237acc6e94e3c7d3c7d281e4b178fb7fd6231aae0c5a808a4466b83355fa'
CARD = '8c4e62cad2d65f39968e592bb03fa265e33ef95087c1c957e4bc1f8908af7f95'
ROUTED = 'bb140bcef8f30c64b0b713c52bd41eec89ac9c5779939802e54449a9c1c48e9e'
NET = 'SENSOR_REG'
TARGET = 'R1401.1'
TRACE = ([36.788736, 70.177864], [37.1666, 69.8], [37.925, 69.8])
# Width multiplier, pad/via setback, pour setback, post-union setback, mm
CASES = {
    'as_drawn': (1., 0., 0., 0.),
    'common_edge': (1., 0., 0., .070),
    'foil90': (.90, .015, .050, 0.),
    'foil80': (.80, .015, .050, 0.),
    'extra75': (.75, .025, .075, 0.),
}


def by_net(board):
    nets = defaultdict(lambda: {k: [] for k in 'ptvz'})
    for k in 'ptvz':
        for obj in board[k]:
            if k == 'z' and (obj['keep'] or not obj['n']):
                continue
            if k == 'p' and not obj['n']:
                assert not obj['l'] or obj['attr'] == 3  # mask-only or non-plated
                continue
            assert obj['n'] and (k != 'p' or obj['l'])
            nets[obj['n']][k].append(obj)
    return nets


def check_net(data, profile):
    width, land, fill, edge = profile
    layers = defaultdict(list)
    sites = defaultdict(list)
    names = {}
    for i, p in enumerate(data['p']):
        ident = ('pad', i)
        names[ident] = p['ref']+'.'+p['num']
        if len(p['l']) > 1:
            # The only multilayer pads in this artwork are plated holes.
            assert p['attr'] == 0 and min(p['drill']) > 0 and p['l'] == list(range(6))
        metal = shape(p['poly']).buffer(-land)
        assert not metal.is_empty
        for layer in p['l']:
            layers[layer].append(metal)
            sites[layer].append((ident, Point(p['xy'])))
    for i, t in enumerate(data['t']):
        line = LineString((t['a'], t['b']))
        layers[t['l']].append(line.buffer(t['w']*width/2))
        sites[t['l']].append((('line', i), line.interpolate(.5, normalized=True)))
    for i, v in enumerate(data['v']):
        pt = Point(v['xy'])
        for layer in range(6):
            layers[layer].append(pt.buffer(v['w']/2-land))
            sites[layer].append((('via', i), pt))
    pours = defaultdict(list)
    for z in data['z']:
        pours[z['l']].append(shape(z['fill']))
    for layer, regions in pours.items():
        layers[layer].append(sh.union_all(regions).buffer(-fill))

    # Nodes are layer-specific metal islands. Only a matching physical plated
    # site can connect layers. A repeated number at another location cannot.
    parent = {}

    def root(i):
        parent.setdefault(i, i)
        while i != parent[i]:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for layer, polys in layers.items():
        metal = sh.union_all(polys)
        if edge:
            metal = metal.buffer(-edge)
        pieces = sh.STRtree(sh.get_parts(metal))
        for ident, pt in sites[layer]:
            hits = pieces.query(pt, 'intersects')
            assert len(hits) == 1, (ident, pt, len(hits))
            parent[root(ident)] = root((layer, int(hits[0])))
    terminals = defaultdict(list)
    for ident, ref in names.items():
        terminals[root(ident)].append(ref)
    orphans = {root(ident) for ident in parent if ident[0] in ('via', 'line')} - terminals.keys()
    return sorted((sorted(group) for group in terminals.values()), key=len), len(orphans)


def probe(data, profile):
    width, land, _, _ = profile
    (pin,) = [p for p in data['p'] if p['ref']+'.'+p['num'] == TARGET]
    pad = shape(pin['poly']).buffer(-land)
    lines = [(LineString((t['a'], t['b'])), t['w']*width/2)
             for t in data['t'] if t['l'] == 0]
    gap = min(pad.distance(line)-radius for line, radius in lines)
    area = pad.intersection(sh.union_all([line.buffer(r) for line, r in lines])).area
    return f'{gap*1000:.4f}', f'{area:.8f}'


def mutations(nets):
    parts = nets[NET]
    segments = [dict(n=NET, l=0, w=.38, a=a, b=b) for a, b in zip(TRACE, TRACE[1:])]
    for t in segments:
        assert parts['t'].count(t) == 1
    for mask in (1, 2, 3):
        changed = list(parts['t'])
        for i, t in enumerate(segments):
            if mask & (1 << i):
                changed.remove(t)
        for name in ('foil90', 'foil80', 'extra75'):
            groups, stubs = check_net(dict(parts, t=changed), CASES[name])
            # With the stub still present the old diagonal can reach it at
            # 90%. Credit that actual overlap only. Both 80% and 75% must
            # expose even this defect. Segment identity is guarded above.
            bridge = mask == 1 and name == 'foil90'
            assert not stubs and len(groups) == (1 if bridge else 2), (mask, name, groups)
            if not bridge:
                assert groups[0] == [TARGET], (mask, name, groups)


def replay(path):
    control = lzma.decompress((DESIGN/'controls/253.json.xz').read_bytes())
    routed = lzma.decompress((DESIGN/'controls/254.json.xz').read_bytes())
    assert sha256(routed).hexdigest() == ROUTED
    card = lzma.decompress((DESIGN/'controls/255.json.xz').read_bytes())
    assert sha256(card).hexdigest() == CARD
    issued = path.read_bytes()
    assert sha256(control).hexdigest() == CONTROL and sha256(issued).hexdigest() == ISSUED
    out = io.StringIO()
    writer = csv.writer(out, lineterminator='\n')
    writer.writerow('issue test net width land_mm pour_mm common_mm pads tracks vias groups orphans isolated_pin R1401_line_distance_less_radius_um R1401_overlap_mm2'.split())
    for issue, data in ((253, control), (254, routed), (255, card), (258, issued)):
        nets = by_net(json.loads(data))
        assert len(nets) == 324
        assert [sum(len(part[k]) for part in nets.values()) for k in 'ptv'] == [1408, {253:4992,254:4994,255:4994,258:4991}[issue], 903]
        for name, profile in CASES.items():
            splits = []
            for net in sorted(nets):
                part = nets[net]
                groups, stubs = check_net(part, profile)
                isolated = ''
                assert groups and not stubs, (issue, name, net, groups, stubs)
                if len(groups) != 1:
                    assert net == NET and len(groups) == 2 and groups[0] == [TARGET]
                    splits.append(net)
                    isolated = TARGET
                local = probe(part, profile) if net == NET and not profile[-1] else ('', '')
                if local[0]:
                    assert (float(local[1]) == 0.) == bool(isolated)
                writer.writerow((issue, name, net, *profile, *[len(part[k]) for k in 'ptv'],
                                 len(groups), stubs, isolated, *local))
            assert splits == ([NET] if issue == 253 and profile[0] < 1 else [])
            print(issue, name, len(nets), 'nets', len(splits), 'splits', flush=True)
        if issue >= 254:
            mutations(nets)
    print('Nine mutations matched on each routed revision (eight opens, one residual bridge each). Both lots HOLD.')
    return out.getvalue().encode()


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('geometry', type=Path)
    cli.add_argument('--write', action='store_true')
    opt = cli.parse_args()
    if not __debug__:
        raise SystemExit('Run with assertions enabled')
    result = replay(opt.geometry)
    target = DESIGN.parent/'checks/etch-HOLD.csv'
    if opt.write:
        target.write_bytes(result)
    assert result == target.read_bytes()
