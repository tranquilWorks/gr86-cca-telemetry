"""Estimate one traced route per power section from KiCad geometry, excluding parallel pours."""
import argparse
import heapq
import json
import math
import re
from pathlib import Path
from collections import defaultdict
import pcbnew as pcb

ROOT = Path(__file__).resolve().parents[1]
source = ROOT / "cad/GR86_Rev1.kicad_pcb"
ap=argparse.ArgumentParser(description=__doc__)
ap.add_argument("--board",type=Path,default=source)
ap.add_argument("--minimum",action="store_true",help="evaluate requested 60/30/30/60 um minimum, 10% trace width loss and 1.67 mm maximum depth")
ap.add_argument("--inner-um",type=float,help="sensitivity override for both inner layers")
args=ap.parse_args()
source=args.board
board = pcb.LoadBoard(str(source))
layers = (pcb.F_Cu, pcb.In1_Cu, pcb.In2_Cu, pcb.B_Cu)
# KiCad's stackup and material assumptions are recorded in the output.
stackup = re.search(r'\(stackup\s+(.*?)\(copper_finish', source.read_text(), re.S).group(1)
thickness = {}
for layer in layers:
    name = re.escape(board.GetLayerName(layer))
    pattern = r'\(layer "'+name+r'"\s+\(type "copper"\)\s+\(thickness ([0-9.]+)\)'
    thickness[layer] = float(re.search(pattern, stackup).group(1))

if args.minimum:
    thickness=dict(zip(layers,(.060,.030,.030,.060)))
if args.inner_um is not None:
    if args.inner_um<=0: raise ValueError("Inner copper must be positive")
    thickness[pcb.In1_Cu]=thickness[pcb.In2_Cu]=args.inner_um/1000
width_scale=.9 if args.minimum else 1.
barrel_length=1.67 if args.minimum else 1.6
rho = .00001724
sections = [
    ("F1", "3", "F101", "1"), ("F1", "3", "F1101", "1"),
    ("F1101", "2", "D1111", "2"), ("D1111", "1", "Q1103", "2"),
    ("Q1103", "3", "U1101", "1"), ("U1101", "15", "J705", "1"),
    ("U1401", "7", "U501", "1"), ("U501", "15", "R507", "1"),
    *(("R507", "2", f"J{i}", "1") for i in range(701, 705))
]

def find_pad(ref, number):
    pads = [p for p in board.FindFootprintByReference(ref).Pads() if p.GetNumber() == number]
    if not pads:
        raise ValueError(f"Missing pad {ref}.{number}")
    return pads

def path_resistance(a, b):
    name = a[0].GetNetname()
    if any(p.GetNetname() != name for p in a+b):
        raise ValueError("Power endpoints do not share a net")
    edges = defaultdict(list)
    def edge(x, y, ohms, kind, width):
        edges[x].append((y, ohms, kind, width))
        edges[y].append((x, ohms, kind, width))
    for t in board.GetTracks():
        if t.GetNetname() != name:
            continue
        x, y = t.GetStart()
        if isinstance(t, pcb.PCB_VIA):
            diameter = t.GetDrillValue()/1e6
            # Full board depth conservatively charges even a partial-layer transition.
            cost = rho*barrel_length/(math.pi*diameter*.020)
            for layer in layers:
                edge((x,y,layer),(x,y,-1),cost/2,"barrel",diameter)
        else:
            layer = t.GetLayer()
            width = t.GetWidth()/1e6
            cost = rho*t.GetLength()/1e6/(width*width_scale*thickness[layer])
            edge((x,y,layer),(*t.GetEnd(),layer),cost,"track",width)
    # Old artwork also has branches ending partway along a segment and resistor
    # lands used as junctions. Join the centerlines where the copper is continuous.
    traced_nodes = list(edges)
    for t in board.GetTracks():
        if t.GetNetname() != name or isinstance(t,pcb.PCB_VIA):
            continue
        ax,ay=t.GetStart()
        bx,by=t.GetEnd()
        dx,dy=bx-ax,by-ay
        length2=dx*dx+dy*dy
        if not length2:
            continue
        layer=t.GetLayer()
        points=[(0.,(ax,ay,layer)),(1.,(bx,by,layer))]
        for pt in traced_nodes:
            x,y,side=pt
            if side!=layer:
                continue
            u=((x-ax)*dx+(y-ay)*dy)/length2
            if 0<u<1 and math.hypot(x-ax-u*dx,y-ay-u*dy)<1500:
                points.append((u,pt))
        points.sort()
        width=t.GetWidth()/1e6
        cost=rho*t.GetLength()/1e6/(width*width_scale*thickness[layer])
        for (u,first),(v,second) in zip(points,points[1:]):
            if first!=second:
                edge(first,second,(v-u)*cost,"track",width)
    for footprint in board.GetFootprints():
        for pad in footprint.Pads():
            if pad.GetNetname()!=name:
                continue
            junctions=[pt for pt in traced_nodes if pt[2] in layers and pad.IsOnLayer(pt[2])
                       and pad.HitTest(pcb.VECTOR2I(pt[0],pt[1]))]
            for other in junctions[1:]:
                edge(junctions[0],other,0.,"land",0.)
    terminals = ((a,(-1,-1,-2)),(b,(-1,-1,-3)))
    for pads, terminal in terminals:
        for x,y,layer in list(edges):
            if layer in layers and any(p.IsOnLayer(layer) and p.HitTest(pcb.VECTOR2I(x,y)) for p in pads):
                edge(terminal,(x,y,layer),0.,"land",0.)
    start,end=terminals[0][1],terminals[1][1]
    distance={start:0.}
    queue=[(0.,start)]
    parent={}
    while queue:
        cost,pt=heapq.heappop(queue)
        if pt==end:break
        if cost!=distance[pt]:continue
        for other,increment,kind,width in edges[pt]:
            total=cost+increment
            if total < distance.get(other,math.inf):
                distance[other]=total
                parent[other]=(pt,kind,width)
                heapq.heappush(queue,(total,other))
    if end not in distance:
        return dict(net=name,status="requires polygon or junction extraction")
    edges_used=[]
    at=end
    while at!=start:
        at,kind,width=parent[at]
        edges_used.append((kind,width))
    trace_widths=[w for k,w in edges_used if k=="track"]
    return dict(net=name,status="traced",resistance_mohm_20C=round(1000*distance[end],3),
                resistance_mohm_100C=round(1000*distance[end]*(1+.00393*80),3),
                min_track_mm=min(trace_widths) if trace_widths else None,
                vias=sum(k=="barrel" for k,w in edges_used)//2)

result={}
for first,fp,last,lp in sections:
    result[f"{first}.{fp} to {last}.{lp}"]=path_resistance(find_pad(first,fp),find_pad(last,lp))
feed = result["U1401.7 to U501.1"]["resistance_mohm_100C"]/1000
post = result["U501.15 to R507.1"]["resistance_mohm_100C"]/1000
ports = {f"J{i}":result[f"R507.2 to J{i}.1"]["resistance_mohm_100C"]/1000 for i in range(701,705)}
print(json.dumps(dict(sensor_forward=dict(feed_ohm_100C=feed,post_efuse_ohm_100C=post,
                       port_ohm_100C=ports,worst_ohm_100C=feed+post+max(ports.values())),stack_um=[round(thickness[l]*1000,3) for l in layers], width_fraction=width_scale,barrel_length_mm=barrel_length,barrel_plating_um=20,scope="Single traced positive path at 100 C. Excludes pours, component resistance, contact and return voltage. Minimum stack, hole plating and etch assumptions require supplier acceptance.",sections=result),indent=2))
