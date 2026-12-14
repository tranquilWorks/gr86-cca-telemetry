from optimize import *
import collections
p=read('results/fullCorrected.csv')
sel=[key(q) for q in p if q['expected']=='True' and q['pass']=='False' and not q['reason']]
print(len(sel))
def job(x):
 s,i,k=x
 c,e=conditions(inputs[s][i-2],k)
 e.update(LEGS='2',LOAD_DELAY_NS='0')
 r=simulate('power/passives',v,c,env=e)
 return [s,i,k,*[r[n] for n in keys]]
keys='pre_starts loaded_starts unloaded_starts late_starts cold_peak_V min_shunt_mA whole_peak_A delayed_peak_ceiling_A settled_max_Hz regulated_off_slack_ns enables resets'.split()
with open('review/unclassified.csv','w') as f,ThreadPoolExecutor(10) as pool:
 w=csv.writer(f,lineterminator='\n');w.writerow(['suite','line','corner']+keys);w.writerows(pool.map(job,sel))
