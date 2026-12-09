"""Gerber geometry clipped to an inspection window, with draw order and polarity preserved."""
from math import cos, sin

from gerbonara.graphic_objects import Flash
from gerbonara.graphic_primitives import ArcPoly, Circle, Line, Rectangle
from gerbonara.utils import MM, approximate_arc
from shapely.geometry import GeometryCollection, LineString, Point, Polygon

ARC_ERROR_MM = 0.00002


def polygon(primitive):
    if isinstance(primitive, Rectangle):
        # In Gerbonara 1.5 the generic conversion at non-orthogonal angles
        # can collapse a corner pair or substitute an axis-aligned envelope.
        c, s = cos(primitive.rotation), sin(primitive.rotation)
        dx, dy = primitive.w / 2, primitive.h / 2
        return Polygon([(primitive.x + x*c - y*s, primitive.y + x*s + y*c)
                        for x, y in ((-dx, -dy), (dx, -dy), (dx, dy), (-dx, dy))])
    if isinstance(primitive, Circle):
        return Point(primitive.x, primitive.y).buffer(primitive.r, quad_segs=64)
    if isinstance(primitive, Line):
        endpoints = [(primitive.x1, primitive.y1), (primitive.x2, primitive.y2)]
        return LineString(endpoints).buffer(primitive.width / 2, quad_segs=64)
    contour = primitive if isinstance(primitive, ArcPoly) else primitive.to_arc_poly()
    points = contour.outline
    if any(contour.arc_centers):
        points = []
        for first, last, (clockwise, center) in contour.segments:
            if clockwise is None:
                points.append(first)
            else:
                points.extend(approximate_arc(*center, *first, *last, clockwise, max_error=ARC_ERROR_MM))
    if len(points) < 3:
        return GeometryCollection()
    shape = Polygon(points)
    # Gerber regions can describe holes with a zero-width cut to the outer contour.
    return shape if shape.is_valid else shape.buffer(0)


def object_shape(obj):
    group = GeometryCollection()
    for primitive in obj.to_primitives(MM):
        part = polygon(primitive)
        if primitive.polarity_dark == obj.polarity_dark:
            group = group.union(part)
        else:
            group = group.difference(part)
    return group


def flatten(layer, window):
    result = GeometryCollection()
    minx, miny, maxx, maxy = window.bounds
    for obj in layer.objects:
        # A flashed macro may contain the same rotated rectangles. Use its
        # physical envelope when culling features at the inspection boundary.
        flashed = object_shape(obj) if isinstance(obj, Flash) else None
        if flashed is None:
            (x0, y0), (x1, y1) = obj.bounding_box(MM)
        elif flashed.is_empty:
            continue
        else:
            x0, y0, x1, y1 = flashed.bounds
        if x0 < maxx and x1 > minx and y0 < maxy and y1 > miny:
            part = (flashed if flashed is not None else object_shape(obj)).intersection(window)
            result = result.union(part) if obj.polarity_dark else result.difference(part)
    return result


def components(geometry):
    if geometry.geom_type == "Polygon":
        return [geometry]
    return [item for part in getattr(geometry, "geoms", [])
            for item in components(part) if item.area > 1e-7]
