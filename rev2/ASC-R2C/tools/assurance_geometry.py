"""Fingerprint placed copper, drills, zones, keepouts and board edges in KiCad integer coordinates."""
import hashlib
import json
from pathlib import Path
import sys

import pcbnew as p


def digest(value):
    data = json.dumps(value, separators=(",", ":"), sort_keys=True).encode()
    return hashlib.sha256(data).hexdigest()


def contours(poly):
    def vertices(chain):
        return [tuple(chain.CPoint(pos)) for pos in range(chain.PointCount())]
    return [(vertices(poly.COutline(i)), [vertices(poly.CHole(i, j)) for j in range(poly.HoleCount(i))])
            for i in range(poly.OutlineCount())]


def inventory(path):
    b = p.LoadBoard(str(path))
    groups = {}
    def record(group, item, data):
        key = item.m_Uuid.AsString()
        table = groups.setdefault(group, {})
        if key in table:
            raise ValueError(f"Duplicate native identifier in {group}: {key}")
        table[key] = digest(data)
    def layers(item):
        return sorted(b.GetLayerName(x) for x in item.GetLayerSet().Seq())
    def assembly_flags(fp):
        attrs = fp.GetAttributes()
        names = ("FP_SMD", "FP_THROUGH_HOLE", "FP_BOARD_ONLY", "FP_DNP",
                 "FP_EXCLUDE_FROM_BOM", "FP_EXCLUDE_FROM_POS_FILES")
        active = [name for name in names if getattr(p, name) & attrs]
        known = sum(getattr(p, name) for name in active)
        # KiCad 10 moved this setting out of the attribute bitfield and
        # reused its former numeric value for DNP. Compare named semantics.
        if hasattr(fp, "AllowSolderMaskBridges"):
            allow_bridges = fp.AllowSolderMaskBridges()
        else:
            allow_bridges = bool(attrs & p.FP_ALLOW_SOLDERMASK_BRIDGES)
            known |= attrs & p.FP_ALLOW_SOLDERMASK_BRIDGES
        if attrs != known:
            raise ValueError(f"Unhandled footprint attributes at {fp.GetReference()}")
        if allow_bridges:
            active.append("allow_soldermask_bridges")
        return active

    def via_type(item):
        for name in dir(p):
            if name.startswith("VIATYPE_") and getattr(p, name) == item.GetViaType():
                return name
        raise ValueError("Unhandled via type")

    for fp in b.GetFootprints():
        record("footprints", fp, [fp.GetReference(), fp.GetValue(), fp.GetFPIDAsString(), tuple(fp.GetPosition()),
                                  fp.GetOrientationDegrees(), b.GetLayerName(fp.GetLayer()), assembly_flags(fp)])
        for pad in fp.Pads():
            record("pads", pad, [fp.GetReference(), pad.GetNumber(), pad.GetNetname(), tuple(pad.GetPosition()),
                                 pad.GetOrientationDegrees(), tuple(pad.GetSize()), pad.GetShape(), pad.GetAttribute(),
                                 tuple(pad.GetDrillSize()), pad.GetDrillShape(), layers(pad), pad.GetRoundRectRadiusRatio(),
                                 pad.GetChamferRectRatio(), pad.GetChamferPositions(), pad.GetSolderMaskExpansion(p.F_Mask),
                                 pad.GetSolderMaskExpansion(p.B_Mask), tuple(pad.GetSolderPasteMargin(p.F_Paste)),
                                 tuple(pad.GetSolderPasteMargin(p.B_Paste))])
    for item in b.GetTracks():
        if isinstance(item, p.PCB_VIA):
            record("vias", item, [item.GetNetname(), tuple(item.GetPosition()), layers(item), item.GetWidth(p.F_Cu),
                                  item.GetDrillValue(), via_type(item)])
        else:
            mid = tuple(item.GetMid()) if isinstance(item, p.PCB_ARC) else None
            record("traces", item, [item.GetClass(), item.GetNetname(), b.GetLayerName(item.GetLayer()),
                                    tuple(item.GetStart()), mid, tuple(item.GetEnd()), item.GetWidth()])
    for edge in b.GetDrawings():
        if edge.GetLayer() != p.Edge_Cuts:
            continue
        if edge.GetClass() != "PCB_SHAPE" or edge.GetShape() not in (p.SHAPE_T_SEGMENT, p.SHAPE_T_ARC):
            raise ValueError(f"Unsupported outline element {edge.GetClass()}")
        mid = tuple(edge.GetArcMid()) if edge.GetShape() == p.SHAPE_T_ARC else None
        record("outline", edge, [edge.GetShape(), tuple(edge.GetStart()), mid, tuple(edge.GetEnd()), edge.GetWidth()])
    for z in [*b.Zones(), *(z for fp in b.GetFootprints() for z in fp.Zones())]:
        block_pour = z.GetDoNotAllowCopperPour if hasattr(z, "GetDoNotAllowCopperPour") else z.GetDoNotAllowZoneFills
        record("zone_definitions", z, [z.GetZoneName(), z.GetNetname(), layers(z), z.GetAssignedPriority(),
                                        z.GetIsRuleArea(), block_pour(), z.GetDoNotAllowFootprints(), z.GetDoNotAllowPads(),
                                        z.GetDoNotAllowTracks(), z.GetDoNotAllowVias(), z.GetLocalClearance(),
                                        z.GetThermalReliefGap(), z.GetThermalReliefSpokeWidth(), z.GetMinThickness(),
                                        z.GetPadConnection(), contours(z.Outline())])
        record("submitted_zone_fills", z, {b.GetLayerName(l): contours(z.GetFilledPolysList(l))
                                           for l in z.GetLayerSet().Seq()})
    return groups


if __name__ == "__main__":
    report = inventory(Path(sys.argv[1]))
    Path(sys.argv[2]).write_text(json.dumps(report, sort_keys=True) + "\n")
    print({k: len(v) for k, v in report.items()})
