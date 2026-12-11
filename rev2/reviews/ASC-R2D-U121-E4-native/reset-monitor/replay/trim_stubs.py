"""Trim a dangling end back to its actual copper junctions, retaining through connections."""
import argparse
import json
from collections import defaultdict
from pathlib import Path

from shapely import LineString, Point
from shapely.ops import nearest_points
from grid_route import area


def plan(geometry, report):
    copper = geometry['metal']
    by_id = {m[-1]: m for m in copper}
    by_signal = defaultdict(list)
    for net, layers, kind, radius, raw, uid in copper:
        center = area(raw) if kind == 'pad' else Point(raw[0]) if kind == 'via' else LineString(raw)
        shape = center if kind == 'pad' else center.buffer(radius)
        for layer in layers:
            by_signal[net, layer].append((uid, kind, center, shape))
    cuts, keep = [], []
    for issue in report['violations']:
        if issue['type'] not in ('track_dangling', 'via_dangling'):
            continue
        for item in issue['items']:
            uid = item['uuid']
            net, layers, kind, radius, raw, _ = by_id[uid]
            if kind == 'via':
                cuts.append([net, kind, uid])
                continue
            line = LineString(raw)
            contacts = []
            for other, other_kind, center, shape in by_signal[net, layers[0]]:
                if other == uid or line.distance(shape) > radius + .000001:
                    continue
                common = line.intersection(center)
                if common.is_empty:
                    # A legal tee can end just inside the side of another trace.
                    contacts.append(line.project(nearest_points(line, center)[0]))
                else:
                    for piece in getattr(common, 'geoms', [common]):
                        for coord in piece.coords:
                            contacts.append(line.project(Point(coord)))
                for t in (0, line.length):
                    if shape.distance(line.interpolate(t)) <= radius + .000001:
                        contacts.append(t)
            if contacts and max(contacts) - min(contacts) >= line.length - .000002:
                continue
            cuts.append([net, kind, uid])
            if contacts and max(contacts) - min(contacts) > .002:
                coords = [list(line.interpolate(t).coords[0]) for t in (min(contacts), max(contacts))]
                keep.append([net, [[layers[0], *coords, 2 * radius]]])
    return dict(cuts=cuts, routed=[], retained=keep)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    for key in ('geometry', 'report', 'output'):
        p.add_argument(key, type=Path)
    args = p.parse_args()
    data = plan(json.loads(args.geometry.read_text()), json.loads(args.report.read_text()))
    args.output.write_text(json.dumps(data, separators=(',', ':')))
    print(len(data['cuts']), 'edited objects,', len(data['retained']), 'retained segments')
