"""Static design screens. See Engineering.md for limits and sources."""
from itertools import product
import math,csv,json
def write(f,keys,rows):
 with open("review/"+f+".csv","w") as h:
  w=csv.writer(h,lineterminator="\n");w.writerow(keys.split())
  for row in rows:w.writerow([round(r,8) if isinstance(r,float) else r for r in row])
b=json.load(open("evidence/board.json"))["fp"]
for k,s in zip("R501 R502 R503 R504 R505 R1211 R1212 R1213 R1214 R1215 R511 R512 R513 R514 R901 R902".split(),"27.4k 10k 36.5k 10k 120k 10k 100k 27.4k 100k 100k 1M 4.02k 200k 1k 2.2k 2.2k".split()):
 assert b[k]['value'].split()[0]==s and not b[k]['dnp'],(k,b[k]['value'])
t=(.999,1.001)
out=[]
for kind,rt,vr,vf in [('UV',27400,(1.175,1.225),(1.08,1.125)),('OV',36500,(1.17,1.225),(1.085,1.125)),('OV trial',37400,(1.17,1.225),(1.085,1.125))]:
 for edge,vs in [('rise',vr),('fall',vf)]:
  a=[v*(1+rt*x/(10000*y))+leak*rt*x for x,y,v,leak in product(t,t,vs,(-1e-7,1e-7))]
  out.append((kind,rt,edge,min(a),max(a),len(a)))
write("efuse","function Rtop_ohm edge min_V max_V corners",out)
out=[]
for rb,rs in product([27400,33200],[0,1000,4700,10000]):
 a=[(v*e/(d+e)+shift)*(1+(10000*x+100000*y+rs)/(rb*z)) for x,y,z,d,e,v,shift in product(t,t,t,t,t,(1.223,1.26),(-.017,.017))]
 out.append((rb,rs,min(a),max(a),3.3-max(a),len(a)))
write("frequency","R1213_ohm source_ohm min_cross_V max_cross_V headroom_at_3v3_V corners",out)
out=[]
for gain in (200000,180000):
 a=[4020*x/(1e6*y+4020*x)*(1+gain*z/(1000*w)) for x,y,z,w in product(t,repeat=4)]
 tau=220e-9/(1/4020+1/1e6)
 out.append((gain,min(a),max(a),tau*1e3,math.log(1000)*tau*1e3,10e-6*(1+1e6/4020)*1000))
write("analog","feedback_ohm gain_min gain_max tau_ms step_0p1pct_ms offset10uV_input_equiv_mV",out)
write("rise","pF t30_70_ns budget_ns",[(c,.8473*2222*c*.001,300-.8473*2222*c*.001) for c in (75,100,125,150,159,160,175,200)])
write("load","converter_in_V eff load_A input_A fuse_loss_W diode_assumed_loss_W I2t_100ms_A2s",[(v,e,i,a,a*a*.078,a*.758,a*a*.1) for v,e,i in product((8,10,12,16),(.7,.8,.9),(.6,.85,.99)) for a in [5*i/(v*e)]])
sets=[]
for name in 'edge80 edge120 tight80 tight120 resolve'.split():
 rows=list(csv.DictReader(open('review/'+name+'.csv')))
 for dt in sorted(set(float(r['step_ns']) for r in rows),reverse=True):
  sample=[r for r in rows if float(r['step_ns'])==dt]
  sets.append([name,dt,len(sample),sum(r['pass']!='True' for r in sample),*[min(float(r[k]) for r in sample) for k in ('lower_mV','upper_mV','ripple_mV','short_ns')]])
write('numeric','suite dt_ns count misses low_margin_mV high_margin_mV min_ripple_mV shortest_period_ns',sets)

