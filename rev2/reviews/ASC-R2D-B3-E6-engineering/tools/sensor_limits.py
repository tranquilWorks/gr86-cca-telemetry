"""U501 charge sensitivity and input bias tolerance. No silicon or harness model."""
from pathlib import Path
from itertools import product
import csv,json
b=json.load(open('evidence/board.json'))
nets={(q['ref'],q['num']):q['n'] for q in b['p']}
for r,nodes in [('U501',{1:'SENSOR_REG',6:'OIL_EFUSE_RTN',8:'OIL_EFUSE_RTN',9:'GND',12:'OIL_DVDT',14:'PORT_FAULT_N',17:'OIL_EFUSE_RTN'}),('R1214',{1:'ETH_REF',2:'ETH_IN_MINUS'}),('C501',{1:'OIL_DVDT',2:'OIL_EFUSE_RTN'})]:
 for pin,n in nodes.items():assert nets[r,str(pin)]==n
for r,val in dict(C501='47u',C504='22u',C505='22u',C506='22u',C503='22u',C532='10n',C507='220u',R505='120k',R1214='169k',R1213='27.4k').items():assert b['fp'][r]['value'].split()[0]==val
with open('review/efuse-charge.csv','w') as f:
 w=csv.writer(f,lineterminator='\n')
 w.writerow('C501_uF ceramic_scale polymer_scale additional_uF gain charge_uA V_per_s charge_ms_to_5V output_uF cap_mA total_at_75mA margin_to_85mA'.split())
 for frac,k,p,ext,g,i in product([.35,1,1.47],[.35,1,1.47],[.8,1.2],[0,100],[23.75,25.5],[4,5.5]):
  cd=47*frac;co=88.01*k+220*p+ext
  rate=g*i/cd
  ramp=co*rate/1000
  w.writerow([round(x,6)for x in [cd,k,p,ext,g,i,rate,5000/rate,co,ramp,75+ramp,10-ramp]])
with open('review/flex-levels.csv','w') as f:
 w=csv.writer(f,lineterminator='\n')
 w.writerow('R1214 source_ohm high_V low_V leakage_nA rising_headroom_mV falling_headroom_mV'.split())
 for top,rs,h,l,leak in product([100000,169000],[100,1000,4700,10000],[3,3.3,5],[.4,.8],[0,10,100,500]):
  def margin(k):
   t=.004125*k
   a=110000*(1+t)+rs;b=27400*(1-t);rt=top*(1-t);rb=100000*(1+t)
   v=(1.26 if k>0 else 1.223)*rb/(rt+rb)+.017*k
   return 1e3*(k*((h if k>0 else l)*b/(a+b)-v)-leak*1e-9*(a*b/(a+b)+rt*rb/(rt+rb)))
  w.writerow([top,rs,h,l,leak,round(margin(1),5),round(margin(-1),5)])
