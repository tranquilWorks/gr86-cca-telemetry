"""Compare KiCad's metric absolute Excellon hits and G85 slots with the native drills."""
from collections import Counter
from dataclasses import dataclass
import hashlib
import math
from pathlib import Path
import re
import subprocess



@dataclass(frozen=True)
class Hole:
    kind: str
    diameter: float
    start: tuple
    end: tuple

    def coordinates(self):
        first, last = sorted((self.start, self.end))
        return (self.diameter, *first, *last)


def native_holes(board):
    import pcbnew

    holes = []
    for track in board.GetTracks():
        if not isinstance(track, pcbnew.PCB_VIA):
            continue
        if track.GetViaType() != pcbnew.VIATYPE_THROUGH:
            raise ValueError("Blind or buried vias require separate drill spans")
        x, y = map(pcbnew.ToMM, track.GetPosition())
        holes.append((track.m_Uuid.AsString(), Hole("PTH", pcbnew.ToMM(track.GetDrillValue()), (x, -y), (x, -y))))
    for footprint in board.GetFootprints():
        for pad in footprint.Pads():
            dx, dy = map(pcbnew.ToMM, pad.GetDrillSize())
            if not dx and not dy:
                continue
            if min(dx, dy) <= 0 or pad.GetAttribute() not in (pcbnew.PAD_ATTRIB_PTH, pcbnew.PAD_ATTRIB_NPTH):
                raise ValueError(f"Unsupported drill at {footprint.GetReference()}.{pad.GetNumber()}")
            x, y = map(pcbnew.ToMM, pad.GetPosition())
            # Transform the slot's long axis into the absolute fabrication coordinate system.
            angle = math.radians(pad.GetOrientationDegrees() + (90 if dy > dx else 0))
            half_travel = abs(dx - dy) / 2
            ox, oy = half_travel * math.cos(angle), half_travel * math.sin(angle)
            kind = "NPTH" if pad.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH else "PTH"
            name = f"{footprint.GetReference()}.{pad.GetNumber() or 'locator'}"
            holes.append((name, Hole(kind, min(dx, dy), (x-ox, -y-oy), (x+ox, -y+oy))))
    return holes


NUMBER = r"-?\d+(?:\.\d+)?"
XY = rf"X({NUMBER})Y({NUMBER})"
HIT = re.compile(XY + rf"(?:G85{XY})?")


def read_excellon(path, kind, layers):
    lines = [line.strip() for line in path.read_text(encoding="ascii").splitlines() if line.strip()]
    plating = "NonPlated" if kind == "NPTH" else "Plated"
    if f"; #@! TF.FileFunction,{plating},1,{layers},{kind}" not in lines:
        raise ValueError(f"{path.name} plating or layer span differs from its file role")
    commands = [line for line in lines if not line.startswith(";")]
    if (not commands or commands[0] != "M48" or "METRIC" not in commands or "G90" not in commands or
            commands[-1] != "M30" or commands.count("%") != 1):
        raise ValueError(f"{path.name} requires the metric absolute KiCad Excellon format")
    header_end = commands.index("%")
    tools = {}
    for line in commands[1:header_end]:
        if line in ("FMAT,2", "METRIC"):
            continue
        tool = re.fullmatch(rf"T(\d+)C({NUMBER})", line)
        if not tool or tool[1] in tools or float(tool[2]) <= 0:
            raise ValueError(f"Unexpected Excellon tool declaration {line}")
        tools[tool[1]] = float(tool[2])
    selected = None
    holes = []
    for line in commands[header_end+1:-1]:
        if line in ("G05", "G90"):
            continue
        if re.fullmatch(r"T\d+", line):
            selected = tools[line[1:]]
            continue
        hit = HIT.fullmatch(line)
        if not hit or selected is None:
            raise ValueError(f"Unexpected Excellon hit or slot {line}")
        start = (float(hit[1]), float(hit[2]))
        end = start if hit[3] is None else (float(hit[3]), float(hit[4]))
        holes.append(Hole(kind, selected, start, end))
    return holes


def check(board, directory, stem):
    # KiCad exports rounded decimal millimetres. A missing hit, a shifted hole
    # or a slot collapsed to a point must independently fail on either side.
    actual = []
    hashes = {}
    for kind in ("PTH", "NPTH"):
        path = directory / f"{stem}-{kind}.drl"
        actual.extend(read_excellon(path, kind, board.GetCopperLayerCount()))
        hashes[path.name] = hashlib.sha256(path.read_bytes()).hexdigest()
    remaining = {kind: [h.coordinates() for h in actual if h.kind == kind] for kind in ("PTH", "NPTH")}
    counts = Counter()
    diameters = Counter()
    for name, hole in native_holes(board):
        source = hole.coordinates()
        diameter, x1, y1, x2, y2 = source
        reversed_slot = (diameter, x2, y2, x1, y1)
        possible = remaining[hole.kind]
        matches = [i for i, drilled in enumerate(possible)
                   if any(all(abs(a-b) <= 0.000501 for a, b in zip(shape, drilled))
                          for shape in (source, reversed_slot))]
        if len(matches) != 1:
            raise ValueError(f"{name} has {len(matches)} matching {hole.kind} drills near {hole.start}")
        possible.pop(matches[0])
        counts[hole.kind + ("_hits" if hole.start == hole.end else "_slots")] += 1
        diameters[f"{hole.kind}_{hole.diameter:.3f}_mm"] += 1
    if any(remaining.values()):
        raise ValueError(f"Extra Excellon drills after matching the native board: {remaining}")
    return {"counts": dict(sorted(counts.items())), "tool_counts": dict(sorted(diameters.items())),
            "sha256": hashes, "coordinate_tolerance_mm": 0.000501}


def export_and_check(cli, board_path, board, out):
    out.mkdir()
    subprocess.run([cli, "pcb", "export", "drill", "--drill-origin", "absolute", "--excellon-units", "mm",
                    "--excellon-zeros-format", "decimal", "--excellon-oval-format", "alternate",
                    "--excellon-separate-th", "-o", out, board_path], check=True)
    return check(board, out, Path(board_path).stem)
