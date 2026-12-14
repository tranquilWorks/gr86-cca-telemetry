"""Run the shipped driver and the actual interrupt queue on the host."""
import csv,sys,tempfile,subprocess,hashlib
from pathlib import Path
root=Path(sys.argv[1]).resolve()
src=root/'firmware-source/firmware/rev1'
with open(root/'review/frequency-edges.csv')as f:rows=list(csv.DictReader(f))
actual=[(j,i)for j,i in enumerate(rows,2) if i['R1214_ohm']=='169000']
assert len(actual)==288 and all(q['crosses']=='True'for j,q in actual)
assert sum(i['crosses']=='False'and i['R1213_ohm']=='27400'and i['R1214_ohm']=='100000' for i in rows)==36
with tempfile.TemporaryDirectory() as t, open('results/firmware.log','w') as log:
 def run(*a,**kw):
  print(' '.join(map(str,a)).replace(str(src),'firmware/rev1').replace(t,'$tmp'),file=log,flush=True)
  subprocess.run(a,stderr=log,check=True,**kw)
 exe=t+'/queue'
 for p in [src/'tests/test_edge_queue.cpp',Path('tools/pulses.cpp')]:
  run('g++','-std=c++17','-O2','-I',src/'cca_telemetry/src',p,'-o',exe)
  if p.name.startswith('test'):run(exe)
  else:
   lines=[' '.join([str(j)]+[i[k]for k in ['Hz','duty','rise_us','fall_us']])for j,i in actual]
   with open('results/pulses.csv','w')as dst:run(exe,input='\n'.join(lines)+'\n',text=True,stdout=dst)
 run(sys.executable,'-B','-m','unittest','-v','test_can2','test_gjp_flex',cwd=src/'tests',stdout=log)
 print('Host only. No physical generator, MCU, harness or CAN traffic.',file=log)
