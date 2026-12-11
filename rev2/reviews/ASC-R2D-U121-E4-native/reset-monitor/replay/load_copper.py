"""Extract input copper for the main load switch, GPS regulator and input-side capacitors."""
import argparse,csv,json
from pathlib import Path
from rail_transfer import solve
def run(a):
 g=json.loads(a.geometry.read_text());p=json.loads(a.pads.read_text());rows=[];di={}
 for net,source in [('3V3_ISO_IN','R151.2'),('3V3_VIN','U152.9'),('GPS_5V_IN','R401.2')]:
  m,un=solve(g,p,net,source);rows.extend(m);di[net]=un
 if any(di.values()):raise ValueError(('disconnected downstream copper',di))
 with a.output.open('w') as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows)
if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__)
 for n in ('geometry','pads','output'):p.add_argument(n,type=Path)
 run(p.parse_args())
