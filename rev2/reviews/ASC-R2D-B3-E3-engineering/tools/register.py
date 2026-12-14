from pathlib import Path
import csv,collections
def read(file):
 return [s.split('|') for s in Path('review/'+file+'.psv').read_text().splitlines()]
inputs=read('audit')
out={k:(state,path,result) for k,state,path,result in read('results')}
assert len(inputs)==len(out)==59 and collections.Counter(q[1] for q in inputs)=={'P1':49,'P2':10}
with open('review/findings.csv','w') as h,open('Findings.md','w') as doc:
 print('# B3-E3 engineering review\n\nAll 49 P1 and 10 P2 items are included. Fixed means the specific software, geometry or documentation defect was corrected. Partial means work remains. Layout, Bench and Supplier identify the next dependency. See [engineering notes](Engineering.md) and the [acceptance register](review/findings.csv).',file=doc)
 w=csv.writer(h,lineterminator='\n')
 w.writerow('id priority topic status evidence E3_result owner original_proposal original_acceptance'.split())
 for priority in ('P1','P2'):
  print('\n## '+priority+'\n\n| ID | Finding | Status | Result and next step |\n|---|---|---|---|',file=doc)
  for k,p,_,role,_,name,_,action,test,_ in inputs:
   if p!=priority:continue
   state,path,result=out[k]
   assert (Path('review')/path).is_file(),path
   print(f'| {k} | [{name}](review/{path}) | {state} | {result} |',file=doc)
   w.writerow([k,p,name,state,path,result,role,action,test])

