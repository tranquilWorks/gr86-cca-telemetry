"""Two independent, searchable overlays of the exported CPL on native contacts and plotted paste."""
from html import escape
import json
from math import dist
from pathlib import Path
import sys
from xml.etree import ElementTree as ET
import shapely as sh
from assembly import A,DIAG,P,THT,read,unique,flatten,xy


def path(points,plotted=False):
    return "M"+" ".join(f"{x:.4f},{-y if plotted else y:.4f}" for x,y in points)+"Z"


def shape(obj):
    return "".join(path(r.coords,True) for piece in sh.get_parts(obj.simplify(.003))
                   for r in [piece.exterior,*piece.interiors] if piece.geom_type=="Polygon")


def main(folder):
    assert __debug__
    data=json.loads((folder/"evidence/board.json").read_text())
    f=folder/"readback/films"
    edge=shape(flatten(next(f.glob("*.gm1"))))
    table=unique(read(A/"CPL-HOLD.csv"))
    for side,idx,ext in [("Top",0,"gtp"),("Bottom",5,"gbp")]:
        rows=[r for r in read(DIAG/"preferred-HOLD.csv") if r["site_side"]==side]
        mirror='translate(75.2,0) scale(-1,1)' if idx else ''
        paste=shape(flatten(next(f.glob("*."+ext))))
        pads="".join(path(a) for p in data["p"] if idx in p["l"] for a in p["poly"])
        title=f"{side}  /  {len(rows)} positions"+("  /  mirrored" if idx else "")
        svg=[f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="-36 -28 150 132" width="2400" height="2112">
<title>GR86 • E9.13 • HOLD • {title}</title>
<style>text{{font-family:DejaVu Sans,sans-serif}}.sm{{color:#08a18b}}.th{{color:#c95717}}.owner{{color:#7258bb}}
.mark{{fill:none;stroke:currentColor;stroke-width:.088}}.mark:hover,.mark:target{{stroke-width:.24;color:#c21555}}
.mark:hover .outline,.mark:target .outline{{fill:#fcd04d;fill-opacity:.27}}.cross{{stroke-width:.09}}.ref{{font-weight:bold;paint-order:stroke;fill:#122a44;stroke:white;stroke-width:.12}}</style>
<rect x="-36" y="-28" width="150" height="132" fill="#f6f8fa"/>
<text x="-25" y="-23" font-size="1.68" font-weight="bold" fill="#346285">GR86    /    B3-E9.13     •     ASSEMBLY REVIEW     /     HOLD</text>
<text x="-25" y="-16.8" font-size="4" font-weight="bold" fill="#142f44">{title}</text>
<text x="-25" y="-13.4" font-size="1.52" fill="#2f5269">Native lands in gray    /    printed paste in blue    /    + placement origin    /    ring at listed contact</text>
<g transform="{mirror}">
<path fill="#172731" fill-rule="evenodd" d="{edge}"/>
<path fill="#d3dce2" d="{pads}"/>
<path fill="#82bad9" fill-rule="evenodd" d="{paste}"/>''']
        for r in rows:
            ref=r["ref"]
            if ref in table:
                x,y=xy(table[ref],"Mid X","Mid Y")
            else:
                assert ref=="U401"
                x,y=data["fp"][ref]["xy"]
            assert dist([x,y],data["fp"][ref]["xy"])<.000002
            cx,cy=map(float,(r["contact_X_mm"],r["contact_Y_mm"]))
            style="owner" if ref=="U401" else "th" if ref in THT else "sm"
            origin="CPL" if ref in table else "owner datum"
            caption=escape(f'{ref} • {r["mpn"]} • {r["process"]} • X {x:g} Y {-y:g} mm ({origin}) • {r["native_deg"]}° • contact {r["contact"]}')
            court="".join(path(poly) for poly in data["fp"][ref]["court"])
            svg.append(f'''<g id="{ref}" class="mark {style}"><title>{caption}</title>
<path class="outline" d="{court}" pointer-events="all"/>
<path class="cross" d="M{x-.27},{y}h.54M{x},{y-.27}v.54"/>
<circle cx="{cx}" cy="{cy}" r=".165"/></g>''')
        svg.append('</g><g pointer-events="none">')
        for r in rows:
            ref=r["ref"]
            x,y=data["fp"][ref]["xy"]
            x=75.2-x if idx else x
            svg.append(f'<text class="ref" x="{x:.3f}" y="{y-.36:.3f}" font-size=".46" text-anchor="middle">{ref}</text>')
        svg.append('''</g><text x="-25" y="97" font-size="1.84" font-weight="bold"><tspan fill="#007668">SMT</tspan><tspan dx="4" fill="#ac4319">Factory manual</tspan><tspan dx="4" fill="#6448ae">Owner U401</tspan><tspan dx="4" fill="#102b46">J1201 also requires four factory shell joints</tspan></text>
<text x="-25" y="100.3" fill="#456079" font-size="1.45">Zoom and hover for part details. Check actual reel zero, seated direction and terminal polarity before approval.</text></svg>''')
        out=P/(side+"-CPL-HOLD.svg")
        out.write_text("\n".join(svg)+"\n")
        assert {n.get("id") for n in ET.parse(out).iter() if n.get("id")}=={r["ref"] for r in rows}
        print(out.name,len(rows))


if __name__=="__main__":
    main(Path(sys.argv[1]))
