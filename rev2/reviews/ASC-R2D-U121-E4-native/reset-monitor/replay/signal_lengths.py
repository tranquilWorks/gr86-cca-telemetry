"""Measure native control-route lengths, resistances and via counts between identified schematic terminals."""
import argparse,csv,json
from pathlib import Path
from rail_copper_path import components,path
PAIRS=[('5V_I_KPLUS','R142.2','U126.2'),('5V_CLK3V3','C141.1','U126.5'),('5V_RT','U121.2','R121.1'),('5V_SYNC','U124.6','U121.8'),('5V_IAMP','U126.8','R145.1'),('5V_FB_FEED','R150.2','R135.1'),('5V_SHUNT_ANODE','U122.5','R122.1'),('5V_FB','R122.2','R135.2'),('5V_SS_LIMIT','U125.4','R140.1'),('5V_COMP','R124.1','C126.1'),('5V_COMP_Z','R124.2','C125.1'),('5V_COMP','U121.4','R124.1'),('5V_FB','U121.5','C126.2'),('5V_EN','U130.6','U121.1'),('5V_I_KMINUS','R142.3','U126.3'),('5V_SYNC_OUT','U121.7','R184.1'),('5V_SS','C137.1','R137.2'),('5V_SS','U121.3','U129.3'),('5V_BST','U121.17','C124.1'),('5V_SW','C124.2','U121.19'),('5V_SW','C124.2','Q121.1'),('5V_VIN_BLOCKED','U121.20','C129.1'),('5V_VIN_BLOCKED','Q121.5','C122.1')]
def run(a):
 g=json.load(a.geometry.open());pads=json.load(a.pads.open());pins={ref+'.'+p[0]:(p[1],p[2]) for ref,v in pads.items() for p in v['pads']};done=[]
 for net,s,t in PAIRS:
  x,y=pins[s],pins[t];assert net==x[1]==y[1];obj,edges,graph=components(g,net);route=path(graph,edges,[(i,0.) for i in obj[x[0]]],{(i,0.) for i in obj[y[0]]});r=dict(net=net,source=s,destination=t,connected=route is not None)
  if route is not None:r.update(trace_length_mm=sum(v[4] for v in route if v[5] not in ('barrel','contact')),via_count=len({v[6] for v in route if v[5]=='barrel'}),nominal_path_mohm=1000*sum(v[2] for v in route),hot_path_mohm=1000*sum(v[3] for v in route))
  done.append(r)
 with a.out.open('w') as f:
  w=csv.DictWriter(f,fieldnames=list(dict.fromkeys(k for r in done for k in r)),lineterminator='\n');w.writeheader();w.writerows(done)
if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__)
 for k in ('geometry','pads','out'):p.add_argument(k,type=Path)
 run(p.parse_args())
