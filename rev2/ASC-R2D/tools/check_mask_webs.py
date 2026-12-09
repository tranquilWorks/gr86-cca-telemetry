"""Measure mask webs and separate pad spacings in both outer copper/mask plot pairs."""
import argparse
import hashlib
import json
from pathlib import Path

from gerbonara import GerberFile
from shapely import STRtree, shortest_line, union_all

from cam_geometry import components, object_shape

TARGET_MM = 0.20
# Plot coordinates are quantized and Gerber arcs are polygonized in cam_geometry.
TOLERANCE_MM = 0.0001


def gaps(shapes):
    """Return each distinct pair within the measurement band, including touching shapes."""
    tree = STRtree(shapes)
    for i, shape in enumerate(shapes):
        for j in sorted(tree.query(shape, predicate="dwithin", distance=TARGET_MM + TOLERANCE_MM)):
            if j <= i:
                continue
            separation = shortest_line(shape, shapes[j])
            yield i, j, separation.length, [round(v, 4) for v in separation.centroid.coords[0]]


def aperture_components(objects):
    # Mask Gerbers have negative file polarity. Dark drawing primitives mark openings.
    # Apply clear regions in draw order. Union consecutive dark draws in one operation.
    from shapely.geometry import GeometryCollection
    result = GeometryCollection()
    dark = []
    for obj in objects:
        part = object_shape(obj)
        if obj.polarity_dark:
            dark.append(part)
        else:
            result = union_all([result, *dark]).difference(part)
            dark.clear()
    return sorted(components(union_all([result, *dark])), key=lambda g: g.bounds)


def check_side(copper, mask):
    pads = []
    for obj in copper.objects:
        attrs = obj.attrs if isinstance(obj.attrs, dict) else {}
        pin = attrs.get(".P", ())
        if obj.polarity_dark and len(pin) >= 2 and pin[1]:
            pads.append((f"{pin[0]}.{pin[1]}", object_shape(obj)))
    if not pads:
        raise ValueError("No pad identities in the copper film")
    names, lands = zip(*pads)
    tree = STRtree(lands)
    openings = aperture_components(mask.objects)
    if not openings:
        raise ValueError("Empty mask artwork")
    owners = [sorted({names[j] for j in tree.query(g, predicate="intersects")
                      if g.intersection(lands[j]).area > 0.0001}) for g in openings]
    mask_gaps, copper_gaps = [], []
    mask_at_limit = copper_at_limit = 0
    for i, j, gap, xy in gaps(openings):
        if gap < TARGET_MM - TOLERANCE_MM:
            mask_gaps.append(dict(mm=round(gap, 5), xy_mm=xy, pads=[owners[i], owners[j]]))
        else:
            mask_at_limit += 1
    for i, j, gap, xy in gaps(lands):
        if names[i] == names[j]:
            continue
        if gap < TARGET_MM - TOLERANCE_MM:
            copper_gaps.append(dict(mm=round(gap, 5), xy_mm=xy, pads=sorted((names[i], names[j]))))
        else:
            copper_at_limit += 1
    def ordered(rows):
        return sorted(rows, key=lambda r: (r["mm"], r["xy_mm"], r["pads"]))
    return dict(openings=len(openings), tagged_pad_shapes=len(lands),
                shared_openings=[dict(pads=o, xy_mm=[round(v, 3) for v in g.centroid.coords[0]])
                                 for o, g in zip(owners, openings) if len(o) > 1],
                webs_below=ordered(mask_gaps), webs_at_limit=mask_at_limit,
                distinct_pad_spacings_below=ordered(copper_gaps), pad_spacings_at_limit=copper_at_limit)


def inspect(folder):
    report = dict(target_mm=TARGET_MM, numerical_band_mm=TOLERANCE_MM,
                  sha256={}, sides={})
    for side, layer_nr, copper_ext, mask_ext in (("Top", "L1", "gtl", "gts"), ("Bot", "L4", "gbl", "gbs")):
        layers = []
        for ext, function, polarity in ((copper_ext, ("Copper", layer_nr, side), "Positive"),
                                        (mask_ext, ("Soldermask", side), "Negative")):
            files = list(folder.glob("*." + ext))
            if len(files) != 1:
                raise ValueError(f"Expected exactly one {ext} film")
            file = files[0]
            layer = GerberFile.open(file)
            if (tuple(layer.file_attrs.get(".FileFunction", ())) != function or
                    tuple(layer.file_attrs.get(".FilePolarity", ())) != (polarity,)):
                raise ValueError(f"Unexpected {side} film function or polarity for {file.name}")
            report["sha256"][file.name] = hashlib.sha256(file.read_bytes()).hexdigest()
            layers.append(layer)
        report["sides"][side] = check_side(*layers)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plots", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.write_text(json.dumps(inspect(args.plots), indent=2) + "\n")
