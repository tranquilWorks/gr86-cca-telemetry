"""Compute the DC pad-to-pad voltage response to each load using every connected copper path."""
import argparse
import csv
import json
from collections import defaultdict
from pathlib import Path
import numpy as np
from rail_copper_path import components

def solve(geometry, metadata, net, supply, hot_width_fraction=.90, hot_plating_mm=.020):
    objects, edges, _ = components(geometry, net, hot_width_fraction, hot_plating_mm)
    parent = {}
    def root(x):
        parent.setdefault(x,x)
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    for a,b,r,s,length,_,_ in edges:
        # Sub-nanometre fragments arise when projected contacts meet rounded segment ends.
        if length <= 1e-6:
            parent[root(b)] = root(a)
    adj = defaultdict(set)
    for a,b,*_ in edges:
        i,j = root(a),root(b)
        adj[i].add(j);adj[j].add(i)
    pins = {}
    for ref,fp in metadata.items():
        for number,uid,name,_ in fp['pads']:
            if name == net:
                label = ref + '.' + number
                # Exposed-pad primitives can share a schematic pin number.
                # Keep a physically separate contact visible in the report.
                node = root((objects[uid][0],0.))
                if label in pins and pins[label] != node:
                    label += '@' + uid
                pins[label] = node
    reference = pins[supply]
    connected = {reference}
    queue = [reference]
    while queue:
        additions = adj[queue.pop()] - connected
        connected.update(additions)
        queue.extend(additions)
    names = sorted(p for p in pins if p != supply and pins[p] in connected)
    index = {n:i for i,n in enumerate(sorted(connected-{reference}))}
    currents = np.zeros((len(index),len(names)))
    for j,name in enumerate(names):
        if pins[name] != reference:
            currents[index[pins[name]],j] = 1
    tables = []
    for k in (2,3):
        conductance = np.zeros((len(index),len(index)))
        for e in edges:
            a,b = root(e[0]),root(e[1])
            if a == b or a not in connected:continue
            g=1/e[k]
            if a != reference:conductance[index[a],index[a]] += g
            if b != reference:conductance[index[b],index[b]] += g
            if reference not in (a,b):
                i,j=index[a],index[b]
                conductance[i,j] -= g;conductance[j,i] -= g
        volts=np.linalg.solve(conductance,currents)
        residual=np.max(np.abs(conductance@volts-currents))
        if residual>5e-6:raise ValueError(('KCL residual in amperes',residual))
        response=currents.T@volts
        if not np.allclose(response,response.T,atol=1e-7):raise ValueError('reciprocity failed')
        tables.append(response)
    rows=[]
    for i,t in enumerate(names):
        for j,l in enumerate(names):
            rows.append(dict(net=net,source=supply,observation=t,load=l,nominal_mohm=1000*tables[0][i,j],hot_mohm=1000*tables[1][i,j]))
    return rows, sorted(n for n in pins if pins[n] not in connected)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('geometry','pads','output'):p.add_argument(k,type=Path)
    a=p.parse_args();g=json.loads(a.geometry.read_text());pads=json.loads(a.pads.read_text())
    rows=[];opens={}
    for net,src in [('+5V','R128.2'),('5V_SOURCE','R142.4')]:
        result,opens[net]=solve(g,pads,net,src);rows.extend(result)
    a.output.mkdir(parents=True,exist_ok=True)
    with (a.output/'dc-transfer.csv').open('w') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows)
    (a.output/'unreachable-pads.json').write_text(json.dumps(opens,indent=2)+'\n')
