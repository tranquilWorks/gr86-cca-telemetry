"""Convert eight-vertex STEP clearance boxes to solid models that survive a KiCad STEP re-export."""
from itertools import product
from pathlib import Path
import re
import sys

POINT = r"CARTESIAN_POINT\('[^']*',\(([^)]+)\)\)"
def number_list(coords):
    return ",".join(format(n, ".12f").rstrip("0") for n in coords)

def solid_box(source):
    header, data = source.split("DATA;\n", 1)
    points = [tuple(map(float, xyz.split(","))) for xyz in re.findall(POINT, data)]
    axes = [sorted({p[i] for p in points}) for i in range(3)]
    if len(points) != 8 or any(len(axis) != 2 for axis in axes) or set(points) != set(product(*axes)):
        raise ValueError("Expected eight vertices of an axis-aligned rectangular envelope")
    label = re.search(r"FACETED_BREP\('([^']*)'", data)[1]
    # Preserve the original product, metadata and units. Replace the anonymous
    # face loops with explicit vertices, shared edges and six bounded planes.
    entities = data.split("#8 =", 1)[0].rstrip().splitlines()
    def entity(definition):
        ref = f"#{len(entities) + 1}"
        entities.append(f"{ref} = {definition};")
        return ref
    pts = [entity(f"CARTESIAN_POINT('',({number_list(p)}))") for p in points]
    verts = [entity(f"VERTEX_POINT('',{p})") for p in pts]
    edges = {}
    faces = []
    for dimension in range(3):
        a, b = (dimension + 1) % 3, (dimension + 2) % 3
        for side in (0, 1):
            # The tangents a,b give an outward normal on the positive face.
            order = [(0, 0), (1, 0), (1, 1), (0, 1)]
            if side == 0:
                order.reverse()
            ids = []
            for ia, ib in order:
                point = list(points[0])
                point[dimension], point[a], point[b] = axes[dimension][side], axes[a][ia], axes[b][ib]
                ids.append(points.index(tuple(point)))
            loop = []
            for start, end in zip(ids, ids[1:] + ids[:1]):
                key = tuple(sorted((start, end)))
                if key not in edges:
                    i, j = key
                    delta = tuple((y > x) - (y < x) for x, y in zip(points[i], points[j]))
                    direction = entity(f"DIRECTION('',({number_list(delta)}))")
                    vector = entity(f"VECTOR('',{direction},1.)")
                    line = entity(f"LINE('',{pts[i]},{vector})")
                    edges[key] = entity(f"EDGE_CURVE('',{verts[i]},{verts[j]},{line},.T.)")
                sense = ".T." if start < end else ".F."
                loop.append(entity(f"ORIENTED_EDGE('',*,*,{edges[key]},{sense})"))
            ring = entity(f"EDGE_LOOP('',({','.join(loop)}))")
            boundary = entity(f"FACE_OUTER_BOUND('',{ring},.T.)")
            normal = [0, 0, 0]
            normal[dimension] = 1 if side else -1
            tangent = [int(i == a) for i in range(3)]
            n = entity(f"DIRECTION('',({number_list(normal)}))")
            t = entity(f"DIRECTION('',({number_list(tangent)}))")
            local = entity(f"AXIS2_PLACEMENT_3D('',{pts[ids[0]]},{n},{t})")
            plane = entity(f"PLANE('',{local})")
            faces.append(entity(f"ADVANCED_FACE('',({boundary}),{plane},.T.)"))
    shell = entity(f"CLOSED_SHELL('',({','.join(faces)}))")
    solid = entity(f"MANIFOLD_SOLID_BREP('{label}',{shell})")
    length = entity("(LENGTH_UNIT() NAMED_UNIT(*) SI_UNIT(.MILLI.,.METRE.))")
    angle = entity("(NAMED_UNIT(*) PLANE_ANGLE_UNIT() SI_UNIT($,.RADIAN.))")
    solid_angle = entity("(NAMED_UNIT(*) SI_UNIT($,.STERADIAN.) SOLID_ANGLE_UNIT())")
    uncertainty = entity(f"UNCERTAINTY_MEASURE_WITH_UNIT(LENGTH_MEASURE(1.E-7),{length},'distance','')")
    context = entity(f"(GEOMETRIC_REPRESENTATION_CONTEXT(3) GLOBAL_UNCERTAINTY_ASSIGNED_CONTEXT(({uncertainty})) "
                     f"GLOBAL_UNIT_ASSIGNED_CONTEXT(({length},{angle},{solid_angle})) REPRESENTATION_CONTEXT('3D',''))")
    representation = entity(f"ADVANCED_BREP_SHAPE_REPRESENTATION('{label}',({solid}),{context})")
    entity(f"SHAPE_DEFINITION_REPRESENTATION(#7,{representation})")
    return header + "DATA;\n" + "\n".join(entities) + "\nENDSEC;\nEND-ISO-10303-21;\n"

if __name__ == "__main__":
    for item in map(Path, sys.argv[1:]):
        source = item.read_text()
        if "FACETED_BREP(" in source:
            item.write_text(solid_box(source))
            print(item.name)
