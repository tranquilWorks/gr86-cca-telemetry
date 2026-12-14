"""Loss sensitivities at issued load currents. Rtheta is a reference package metric."""
import csv,json
from itertools import product
from pathlib import Path
f=json.load(open('evidence/board.json'))['fp']
assert f['U121']['value']=='LM5164QDDARQ1'
with open('review/thermal.csv','w')as h:
 w=csv.writer(h,lineterminator='\n')
 w.writerow('ambient_C input_V load_A total_A peak_to_peak_A FET_high_ohm FET_low_ohm extra_W estimated_duty loss_W reference_junction_C delta_to_design_125_C delta_to_device_150_C'.split())
 for ta,vin,load,rpp,(hs,ls),extra in product((25,60,85,105),(8,12,16),(.85,.99),(.25,.65),((.45,.20),(.725,.33),(1.20,.60)),(0,.1,.2)):
  total=load+.008
  duty=(5+ls*total)/(vin-(hs-ls)*total)
  loss=(total**2+rpp**2/12)*(hs*duty+ls*(1-duty))+extra
  tj=ta+43.4*loss
  w.writerow([round(x,6)for x in [ta,vin,load,total,rpp,hs,ls,extra,duty,loss,tj,125-tj,150-tj]])
with open('review/limiting.csv','w')as h:
 w=csv.writer(h,lineterminator='\n')
 w.writerow('source_suite corner required with_peak_cutoff worst_count worst_line min_rail_V max_rail_V max_loaded_rms_A'.split())
 with open('results/fullE6.csv') as c:a=list(csv.DictReader(c))
 for suite,k in product(('timing','main','uvlo'),('hot','fast')):
  z=[x for x in a if x['suite']==suite and x['corner']==k and x['expected']=='True']
  worst=max(z,key=lambda x:int(x['current_limit_cutoffs']))
  w.writerow([suite,k,len(z),sum(int(x['current_limit_cutoffs'])>0 for x in z),worst['current_limit_cutoffs'],worst['line'],min(float(x['min_V']) for x in z),max(float(x['max_V']) for x in z),max(float(x['loaded_rms_A']) for x in z)])
# Solve for downstream current under the worst 8 V, 0.65 A ripple, hot resistance case.
with open('review/derating.csv','w')as h:
 w=csv.writer(h,lineterminator='\n')
 w.writerow('ambient_C target_junction_C assumed_C_per_W max_load_A'.split())
 for ta,tj,theta in product((25,60,70,85,105),(125,150),(35,43.4,55,70)):
  lo=0.;hi=.99
  for _ in range(50):
   mid=(lo+hi)/2
   i=mid+.008
   duty=(5+.60*i)/(8-.60*i)
   if ta+theta*((i*i+.65**2/12)*(.6+.6*duty)+.2)<=tj:lo=mid
   else:hi=mid
  w.writerow([ta,tj,theta,int(lo*1000+1e-9)/1000])
