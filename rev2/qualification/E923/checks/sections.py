import csv,os,sys,subprocess
from pathlib import Path
cases=[]
def add(label,w,g,side,inner=0,choice='nom',res=2):
 # mm. KiCad nominal rectangular section and supplier etch midpoint, fixed pitches.
 inner=int(inner)
 h=.4 if inner else .2104; back=.2028 if inner else 1.20
 shift={'low':-1,'high':1,'stress-':-2,'stress+':2}.get(choice,0)
 k=abs(shift)
 s=shift/abs(shift) if shift else 0
 if choice=='cad':
  t=.0152 if inner else .035
  er=4.6 if inner else 4.4;er2=4.4
  mask=.01;coat=.01;em=3.5
 else:
  t=.01524 if inner else .04064
  t*=1-s*([0,.05,.1][k])
  h*=1+s*([0,.03,.10][k]);back*=1+s*([0,.03,.10][k])
  er=er2=4.3-s*([0,.10,.25][k])
  etch=.00635+s*([0,.005,.02][k])
  w-=etch;g+=etch;side+=etch
  mask=.01524-s*([0,.005,.010][k]);coat=.0254-s*([0,.005,.012][k]);em=3.8-s*.2
 if inner:mask=coat=0
 if choice in ('width_min','width_max'):
  dw=(w+.00635)*(-.2 if choice=='width_min'else .2)+.00635
  w+=dw;g-=dw;side-=dw/2
 cases.append((label,choice,[inner,res,w,g,h,t,er,side,back,mask,coat,em,er2]))

def run():
 # E922 and E923 sections are pair approximations. Escape values are
 # sensitivity points, NOT equivalent matched lines through pads or turns.
 specs=[
 ('E922 B',.24,.20,.15,0),('E922 F',.22,.2962,.15,0),
 ('E922 F close',.22,.2184,.15,0),('E922 MCU',.20,1.07,.15,0),
 ('E923 B',.25,.19,.15,0),('E923 B narrow gap',.25,.172,.15,0),
 ('E923 B spread',.25,.307,.15,0),('Both L4',.18,.20,.15,1),
 ('E923 F',.28,.2362,.15,0),('E923 F close',.25,.1884,.15,0),
 ('E923 F fan',.29,.372,.15,0),('E923 F meander',.35,.80,.15,0),
 ('E923 MCU',.35,1.07,.15,0),('E923 MCU open return sides',.35,1.07,.4,0),
 ('E923 B connector',.23,.392,.649,0),('E923 F escape',.23,.698,.15,0),
 ('E923 F flare',.25,.778,.274,0),('E923 F reduced side fill',.28,.2362,.45,0)]
 for t,w,g,s,i in specs:
  for opt in (['nom'] if t.startswith('E922') else ['nom','low','high','cad','stress-','stress+','width_min','width_max']):
   add(t,w,g,s,i,opt)
  if t in ('E923 B','Both L4','E923 F','E923 B connector'):add(t,w,g,s,i,'fine',3)
 inp=''.join(' '.join(map(str,[i]+line))+'\n'for i,(_,_,line)in enumerate(cases))
 exe=Path(sys.argv[1]).resolve()
 a=subprocess.run([str(exe)],input=inp,text=True,capture_output=True,check=True)
 rows=list(csv.DictReader(a.stdout.splitlines()))
 assert sorted(int(r['id'])for r in rows)==list(range(len(cases)))
 out=csv.writer(sys.stdout,lineterminator='\n')
 out.writerow('section case inner mesh_div weff_mm gap_mm h_mm cu_mm Dk side_gap_mm opposite_mm mask_trace_mm mask_sub_mm mask_Dk Dk2 Zdiff_ohm ps_mm'.split())
 for row in sorted(rows,key=lambda x:int(x['id'])):
  label,opt,vec=cases[int(row['id'])]
  out.writerow([label,opt,*[round(i,7)for i in vec],round(2*float(row['odd_ohm']),3),round(float(row['odd_ps_mm']),5)])
if __name__=='__main__':run()
