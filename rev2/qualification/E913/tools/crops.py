"""Plot controlled CAM cutouts in common board coordinates, with native courtyard overlays."""
from collections import defaultdict
from functools import lru_cache
import json
import os
from pathlib import Path
import subprocess
import sys

import shapely as sh
from artwork import OLD, drill, plot, object_shape
from results import HOME, read, require

COLORS = {"OIL_SIG":"#61c5fa","OIL_5V":"#ffa443","GND":"#45b9a1","OIL_EFUSE_OUT":"#f5d677"}
BASE = "#0b1524"
WHITE = "#f6f9ff"
MUTED = "#b9c9da"
PINK = "#f86695"
MINT = "#85e8d1"
PURPLE = "#d4a8ff"
X = (48,796)
Y = (207,695)
W,H = 716,420


def text(x,y,words,size=19,color=WHITE,bold=400,anchor="start"):
    return (f'<text x="{x}" y="{y}" font-family="DejaVu Sans" font-size="{size}" '
            f'font-weight="{bold}" text-anchor="{anchor}" fill="{color}">{words}</text>')


def rect(x,y,w,h,fill):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{fill}"/>'


@lru_cache(None)
def shapes(folder,ext):
    out = []
    for obj in plot(folder,ext):
        require(obj.polarity_dark,"clear aperture")
        net = obj.attrs.get(".N",("",))[0] if isinstance(obj.attrs,dict) else ""
        out.append((net,object_shape(obj)))
    return out


def view(folder,data,ref,side,x,y):
    cx,cy,span = {"D501":(69.54,77.75,10.1),"C532":(18.89,25.51,6.1)}[ref]
    k = W/span
    window = sh.box(cx-span/2,-cy-H/2/k,cx+span/2,-cy+H/2/k)
    def point(a,b):
        return f"{x+W/2+(a-cx)*k:.3f},{y+H/2-(b+cy)*k:.3f}"
    def outline(p):
        if p.is_empty or p.area==0:
            return ""
        if p.geom_type=="Polygon":
            return " ".join("M"+" ".join(point(a,b) for a,b in ring.coords)+"Z"
                            for ring in [p.exterior,*p.interiors])
        return " ".join(map(outline,p.geoms))
    def path(p,style):
        return f'<path d="{outline(p)}" fill-rule="evenodd" {style}/>'
    group = [rect(x,y,W,H,"#030914")]
    # Gerbonara does not retain net attributes on all filled regions.
    # Give those and background conductors a neutral color.
    planes = defaultdict(list)
    for net,p in shapes(folder,"g"+side+"l"):
        if p.intersects(window):
            planes[net if net in COLORS else ""].append(p.intersection(window))
    for net in ("",*COLORS):
        if planes[net]:
            group.append(path(sh.union_all(planes[net]),f'fill="{COLORS.get(net,"#384d62")}"'))
    for suffix,style in (("s",'fill="#ffffff" fill-opacity=".10" stroke="#ffffff" stroke-width="2.4"'),
                         ("p",f'fill="#cc8aff" fill-opacity=".13" stroke="{PURPLE}" stroke-dasharray="7 5" stroke-width="2.2"')):
        for net,p in shapes(folder,"g"+side+suffix):
            if p.intersects(window):
                if suffix=="p":
                    p=p.buffer(-2.5/k)  # visual separation of coincident outlines
                group.append(path(p,style))
    for kind,d,a,b,c,e in drill(folder):
        p=sh.LineString([(a,b),(c,e)]).buffer(d/2,quad_segs=36)
        if p.intersects(window):
            group.append(path(p,'fill="#030914" stroke="#8da3b9" stroke-width="1"'))
            if ref=="D501" and a in (66.,69.) and b in (-76.25,-79.25):
                num = {(69.,-79.25):1,(66.,-79.25):2,(69.,-76.25):3,(66.,-76.25):4}[(a,b)]
                group.append(text(x+W/2+(a-cx)*k,y+H/2-(b+cy)*k+6,str(num),17,WHITE,700,"middle"))
    fp=data["fp"][ref]
    if side==("t" if fp["l"]==0 else "b"):
        for poly in fp["court"]:
            group.append(path(sh.Polygon([(a,-b) for a,b in poly]),
                              f'fill="none" stroke="{PINK}" stroke-width="2.5" stroke-dasharray="11 5"'))
        if ref=="C532":
            # End points at pad and trace copper. The actual measurement is
            # independently reported in checks/placement/access.csv.
            a,b = 18.025,fp["xy"][1]+.475
            q=next(r for r in read(HOME/"checks/placement/access.csv") if r["version"]==folder.name)
            stop=b+float(q["C532_2_to_OIL_5V_mm"])
            group.append(f'<path d="M{point(a,-b)} L{point(a,-stop)} M{point(a-.06,-b)} L{point(a+.06,-b)} '
                         f'M{point(a-.06,-stop)} L{point(a+.06,-stop)}" stroke="{WHITE}" stroke-width="2.6"/>')
    key=f"{folder.name}{side}"
    return (f'<clipPath id="{key}">'+rect(x,y,W,H,WHITE)+f'</clipPath><g clip-path="url(#{key})">'+
            "".join(group)+"</g>")


