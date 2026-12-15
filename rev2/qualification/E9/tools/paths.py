"""Extract worst foil single-load resistances for shared-current upper bounds."""
from pathlib import Path
import sys,csv,json
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root.parent))
import rails
data=json.loads(Path(sys.argv[1]).read_text())
paths={
 '5V_SOURCE':('L121.2','R128.1'),
 '+5V':('R128.2','R151.1 R401.1 R906.1 U1401.12'),
 '3V3_ISO_IN':('R151.2','U152.1'),
 '3V3_VIN':('U152.9','U151.12'),
 '3V3_SOURCE':('L151.2','R153.1'),
 '+3V3':('R153.2','U201.2 U801.1 U301.3 U1001.14 U1002.3 U1102.8 U905.13 U1301.12 U601.16 U202.5'),
 'SD_3V3':('U801.6','J801.4'),
 'GPS_5V_IN':('R401.2','U403.1'),
 'GPS_3V3':('U403.5','U401.1'),
 '5V_ANALOG':('R906.2','U905.12 U502.8 U903.8 U904.8')}
rails.LOADS={k:(a,{x:1 for x in b.split()}) for k,(a,b) in paths.items()}
results,_=rails.solve(data,125,True)
output=Path(sys.argv[2]) if len(sys.argv)==3 else root/'checks/paths.csv'
with output.open('w') as f:
    w=csv.writer(f)
    w.writerow('net source load mOhm'.split())
    for net,src,dst,_,r,*rest in results:w.writerow([net,src,dst,round(r,5)])
