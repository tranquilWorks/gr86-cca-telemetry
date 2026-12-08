"""Trace the all-rules report to placed parts, copper flashes, tracks and plated holes."""
import argparse
import csv
import hashlib
import json
import math
import re
import sys
from pathlib import Path

parser = argparse.ArgumentParser(description=__doc__)
for name in ("source", "diagnostic", "films", "inventory", "output"):
    parser.add_argument(name, type=Path)
parser.add_argument("--cam-libs", type=Path, help="Python 3.11 Gerbonara and Shapely directory")
args = parser.parse_args()
if args.cam_libs:
    sys.path.insert(0, str(args.cam_libs))

import pcbnew as pcb
from gerbonara import GerberFile
from gerbonara.graphic_objects import Flash, Line
from gerbonara.utils import MM
from shapely.geometry import Point
from cam_geometry import flatten, object_shape

erc, drc = (json.loads((args.diagnostic / f"{kind}.json").read_text()) for kind in ("erc", "drc"))
if erc["ignored_checks"] or drc["ignored_checks"] or drc["unconnected_items"]:
    raise ValueError("Expected the all-rules diagnostic with routed connectivity")
board_file = args.source / "cad/GR86_Rev1.kicad_pcb"
board = pcb.LoadBoard(str(board_file))
tracks = {t.m_Uuid.AsString(): t for t in board.GetTracks()}
with args.inventory.open(newline="") as stream:
    inventory = {row["Designator"]: row for row in csv.DictReader(stream)}
matches = {}
for v in drc["schematic_parity"]:
    ref = v["items"][0]["description"].removeprefix("Footprint ")
    if v["type"] != "footprint_filters_mismatch" or ref in matches:
        raise ValueError(f"Unexpected parity finding at {ref}")
    fp = board.FindFootprintByReference(ref)
    if ref in inventory:
        row = inventory[ref]
    elif ref in ("R1217", "TP154"):
        if not (fp.GetAttributes() & (pcb.FP_DNP | pcb.FP_EXCLUDE_FROM_BOM)):
            raise ValueError(f"Expected an excluded native position at {ref}")
        row = {"Footprint": fp.GetFPIDAsString(), "MPN": None, "LCSC Part #": None}
    else:
        raise ValueError(f"Unexpected missing assembly position at {ref}")
    if fp.GetFPIDAsString() != row["Footprint"] or not v["description"].startswith(row["Footprint"] + " "):
        raise ValueError(f"Exact assigned footprint differs from inventory at {ref}")
    matches[ref] = {key: row[key] for key in ("Footprint", "MPN", "LCSC Part #")}
erc_items = [v for sheet in erc["sheets"] for v in sheet["violations"]]
if (any(v["type"] != "footprint_filter" for v in erc_items) or len(erc_items) != len(matches)
        or {v["items"][0]["description"].split()[1] for v in erc_items} != set(matches)):
    raise ValueError("Schematic and board footprint-filter observations differ")

def xy(position):
    return pcb.ToMM(position.x), -pcb.ToMM(position.y)

drill_path, = args.films.glob("*-PTH.drl")
tools, holes, tool = {}, [], None
for line in drill_path.read_text().splitlines():
    if m := re.fullmatch(r"T(\d+)C([\d.]+)", line):
        tools[m[1]] = float(m[2])
    elif m := re.fullmatch(r"T(\d+)", line):
        tool = tools[m[1]]
    elif m := re.fullmatch(r"X([-\d.]+)Y([-\d.]+)", line):
        holes.append((float(m[1]), float(m[2]), tool))
layers = {}
files = [board_file, drill_path, args.inventory, args.diagnostic / "drc.json", args.diagnostic / "erc.json"]
rows = []
for v in drc["violations"]:
    if v["type"] != "track_not_centered_on_via":
        raise ValueError(v["description"])
    track, via = [tracks[item["uuid"]] for item in v["items"]]
    net = track.GetNetname()
    if net != via.GetNetname() or track.m_Uuid.AsString() not in {
            t.m_Uuid.AsString() for t in board.GetConnectivity().GetConnectedTracks(via)}:
        raise ValueError(f"Disconnected track or wrong net at {net}")
    side = track.GetLayer()
    if side not in layers:
        ext = {pcb.F_Cu: "gtl", pcb.In1_Cu: "g1", pcb.In2_Cu: "g2", pcb.B_Cu: "gbl"}[side]
        path, = args.films.glob(f"*.{ext}")
        layers[side] = GerberFile.open(path)
        files.append(path)
    layer = layers[side]
    start, end, center = xy(track.GetStart()), xy(track.GetEnd()), xy(via.GetPosition())
    def near(a, b):
        return math.dist(a, b) <= 0.000002
    copper = [ob for ob in layer.objects if ob.polarity_dark and isinstance(ob.attrs, dict)
              and ob.attrs.get(".N") == (net,)]
    def film_xy(ob, suffix):
        return (MM(getattr(ob, "x" + suffix), ob.unit), MM(getattr(ob, "y" + suffix), ob.unit))
    line, = [ob for ob in copper if isinstance(ob, Line) and
             any(near(film_xy(ob, x), start) and near(film_xy(ob, y), end)
                 for x, y in (("1", "2"), ("2", "1")))]
    land, = [ob for ob in copper if isinstance(ob, Flash) and near(film_xy(ob, ""), center)
             and dict(ob.aperture.attrs or ()).get(".AperFunction") == ("ViaPad",)]
    hx, hy, diameter = next(h for h in holes if math.dist(h[:2], center) < 0.00071)
    if abs(diameter - pcb.ToMM(via.GetDrillValue())) > 0.000001:
        raise ValueError(f"Plated drill size differs at {center}")
    junction = object_shape(line).intersection(object_shape(land))
    junction = junction.difference(Point(hx, hy).buffer(diameter / 2, quad_segs=64))
    final_copper = flatten(layer, Point(*center).buffer(0.5).envelope)
    area = junction.intersection(final_copper).area
    if area <= 0.000001:
        raise ValueError(f"No plotted conductor to plated land overlap at {center} on {net}")
    rows.append(dict(net=net, layer=board.GetLayerName(side), via_xy_film_mm=center,
                     track_uuid=track.m_Uuid.AsString(), via_uuid=via.m_Uuid.AsString(),
                     nearest_endpoint_offset_mm=min(math.dist(start, center), math.dist(end, center)),
                     plated_drill_mm=diameter, copper_overlap_outside_drill_mm2=area))
if not matches or not rows:
    raise ValueError("No findings traced")
report = dict(footprint_name_filter=matches, off_center_track_ends=rows,
              sha256={p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in files})
args.output.write_text(json.dumps(report, indent=2) + "\n")
