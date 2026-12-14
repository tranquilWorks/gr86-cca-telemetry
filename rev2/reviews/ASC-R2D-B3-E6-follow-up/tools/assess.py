"""Evaluate the exact outstanding E6 cohort. Keep documentary and physical scope separate."""
from pathlib import Path
import csv,hashlib,math,collections,sys,json,subprocess,os
base=Path(sys.argv[1])
def rows(p):
 with open(p)as f:return list(csv.DictReader(f))
def dump(path,head,items):
 with open(path,'w') as f:
  w=csv.writer(f,lineterminator='\n');w.writerow(head.split());w.writerows(items)
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
assert sha(base/'cad/GR86_Rev1.kicad_pcb')=='a5a07af8eed671a70717b2f4721c3a69691d8131fd1b8423bd3559b525651daf'
old=rows(base/'review/open-actions.csv')
orig={i['ID']:i for i in rows(base/'history/audit.csv')}
assert len(old)==len(set(i['id']for i in old))==51
gap=rows('results/gaps.csv');runs=rows('results/runs.csv')
assert len(gap)==1049 and len(runs)==1535 and sum(int(i['cuts'])for i in runs)==len(gap)
assert len({i['net']for i in runs})==95
assert all(0<=float(i['both_gap_mm'])<=float(i['gap_mm'])<=float(i['mm']) for i in runs)
ff=rows('results/field.csv')
assert len(ff)==1059
coarse={int(i['section']):i for i in ff if i['mesh_factor']=='1'}
fine={int(i['section']):i for i in ff if i['mesh_factor']=='2'}
assert set(coarse)==set(range(len(gap))) and set(fine)==set(range(10))
assert max(abs(float(i['charge_residual']))for i in ff)<.001
assert max(abs(float(i['ratio'])-float(coarse[j]['ratio']))for j,i in fine.items())<.014
rank=[]
for j,g in enumerate(gap):
 f=fine.get(j,coarse[j]);ratio=float(f['ratio'])
 assert 0<ratio<=1.001
 cause='Local opening' if float(g['length_mm'])<.65 else 'Plane interruption'
 action='Review local land and antipad clearances'
 if float(g['length_mm'])>=.65:
  action='Shift track or restore same-side reference corridor, then replot and check coupled paths'
  if g['reference']=='open on both':action='Prioritize new corridor with continuous adjacent ground before retuning length'
 rank.append([j,g['net'],g['layer'],g['section_x'],g['section_y'],g['length_mm'],g['reference'],cause,ratio,f['mesh_factor'],action])
dump('results/return-review.csv','section net layer x_mm y_down_mm length_mm deeper_plane classification C_ratio grid_factor proposed_action',rank)
a=rows('results/pulses.csv')
assert len(a)==288 and sum(int(i['edges'])for i in a)==147456 and all(int(i['drops'])==0 and max(float(i['max_width_error_us']),float(i['max_period_error_us']))<=1 for i in a)
assert 'Ran 2 tests' in Path('results/firmware.log').read_text() and 'OK' in Path('results/firmware.log').read_text()
assert all(s in Path('results/host.log').read_text()for s in ('Ran 30 tests','Ran 43 tests','40 Rev1 ADC and oil checks passed','RaceChrono Monitor state machine checks passed','Gen2 ASC profile'))
assert len(rows(base/'qualification/cross-check.csv'))==369
assert len(rows(base/'qualification/displayed-values.csv'))==266
checks={}
for line in Path('criteria.psv').read_text().splitlines():
 k,route,proof,work=line.split('|')
 assert k not in checks and route in ('Drawing','Board','Supplier','Lab','Vehicle','Contract','Joint')
 assert Path(proof).exists(),proof
 checks[k]=(route,proof,work)
assert set(checks)==set(i['id']for i in old)
mapping=[];status=collections.Counter()
for x in old:
 k=x['id'];route,proof,work=checks[k]
 assert x['original_acceptance']==orig[k]['Acceptance_check']
 state='Completed drawing check' if route=='Drawing' else 'Open'
 status[state]+=1
 mapping.append([k,state,route,x['owner'],x['related_tests'],x['topic'],proof,work,x['original_acceptance'],x['original_proposal']])
dump('assessment.csv','id result evidence_type owner tests topic supplemental_evidence disposition_or_missing_proof acceptance original_change',mapping)
print(status)
for name,count in [('transfers',935),('sections',15),('tooling',109),('registration',1578),('probe-plan',94)]:
 assert len(rows('returns/'+name+'.csv'))==count
if not Path('returns/evidence.csv').exists():
 dump('returns/evidence.csv','id tests pcb serial_or_lot report_path report_sha256 raw_path raw_sha256 observed_result reviewer reviewed_date disposition',[[r[0],r[4],sha(base/'cad/GR86_Rev1.kicad_pcb')]+['']*9 for r in mapping if r[1]=='Open'])

