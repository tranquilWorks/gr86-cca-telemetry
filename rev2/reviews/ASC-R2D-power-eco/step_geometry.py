"""Check the selected solid bodies in KiCad's exported STEP assembly, including both rear can clearances."""
import gzip
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

REQUIRED = {"C131", "C507", "Q1103", "L121", "L151", "D121", "U122"}

def inspect(path, required=REQUIRED):
    data = gzip.decompress(path.read_bytes()) if path.suffix == ".gz" else path.read_bytes()
    text = data.decode()
    records = {int(n): record for n, record in re.findall(r"#(\d+)\s*=\s*([^;]+);", text)}
    def references(record):
        return [int(n) for n in re.findall(r"#(\d+)", record)]
    def nums(n):
        token = re.search(r"\(\s*'[^']*'\s*,\s*\(([^)]+)\)", records[n])
        return [float(x) for x in token[1].split(",")]
    def reachable(start):
        visited = set()
        pending = [start]
        while pending:
            n = pending.pop()
            if n not in visited:
                visited.add(n)
                pending.extend(references(records[n]))
        return visited
    bodies, placement = {}, {}
    for record in records.values():
        if record.startswith("SHAPE_DEFINITION_REPRESENTATION"):
            shape, representation = references(record)
            definition, = references(records[shape])
            bodies[definition] = representation
        if record.startswith("CONTEXT_DEPENDENT_SHAPE_REPRESENTATION"):
            relation, instance = references(record)
            usage, = references(records[instance])
            transformation = references(records[relation])[-1]
            local, assembled = references(records[transformation])
            placement[usage] = (local, assembled)
    found = {}
    for usage, record in records.items():
        match = re.match(r"NEXT_ASSEMBLY_USAGE_OCCURRENCE\('[^']*','([^']+)'", record)
        if not match or match[1] not in required:
            continue
        ref = match[1]
        _, part = references(record)
        shape = reachable(bodies[part])
        solids = [n for n in shape if records[n].startswith("MANIFOLD_SOLID_BREP")]
        if len(solids) != 1:
            raise ValueError(f"{ref} has {len(solids)} solid bodies in exported STEP")
        geometry = reachable(solids[0])
        faces = [n for n in geometry if records[n].startswith("ADVANCED_FACE")]
        vertices = [nums(references(records[n])[0]) for n in geometry if records[n].startswith("VERTEX_POINT")]
        if len(vertices) < 8 or len(faces) < 6:
            raise ValueError(f"{ref} lacks closed solid geometry")
        local, assembled = placement[usage]
        local_origin, local_z, local_x = map(nums, references(records[local]))
        if local_origin != [0, 0, 0] or local_z != [0, 0, 1] or local_x != [1, 0, 0]:
            raise ValueError("Unexpected STEP part coordinate system")
        origin, z, x = map(nums, references(records[assembled]))
        y = [z[(i+1)%3]*x[(i+2)%3] - z[(i+2)%3]*x[(i+1)%3] for i in range(3)]
        world = [[origin[i] + point[0]*x[i] + point[1]*y[i] + point[2]*z[i] for i in range(3)] for point in vertices]
        span = [round(max(axis)-min(axis), 5) for axis in zip(*vertices)]
        found[ref] = {"faces": len(faces), "vertices": len(vertices), "local_vertex_span_mm": span,
                      "board_Z_at_vertex_extremes_mm": [round(min(v[2] for v in world),5), round(max(v[2] for v in world),5)]}
        if ref in {"C131", "C507"} and (span != [7,7,6.7] or len(faces) != 6 or max(v[2] for v in world) > 0):
            raise ValueError(f"{ref} has incorrect rear clearance geometry")
    if set(found) != required:
        raise ValueError(f"Missing STEP components {sorted(required-set(found))}")
    return {"step_sha256": sha256(data).hexdigest(), "components": found}

if __name__ == "__main__":
    print(json.dumps(inspect(Path(sys.argv[1])), indent=2))
