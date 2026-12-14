from pathlib import Path
import csv,collections
def read(file):
 return [s.split('|') for s in Path('review/'+file+'.psv').read_text().splitlines()]
inputs=read('audit')
out={k:(state,path,result) for k,state,path,result in read('results')}
assert len(inputs)==len(out)==59 and collections.Counter(q[1] for q in inputs)=={'P1':49,'P2':10}
with open('review/findings.csv','w') as h,open('Findings.md','w') as doc:
 print('# B3-E6 engineering review\n\nAll 49 P1 and 10 P2 items are included. Fixed means the specific software, geometry or documentation defect was corrected. Partial means work remains. Failed identifies a reproduced regression. Bench and Supplier identify outstanding evidence. See the [open work and original acceptance tests](review/open-actions.csv). See [engineering notes](Engineering.md) and the [acceptance register](review/findings.csv).',file=doc)
 w=csv.writer(h,lineterminator='\n')
 w.writerow('id priority topic status evidence E6_result owner original_proposal original_acceptance'.split())
 for priority in ('P1','P2'):
  print('\n## '+priority+'\n\n| ID | Finding | Status | Result and next step |\n|---|---|---|---|',file=doc)
  for k,p,_,role,_,name,_,action,test,_ in inputs:
   if p!=priority:continue
   state,path,result=out[k]
   assert (Path('review')/path).is_file(),path
   print(f'| {k} | [{name}](review/{path}) | {state} | {result} |',file=doc)
   w.writerow([k,p,name,state,path,result,role,action,test])

matrix={
'01 25 35':'A05 A06 A07 A08 A10 D06',
'19 25':'A09','35':'A12','26':'P05 P10 P11 P12 D02','22 23 24':'P06 P07 P08 P09','20 22 27':'P13 P15','06 15 24':'P14 P16',
'16 26 35':'R01 R02 R03','25 35':'R05','15 35':'R06 R07','11 16':'R08','09 16':'R09','16':'R10 R11','10':'R12','11':'R13 R14','09 13 31':'R15','05 23':'R16','12 21':'R17 R18 R19','13 19':'R20',
'17 18 33':'S01 S02','09 33':'S03 S04','09 29 33':'S05','33':'S06 S07 S08','11 34':'S09','07 31':'S10',
'06 16 24':'D04','01 02 31':'D05','19 20 21 30':'D07','05 08 09 32':'D08'}
refs={k:' '.join('FA'+n for n in tags.split()) for tags,keys in matrix.items()for k in keys.split()}
with open('review/findings.csv')as f:entries=[q for q in csv.DictReader(f)if q['status']!='Fixed']
refs={k:v for k,v in refs.items()if out[k][0]!='Fixed'}
assert set(refs)=={q['id']for q in entries}
with open('review/open-actions.csv','w') as f:
 w=csv.DictWriter(f,['id','status','owner','related_tests','topic','E6_result','original_acceptance','evidence','priority','original_proposal'],lineterminator='\n')
 w.writeheader()
 for q in sorted(entries,key=lambda q:(q['status']!='Failed',q['priority'],q['id'])):
  w.writerow(dict(q,related_tests=refs[q['id']]))
