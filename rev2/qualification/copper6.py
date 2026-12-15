"""Compare six-layer Gerber and Excellon connectivity with an absolute-origin KiCad IPC-D-356."""
import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
import re

from gerbonara import GerberFile
from shapely import STRtree, union_all
from shapely.geometry import GeometryCollection, LineString, Point

from cam_geometry import components, object_shape
from drill_artwork import read_excellon


def film_islands(path, holes):
    drawing = GeometryCollection()
    dark = []
    for obj in GerberFile.open(path).objects:
        shape = object_shape(obj)
        if obj.polarity_dark:
            dark.append(shape)
        else:
            drawing = union_all([drawing, *dark]).difference(shape)
            dark.clear()
    return components(union_all([drawing, *dark]).difference(holes))


def compare(films, test, visitor=None):
    suffixes = (".gtl", ".g1", ".g2", ".g3", ".g4", ".gbl", "-PTH.drl", "-NPTH.drl")
    files = []
    for suffix in suffixes:
        path, = films.glob("*" + suffix)
        files.append(path)
    holes = {}
    for kind, path in zip(("PTH", "NPTH"), files[6:]):
        shapes = []
        for hit in read_excellon(path, kind, 6):
            axis = Point(hit.start) if hit.start == hit.end else LineString([hit.start, hit.end])
            shapes.append(axis.buffer(hit.diameter / 2, quad_segs=64))
        holes[kind] = shapes
    cutouts = union_all(holes["PTH"] + holes["NPTH"])
    layers, trees, offsets = {}, {}, {}
    parents = []
    for layer, path in enumerate(files[:6], start=1):
        islands = film_islands(path, cutouts)
        offsets[layer] = len(parents)
        parents.extend(range(len(parents), len(parents) + len(islands)))
        layers[layer] = islands
        trees[layer] = STRtree(islands)

    def root(i):
        while parents[i] != i:
            parents[i] = parents[parents[i]]
            i = parents[i]
        return i

    anchors = []
    for hole in holes["PTH"]:
        near = []
        for layer, tree in trees.items():
            for j in tree.query(hole, predicate="intersects"):
                # Require a nonzero arc of plated interface after the nominal bore is cut.
                if layers[layer][j].intersection(hole.boundary).length > 0.0001:
                    near.append(offsets[layer] + int(j))
        if not near:
            raise ValueError(f"No copper land at plated bore {hole.centroid}")
        anchors.append(near[0])
        for island in near[1:]:
            parents[root(island)] = root(near[0])

    lines = test.read_text().splitlines()
    if not lines or lines[-1].rstrip(" ") != "999" or not any(row.rstrip(" ") == "P  UNITS CUST 0" for row in lines):
        raise ValueError("Expected tenth-mil IPC units and a complete file")
    nets, labels = defaultdict(set), defaultdict(set)
    counts, unmatched = Counter(), []
    barrels, tooling = STRtree(holes["PTH"]), STRtree(holes["NPTH"])
    for row in lines:
        code = row[:3]
        if code in ("P  ", "999"):
            continue
        match = re.search(r"A(\d{2})X([+-]\d+)Y([+-]\d+)", row)
        if code not in ("317", "327", "367") or not match:
            raise ValueError(f"Unsupported test record {row}")
        layer, x, y = map(int, match.groups())
        pt = Point(x * .00254, y * .00254)
        counts[code] += 1
        if code == "367":
            if len(tooling.query(pt, predicate="intersects")) != 1:
                unmatched.append(row)
            continue
        if code == "317":
            found = [anchors[i] for i in barrels.query(pt, predicate="intersects")]
        else:
            found = [offsets[layer] + int(j) for j in trees[layer].query(pt, predicate="intersects")]
        if len(found) != 1:
            unmatched.append(row)
            continue
        name = row[3:17].strip()
        # KiCad's N/C labels are unconnected individual points, not one common net.
        if name == "N/C":
            name = f"N/C {row[20:31].strip()} {x} {y}"
        island = root(found[0])
        nets[name].add(island)
        labels[island].add(name)
    unprobed = {root(i) for i in range(len(parents))} - labels.keys()
    details = []
    for layer, islands in layers.items():
        names = []
        for i, shape in enumerate(islands):
            key = root(offsets[layer] + i)
            names.append(frozenset(labels.get(key, ())))
            if key in unprobed:
                details.append(dict(group=key, layer=layer, island=i, area_mm2=shape.area,
                                    bounds_mm=list(shape.bounds), centroid_mm=list(shape.centroid.coords[0])))
        if visitor:
            visitor(layer, islands, names)
    if not (counts["317"] or counts["327"]):
        raise ValueError("No electrical test points supplied")
    return {
        "method": "absolute X/Y, flattened copper, subtracted drills and plated interfaces",
        "layers": {layer: len(shapes) for layer, shapes in layers.items()},
        "records": dict(counts), "nets": len(nets), "plated_barrels": len(anchors),
        "unprobed_conductive_groups": len(unprobed),
        "unprobed_islands": details,
        "unmatched": unmatched,
        "shorts": sorted(sorted(names) for names in labels.values() if len(names) > 1),
        "opens": {name: len(islands) for name, islands in nets.items() if len(islands) > 1},
        "test_sha256": sha256(test.read_bytes()).hexdigest(),
        "film_sha256": {path.name: sha256(path.read_bytes()).hexdigest() for path in files},
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("films", "test", "result"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    result = compare(args.films, args.test)
    args.result.write_text(json.dumps(result, indent=2) + "\n")
    print(result["records"], {k: len(result[k]) for k in ("unmatched", "shorts", "opens")})
    if result['unprobed_islands']:
        print('Unclassified copper, Gerber coordinates in mm', result['unprobed_islands'])
    raise SystemExit(int(any(result[k] for k in ("unmatched", "shorts", "opens", "unprobed_conductive_groups"))))
