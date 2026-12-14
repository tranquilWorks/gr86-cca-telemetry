"""Run with CAM python from repository candidate root."""
import csv,json
from pathlib import Path
from shapely import STRtree,affinity
from shapely.geometry import Point,GeometryCollection
from check_copper_connectivity import film_islands
def layer(ext):
 return [affinity.scale(i,1,-1,origin=(0,0)) for i in film_islands(next(Path("cam/factory").glob("*."+ext)),GeometryCollection())]
rows=[]
for side,ma,pa in [('top','gts','gtp'),('bottom','gbs','gbp')]:
 mask,paste=layer(ma),layer(pa)
 m,p=STRtree(mask),STRtree(paste)
 for v in json.load(open("evidence/board.json"))['v']:
  q=Point(v['xy'])
  dm=q.distance(mask[m.nearest(q)])-v['d']/2
  dp=q.distance(paste[p.nearest(q)])-v['d']/2
  rows.append([side,*v['xy'],v['n'],v['d'],round(dm,6),round(dp,6)])
rows.sort(key=lambda r:r[-2])
with open('evidence/webs.csv','w') as f:
 w=csv.writer(f,lineterminator='\n')
 w.writerow('face x_mm y_down_mm net bore_mm gap_mask_mm gap_paste_mm'.split());w.writerows(rows)
print(len(rows),rows[:6])
assert min(min(r[-2:]) for r in rows)>=.1

