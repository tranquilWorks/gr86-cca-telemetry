"""Optional 270/300/330 pF comparison. Prints the gain margin at the high R153 end,
then cold voltage margins at the low end for 8 and 12 uF respectively, 1000 then 500 ppm.
No part substitution or tolerance relaxation is implied.
"""
from trial import run,product,linearize,trial
for cff in [270.,300.,330.]:
 for rs in [.092,.096,.100]:
  cfg,_=trial("s",temperature=125,level=1,link=.2-rs,freq=360.,esr=.001,esl=.00025,cs=40.,cb=38.,vin=4.55,L=5.44,card=34.476,cff=cff*1.02)
  gm=linearize(cfg,.6586,2800)[0]['gain_margin_dB']
  items=[dict(L=4.352,vin=5.1,esr=.01,esl=.00025,temperature=-40,cff=cff*.98,age=age,card=card,kind='simultaneous',pulses=1,hold=1000.,phase=.5,level=1,freq=360.,link=rs,dt=.0025)for card,age in product([8.,12.],[.001,.0005])]
  rows=run(items)
  print(cff,rs,round(gm,6),[round(r['upper_guard_mV'],6)for r in rows],flush=True)