def make(ref,versions):
    folder = HOME/"checks/placement"
    from_rows = read(folder/"access.csv")
    title = {"D501":"J701 pins and the D501 protection path","C532":"C532 ground pad and the oil supply trace"}[ref]
    data = ['<svg width="1560" height="1250" viewBox="0 0 1560 1250" xmlns="http://www.w3.org/2000/svg">',
            rect(0,0,1560,1250,BASE), text(48,43,"GR86   /   REV 2     +     LOCAL FILM REVIEW",18,MINT,700),
            text(1512,43,"E9.13     •     HOLD",18,PINK,700,"end"),text(48,94,title,37,WHITE,700)]
    for j,(d,board) in enumerate(versions):
        metric = next(r for r in from_rows if r["version"]==d.name)
        desc = ("E9.12   /   control","E9.13   /   candidate")[j]
        dim = (f'Courtyard  {float(metric["court_signed_X_mm"]):+.3f} mm' if ref=="D501" else
               f'Copper gap  {float(metric["C532_2_to_OIL_5V_mm"]):.4f} mm')
        data += [text(X[j],146,desc,24,WHITE,700),text(X[j]+W,146,dim,21,MINT if j else MUTED,600,"end")]
        for i,side in enumerate("tb"):
            data += [text(X[j],Y[i]-14,("FRONT     F.Cu","BACK     B.Cu")[i],17,MUTED,700),
                     view(d,board,ref,side,X[j],Y[i])]
            scale=W/(10.1 if ref=="D501" else 6.1)
            data += [rect(X[j]+W-scale,Y[i]-23,scale,3,WHITE),
                     text(X[j]+W-scale-10,Y[i]-16,"1 mm",15,WHITE,400,"end")]
    for x,net,label in ((48,"GND","GND"),(174,"OIL_5V","OIL_5V"),(330,"OIL_SIG","OIL_SIG"),
                        (494,"OIL_EFUSE_OUT","OIL_EFUSE_OUT"),(746,"","Other copper / pours")):
        data += [rect(x,1147,23,16,COLORS.get(net,"#384d62")),text(x+33,1162,label,17)]
    data += [text(1035,1162,"Mask",17,WHITE,700),text(1138,1162,"Paste",17,PURPLE,700),
             text(1244,1162,"Courtyard",17,PINK,700),text(1399,1162,"Drills",17,MUTED,700),
             text(48,1200,"Both faces use the top view, +Y down. White outlines show mask openings. Dashed paste outlines sit 2.5 px inside for visibility.",17,MUTED),
             text(48,1228,"KiCad 9.0.9 Gerber and Excellon geometry with native courtyards. Use the CSV measurements for dimensions.",17,MUTED),
             "</svg>"]
    svg = Path(sys.argv[3])/(ref+".svg")
    svg.write_text("\n".join(data))
    subprocess.run([os.environ["RSVG"],"-w","1560","-o",folder/(ref+"-HOLD.png"),svg],check=True)
    print("Rendered",ref,"on both faces from both controlled film sets.")


if __name__=="__main__":
    versions = [(d,json.loads((Path(w)/"evidence/board.json").read_text()))
                for d,w in zip((OLD,HOME),sys.argv[1:3],strict=True)]
    Path(sys.argv[3]).mkdir()
    for reference in ("D501","C532"):
        make(reference,versions)
