"""Measure proximity of feedback, compensation and current-sense copper to the actual switching and clock routes."""
import argparse
import csv
import json
import math
from pathlib import Path
from shapely import LineString,Point,STRtree,union_all
from grid_route import area


def evaluate(geometry, output, extra_victims=()):
    data=json.loads(geometry.read_text())
    victims={'5V_COMP','5V_FB','5V_I_KPLUS','5V_I_KMINUS'} | set(extra_victims)
    aggressors={'5V_BST','5V_SW','5V_HO','5V_LO','5V_SYNC','5V_SYNC_OUT','CAN2_SCK','CAN2_MOSI'}
    groups={}
    for n,ls,kind,r,raw,uid in data['metal']:
        if n not in victims|aggressors:continue
        line=LineString(raw) if kind=='line' else None
        copper=line.buffer(r) if line is not None else Point(raw[0]).buffer(r) if kind=='via' else area(raw)
        for layer in ls:groups.setdefault((n,layer),[]).append((kind,r,uid,line,copper))
    rows=[]
    for victim in sorted(victims):
        for source in sorted(aggressors):
            for level,offsets in [('same',(0,)),('adjacent',(-1,1))]:
                lengths=[0.,0.,0.];closest=None;where=None
                for layer in range(4):
                    targets=[g[4] for offset in offsets for g in groups.get((source,layer+offset),[])]
                    if not targets:continue
                    target=union_all(targets)
                    for kind,r,uid,line,body in groups.get((victim,layer),[]):
                        if kind!='line':continue
                        gap=body.distance(target)
                        if closest is None or gap<closest:closest=gap;where=(uid,layer)
                        for i,space in enumerate((.25,.50,1.)):
                            if gap<=space:
                                lengths[i]+=line.intersection(target.buffer(space+r,quad_segs=12)).length
                if closest is None:continue
                rows.append(dict(victim=victim,source=source,layer_relation=level,min_xy_edge_gap_mm=round(closest,6),
                                 victim_track_at_minimum=where[0],victim_layer_at_minimum=where[1],
                                 length_within_025mm=round(lengths[0],5),length_within_050mm=round(lengths[1],5),length_within_100mm=round(lengths[2],5)))
    with output.open('w') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('geometry','output'):p.add_argument(name,type=Path)
    p.add_argument('--extra-victims',nargs='*',default=[]);a=p.parse_args();evaluate(a.geometry,a.output,a.extra_victims)
