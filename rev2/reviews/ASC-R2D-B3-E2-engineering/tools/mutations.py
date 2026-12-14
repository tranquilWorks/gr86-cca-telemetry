"""Exercise analyzer boundaries locally. No fixture and no writing to the source under test."""
import sys,csv,subprocess,tempfile,zipfile
from pathlib import Path
sys.path.insert(0,str(Path(sys.argv[2])/'tools'))
from test_crank_capture import Crank
for name,a,b,change in [
 ('clean',0,0,{}),('early ESP enable',605,705,{'esp_en_V':3.3}),('reset high during forced 2.8V',105,408,dict(rail3v3_V=2.8,esp_en_V=2.8,u202_reset_V=2.8)),
 ('post-release 1.9V with reset high',735,770,{'rail3v3_V':1.9}),
 ('TP122 4.65V while PG high',735,770,{'tp122_V':4.65}),
 ('TP122 5.9V while PG high',735,770,{'tp122_V':5.9}),
 ('SD rail at 0V during declared header',705,1199,{'sd_power_V':0}),
 ('additional corrupt .GR1 family',0,0,{}),('prior extra valid .GR1 family',0,0,{}),
 ('control late low 3.3V sample',1230,1240,{'rail3v3_V':1.9})]:
 fx=Crank();fx.setUp()
 try:
  if name.startswith('additional'): (fx.new.parent/'00000004.GR1').write_bytes(b'bad frame')
  if name.startswith('prior extra'): fx.frame(fx.new.parent/'00000004.GR1',1000,[(50000,fx.post)])
  if a==1230 and len(fx.rows)<1230:a,b=910,920
  if name.startswith('SD rail') and sys.argv[1]=='issued':b=799
  if name.startswith('reset high'):
   for row in fx.rows[105:705]:row.update(esp_en_V=3.3,u202_reset_V=3.3)
  for row in fx.rows[a:b]:row.update(change)
  try:fx.analyze();result='accepted';msg=''
  except ValueError as e:result='rejected';msg=str(e)
  csv.writer(sys.stdout,lineterminator='\n').writerow([sys.argv[1],name,a,b,result,msg])
 finally:fx.doCleanups()
