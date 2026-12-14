"""Per-layer USB length and hypothetical equal velocity skew sensitivities."""
import csv,itertools
from pathlib import Path
with open('review/pair.csv','w') as f:
 w=csv.writer(f,lineterminator='\n')
 w.writerow('version DP_or_DM jack resistor mcu outer_mm inner_mm via_mm land_mm total_mm outer_ps_mm inner_ps_mm barrel_ps_mm delay_ps'.split())
 def read(folder):
  return {(r['start'],r['end']):r for r in csv.DictReader(open(folder+'/paths.csv'))}
 old=read('start');new=read('review')
 for contact,res,pin,polarity in [('A6','R1204','14','DP'),('A7','R1203','13','DM')]:
  keys=[('J1201.'+contact,res+'.2'),(res+'.1','U201.'+pin)]
  for k in keys:assert old[k]==new[k]
  for version,data in [('E4',old),('E5',new)]:
   def length(*args):return round(sum(float(data[k][a+'_mm'])for k in keys for a in args),5)
   outer=length('F','B');inner=length('In1','In2');via=length('via');land=length('land')
   for u,v,b in itertools.product([5,6],[6,7],[6,7]):
    w.writerow([version,polarity,contact,res,pin,outer,inner,via,land,length('graph'),u,v,b,round((outer+land)*u+inner*v+via*b,4)])
