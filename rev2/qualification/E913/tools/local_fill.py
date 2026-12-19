
"""Deterministic incremental ground fill for the two E9.13 edit windows only."""
from difflib import SequenceMatcher
from hashlib import sha256
from math import hypot
from pathlib import Path

import pcbnew as k
from selection import HOME, require


def distance(p, a, b):
    x, y = p
    u, v = a
    dx, dy = b[0]-u, b[1]-v
    along = max(0, min(1, ((x-u)*dx+(y-v)*dy)/(dx*dx+dy*dy or 1)))
    return hypot(x-u-along*dx, y-v-along*dy)


def deviation(a, b):
    return max((min(distance(p, q, r) for q, r in zip(b, b[1:])) for p in a[1:-1]), default=0)


def points(line):
    return [(p.x, p.y) for p in (line.CPoint(i) for i in range(line.PointCount()))]


def ground(board, layer):
    z, = [t for t in board.Zones() if t.GetZoneName()=="GND_OUTER_RETURN" and t.GetLayer()==layer]
    require(z.GetNetname()=="GND", "ground net")
    return z


def preserve(board):
    # KiCad 9 tessellation depends on sweep-line intersections at remote x.
    # Always start with a complete refill. Keep its vertices at both edits.
    # Elsewhere require the known, sub-max_error chord changes, then retain
    # the issued contour verbatim. Never transplant an island across an edit.
    path = HOME.parent/"E912/cad/GR86_Rev1.kicad_pcb"
    require(sha256(path.read_bytes()).hexdigest()=="47a58c4d443af9c35d8a807fb25356628cd42eb8ef19091025d2c4cd660c705a", path)
    control = k.LoadBoard(str(path))
    for layer, limits in ((k.F_Cu,(17,23.95,21.35,26.9)),(k.B_Cu,(67.8,74.95,74.6,80.6))):
        x1,y1,x2,y2 = [round(v*1e6) for v in limits]
        target = ground(board, layer)
        before = ground(control, layer).GetFilledPolysList(layer)
        fresh = target.GetFilledPolysList(layer)
        require(before.OutlineCount()==fresh.OutlineCount(), "ground island count")
        out = k.SHAPE_POLY_SET()
        changes = []
        worst = 0
        for idx in range(fresh.OutlineCount()):
            require(before.HoleCount(idx)==fresh.HoleCount(idx)==0, "fractured polygons required")
            a,b = (points(q.COutline(idx)) for q in (before,fresh))
            if a==b:
                out.AddOutline(fresh.COutline(idx))
                continue
            result = []
            for op,i,j,u,v in SequenceMatcher(None,a,b,autojunk=False).get_opcodes():
                if op=="equal":
                    result.extend(b[u:v])
                    continue
                inside = [x1<x<x2 and y1<y<y2 for x,y in a[i:j]+b[u:v]]
                if all(inside):
                    result.extend(b[u:v])
                    continue
                require(not any(inside) and i and u and j<len(a) and v<len(b), "mixed refill boundary")
                old,new = a[i-1:j+1],b[u-1:v+1]
                require((old[0],old[-1])==(new[0],new[-1]), "unanchored refill")
                worst = max(worst, deviation(old,new), deviation(new,old))
                require(worst<=5000, "exceeds 5 um project chord error")
                changes.append((idx,old,new))
                result.extend(a[i:j])
            contour = k.SHAPE_LINE_CHAIN()
            for x,y in result:
                contour.Append(x,y,True)
            contour.SetClosed(True)
            require(points(contour)==result,"vertex loss")
            out.AddOutline(contour)
        fingerprint = sha256(repr(changes).encode()).hexdigest()
        known = {
            k.F_Cu: "35d0def0f10c74de3c3be20977ba6e701df19e333c284a57be2bf52c343a76ab",
            k.B_Cu: "22a394dbb0ffe150af27cdab7efb4b335ee7db7a89c448c1e3fbe1672ba41ebc",
        }
        require(fingerprint==known[layer], "unreviewed contour delta")
        print("GND anchor",layer,len(changes),round(worst,4),"nm",fingerprint)
        target.SetFilledPolysList(layer,out)
