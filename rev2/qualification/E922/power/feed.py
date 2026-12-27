"""Powered branches. E920 electrical fixture, E922 filter, EN, copper and 15 kOhm ILIM.
Average power at U121 VIN. The trial does not model internal IC response beyond
the stated sensitivity, cable HF modes or chip temperature. Units A V us uF.
"""
import math
from pathlib import Path
import os,sys,subprocess,csv,tempfile,itertools
from concurrent.futures import ProcessPoolExecutor
import numpy as np
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parents[1]/'E920'/'buck' if here.parent.name=='E922' else Path(os.environ['B']).parent/'E920'/'buck'))
import input_surge,input_display as display

def rect(v1,rs=.021,slope=.049,cj=.5):
 # LRC SBR10150, rev K fig 3 family estimate, set drop at 1 A.
 # slope includes n*kT/q. Cjo in nF. Current through both anodes.
 isat=1./math.expm1((v1-rs)/slope)
 return f".model d_input D(Is={isat:.12g} N={slope/(8.617333262e-5*300.15):.9g} Rs={rs} Cjo={cj}n Tnom=27)"
# OV on pin 3 of both LTC4367s. Bias/ratio corners are separate in trips.py.
# BZX58550-C3V9: Fig. 5 ~3.36, 3.59, 3.91, 4.16 V at 10,20,50,100 uA.
# 0.35*ln(I/50u) fit, shifted to upper V50 + 250 mV thermal sensitivity.
# Independent sub-knee sink (nA), constant capacitance (pF) and forward path.
def ov_clamp(ref,node,v50,cap,leak,fault):
 v='j'+ref
 s=f'Cpin{ref} {node} 0 4p\nVZ{ref} {node} k{ref} 0\nVC{ref} k{ref} {v} 0\n'
 if fault in ('open'+ref,'open'):
  return s+f'Ropen{ref} {v} 0 1e14'
 if fault=='short'+ref:
  return s+f'Rshort{ref} {v} 0 .05'
 return s+f'''CZ{ref} k{ref} 0 {cap}p
BZ{ref} {v} 0 I={{{leak}n*clip(v({v})/.25,0,1)+{50-leak*.001}u*max(0,exp(min(12,(v({v})-{v50})/.35))-exp(-{v50}/.35))}}
D{ref} 0 {v} d_ov'''

# Common series path, including the crimped H2 assembly, upstream of D105.
# Resistance budgets at load, not measurements. The pulse changes only the
# source term above the 1 mohm takeoff portion. Keep H2 intact for every case.
harness='''Rtake BAT asc 1m
Rh2a asc fh1in 5m
Rfh1 fh1in fh1out 51m
Rholder fh1out sp1 7m
Rsplices sp1 sp2 4m
Rh2b sp2 mate 7m
Rmate mate cable_r 5m
Rret1 breturn 0 40m
Rret2 breturn 0 40m'''

def display_timer(lag):
 return f'''R1128 IG dkey 510k
R1130 dkey den 510k
R1124 den 0 510k
Sduv one duv_ok duv 0 input_uv_sw
Rduv_ok duv_ok 0 1k
Sdov one dov_bad dov 0 ov_sw
Rdov_bad dov_bad 0 1k
Bdvalid dvalid 0 V={{if(v(duv_ok)>.5 && v(dov_bad)<.5 && v(dctrl)>2.4 && v(den)>1.2,1,0)}}
Bd_timer 0 dtimer I={{if(v(dvalid)>.5,1u*clip(101.5-100*v(dtimer),0,1),-v(dtimer)/1)}}
Cd_timer dtimer 0 {{TON*1u}} IC=0
Rd_timer dtimer 0 1e12
Bdallow dtarget 0 V={{v(dvalid)*clip(32000*(v(dtimer)-.999984375),0,1)}}
Rdon dtarget don 1
Cdon don 0 {lag/.693147}u'''

def gen(name,scenario,target,edge,load,box,power,step,mode='step',ext=0,v50=4.35,cap=150,leak=100,fault=''):
 scale,corner,tag={'hot':(1.56,'hot','normal'),'room':(1.,'normal','normal'),'fast':(.35,'delay','low'),'late':(1.56,'hot','normal'),'wide':(1.56,'hot','normal'),'early':(1.56,'hot','normal')}[scenario]
 vf,rd,qon,ron,cable,lead,_,factor=display.STACK[corner]
 base=12.6
 T=20+edge*2+4000.
 src=f'PWL(0 {base} 20u {base} {20+edge}u {target} {2020+edge}u {target} {2020+edge*2}u {base} {T}u {base})'
 if mode=='sine':
  T=20+max(600.,edge*10)
  src=f'SIN(12.6 {target} {5.e5/edge} 20u)'
 if mode=='dc':
  T=2000
  src=str(target)
 s=input_surge.deck(12.2,.10,1.,scale,6.,20.,tag,step)
 s=s[:s.index('R139 VIN5')]
 def line(key,t):
  nonlocal s
  a,=[i for i in s.splitlines()if i.startswith(key+' ')]
  s=s.replace(a+'\n',t+'\n')
 line('.model d_input',rect(.34,.015,.060,.3) if scenario=='fast' else rect(.680,.021,.049,5) if scenario!='room' else rect(.533))
 line('VBAT','VBAT BAT breturn '+src)
 line('Rcable',harness)
 line('Rreturn','')
 line('R104','R104 INPUT_OV 0 14.7k\n.model d_ov D(Is=50p N=1.5 Rs=2)\n'+ov_clamp('106','INPUT_OV',v50,cap,leak,fault))
 line('R102','R102 REV_BLOCKED_12V INPUT_UV 549k')
 line('R103','R103 INPUT_UV INPUT_OV 18k')
 for k in ['R114','R115','R116']:line(k,'')
 # Hot matrix mOhm. F1.3 to F101 and F1101 sharing 18.1, differences 2.3/19.4,
 # through to D101.2 +7.4, D1111.2 +5.8, fuse .12 and returns.
 line('Rfuse','Rentry RAW_12V entry .0181\nRfuse entry FUSED_12V .131')
 line('Rq101','Rq101 qsrc PROTECTED_12V {0.075*RDS_SCALE+.009}')
 line('R109','R109 PROTECTED_12V BUCK_FEED 0.024')
 line('R110','R110 BUCK_FEED VIN5 .524')
 line('C103','C103 PROTECTED_12V 0 {.1u*CAP_SCALE}')
 line('C121','C121 VIN5 0 {2.2u*CAP_SCALE}')
 line('C122','C122 VIN5 0 {2.2u*CAP_SCALE}')
 # One bidirectional TVS at F1. Series L includes trace and contact.
 line('VD105','VD105 RAW_12V clamp105_wire 0')
 line('L105','L105 clamp105_wire clamp105_r 12n')
 line('BD105','BD105 clamp105 0 I={(max(0,v(clamp105)-104)-max(0,-v(clamp105)-104))/.905}')
 line('CD105','CD105 clamp105 0 300p')
 line('D105f','Cpin raw_12v 0 100p')
 # +/-5% interpolation. 10% and unbounded countermodels. No claim of a
 # vendor guarantee away from the tested points.
 a={'hot':.05,'room':-.05,'fast':100,'late':.05,'wide':.1,'early':-.1}[scenario]
 lim=.8*(1+a)/(1-np.sign(a)*.0052)
 if scenario=='fast':lim=99.
 law=f'clip(v(limitin,dout)/{ron},0,{lim})'
 dyn=''
 if scenario=='late':
  dyn=f'Bexc 0 limitlag I={{max(0,v(limitin,dout)/{ron}-{lim})}}\nRlag limitlag 0 1\nClag limitlag 0 1.5u'
  law=f'max(0,v(limitin,dout)/{ron}-v(limitlag))'
 draw=f'{load}*clip(v(display_box)/6.,0,1)' if load>0 else f'{-load}/max(v(display_box),6.)*clip(v(display_box)/6.,0,1)'
 rs=1.5*(1.025 if scenario in ('hot','early') else .965)
 s+=f'''
* U122 released at the operating point. Check worst falling threshold separately.
R125 VIN5 U122S 102k
R126 U122S 0 8.2k
R127 U122S EN 1.3meg
R129 VIN5 EN 22k
I122 VIN5 0 20u
C130 VIN5 0 {{.1u*CAP_SCALE}}
Bload VIN5 0 I={{{power}/max(6.,v(vin5))}}
Vdfuse entry dbefore 0
Rdfuse dbefore ddin .146
Bd1111 ddin drect I={{max(0,(v(ddin,drect)-{vf-.9*rd})/{rd})}}
Cd1111 ddin drect 100p
Rdpass drect limitin {qon+.035}
Rd1120 drect dctrl 12100
Cd1111ctrl dctrl 0 {{.1u*CAP_SCALE}}
Bdon dctrl 0 I={{90u*clip(v(dctrl)/2.5,0,1)}}
Cdstray drect 0 60p
Bdctrlclamp dctrl 0 I={{max((v(dctrl)-33.3)/1.81928,0)}}
R1121 drect duv 576k
R1122 duv dov 15k
* R1131 is a fitted zero ohm link from DISPLAY_DIV_RTN to GND.
R1123 dov 0 16.9k
{ov_clamp('1115','dov',v50,cap,leak,fault)}
Cd1103 limitin 0 {{.1u*CAP_SCALE}}
Rd1101 limitin 0 163900
BdisplayIq limitin 0 I={{.39m*clip(v(limitin)/4.,0,1)}}
{dyn}
* DC point seeded in the conducting region. Assert model consistency below.
Befuse limitin dout I={{if(time>1e-12,{law},v(limitin,dout)/{ron})}}
Cforward limitin dout 200p
Cd1104 dout 0 {{.1u*CAP_SCALE}}
Rcable2 dout wire_out {cable+.047+rs}
Lcable2 wire_out display_box {lead}u
Cbox display_box 0 {box}u
Bdisplay display_box 0 I={{{draw}}}
.nodeset v(dout)=11 v(display_box)=11 v(limitin)=11.4 v(input_gate)=22 v(INPUT_GATE_DRIVE)=22 v(PROTECTED_12V)=11.5 v(vin5)=11
.ic V(ptimer)=1.01499 V(allow_d)=1
.options method=gear maxord=2 reltol=1e-5 abstol=1n vntol=1u
.tran {step}u {T}u 0 {step}u
.control
run
set numdgt=10
set wr_singlescale
wrdata out.txt v(raw_12v) v(vin5) v(diode101,rev_blocked_12v) i(vd101) i(vdfuse) v(display_box) v(EN) v(allow) v(limitin) v(input_gate,protected_12v) i(lcable)
quit
.endc
.end
'''
 if mode=='pulse':
  # 790 ns of equivalent draw every 1.27 us. This is a specified
  # current challenge, not a closed-loop representation of U121.
  q=15+float(name)
  old='Bload VIN5 0 I={6.02875/max(6.,v(vin5))}'
  assert old in s
  draw=f"""Vdraw mul 0 PWL(0 .6220472441 {q-.01:.6f}u .6220472441 {q:.6f}u 0 {q+.006:.6f}u .8 {q+.790:.6f}u 1.2 {q+.796:.6f}u 0 {q+1.27:.6f}u 0 r={q:.6f}u)
Bload VIN5 0 I={{6.02875/max(6.,v(vin5))*1.27*v(mul)/.790}}"""
  vectors=s.split("wrdata out.txt ")[1].splitlines()[0]
  s=s.replace(old,draw).replace("method=gear","method=trap").replace("set numdgt=10","set numdgt=17")
  s=s.replace('.control','.save '+vectors+' v(mul)\n.control').replace('run\n','run\nmeas tran draw AVG v(mul) from=50u to=3860u\n')
 return s,T

def edge_case(phase,scene,source,when,peak,bank,dt):
 # Compare the board to the damped choke before changing the input copper.
 # Use the same converter pulse shape, cable and powered BOX as gen().
 s,_=gen(str(phase),'hot',12.2,20.,.70,120,6.02875,dt,'pulse')
 def sub(key,replacement):
  nonlocal s
  old,=[line for line in s.splitlines() if line.startswith(key+' ')]
  s=s.replace(old+'\n',replacement+'\n')
 if scene!='fitted':
  l,d,r={'low-L':(48,.060,2.32),'nominal-L':(68,.097,2.40),'high-L':(84,.133,2.48)}[scene]
  sub('R109',f'L109 PROTECTED_12V post {l}u\nRdcr post BUCK_FEED {d}\nR109 PROTECTED_12V BUCK_FEED {r}')
  sub('R110','R110 BUCK_FEED VIN5 .024')
 assert 'CAP_SCALE=1.56' in s
 s=s.replace('CAP_SCALE=1.56',f'CAP_SCALE={bank}')
 sub('VBAT','VBAT BAT breturn '+('PWL(0 11.5 60u 11.5 80u 12.15 190u 12.15)' if source==11.5 else str(source)))
 if when:
  sub('Bload',f'Vw W 0 PWL(0 1.30 {when}u 1.30 {when+.25}u {peak})\nBload VIN5 0 I={{v(w)/max(6.,v(vin5))*1.27*v(mul)/.790}}')
 sub('.tran',f'.tran {dt}u 190u 0 {dt}u')
 sub('meas','meas tran draw AVG v(mul) from=70u to=171.6u')
 return s,190.

def trial(spec):
 name,scene,target,edge,load,box,p,dt,case=spec
 if case=="overlap":
  s,T=edge_case(name,scene,target,edge,p,box,dt)
 else:
  s,T=gen(*spec)
 with tempfile.TemporaryDirectory() as tmp:
  path=Path(tmp)/'feed.cir';path.write_text(s)
  j=subprocess.run([os.environ['NGSPICE'],'-n','-b',str(path)],cwd=tmp,capture_output=True,text=True,timeout=(210 if case=="pulse" else 45))
  if j.returncode or not (path.parent/'out.txt').exists():raise ValueError((spec,j.stderr[-370:],j.stdout[-200:]))
  if case in ('pulse','overlap'):
   line,=[v for v in j.stdout.splitlines() if v.startswith("draw ")]
   mean=float(line.split("=")[1].split()[0])
   assert abs(mean-.790/1.27)<.001,(spec,mean)
  t,F,V,D,I,J,B,E,U,G,Q,common=np.loadtxt(path.parent/'out.txt').T
  assert abs(T-t[-1]*1e6)<.001 and np.all(np.diff(t)>0),(spec,t[-1],j.stderr[-320:])
 assert min(U)>.999 and Q.min()>6 and V.min()>9,(spec,V.min(),min(U),Q.min())
 y=dict(case=name,model=scene,source_V=target,edge_us=edge,display_A=max(load,0),display_W=max(-load,0),Cbox_uF=box,main_W=p,dt_us=dt,kind=case)
 if case=="overlap":
  y=dict(phase_us=name,model=scene,source_start_V=target,load_step_us=edge,Cscale=box,main_W=p,dt_us=dt)
 v=np.diff(V)/np.diff(t)*1e-6
 y.update(F1_lo_V=min(F),F1_hi_V=max(F),VIN_lo_V=min(V),VIN_hi_V=max(V),EN_lo_V=min(E),
    slew_up=max(v),slew_dn=-min(v),D101_V=max(D),Q101_V=min(Q),BOX_lo_V=min(B),BOX_hi_V=max(B),allow=min(U),limit_in=min(G))
 for n,x in [('F101',I),('F1101',J),('F1',common)]:
  lim={'F101':.79,'F1101':.89,'F1':1.79}[n]
  y[n+'_a']=x[0]
  y[n+'_peak']=max(abs(x))
  y[n+'_rms']=(np.trapezoid(x*x,t)/(t[-1]-t[0]))**.5
  y[n+'_over_us']=np.trapezoid((abs(x)>lim)*1.,t)*1e6
  y[n+'_surplus_A2s']=np.trapezoid(np.maximum(x*x-lim**2,0),t)
 return {k:round(float(x),9) if isinstance(x,(np.floating,float)) else x for k,x in y.items()}

def cases():
 for model in ['hot','room','fast','late','wide','early']:
  for V,T in [(12.2,20.),(12.2,1000.),(16.,20.),(16.,200.),(16.,4000.)]:
   for p in [5.50,6.02875]:
    yield ('paired',model,V,T,.70,120,p,.125 if T>20 else .075,'step')
  for load,c in [(.5,47),(.7,470),(.75,120)]:yield ('box',model,12.2,20.,load,c,5.50,.1,'step')
  for v in (12.13,12.2,16.,16.075):yield ('static',model,v,0.,.70,120,5.5,.1,'dc')
  for watts in (3.,4.5):
   for V,T in [(12.2,20.),(16.,20.),(16.,200.)]:
    yield ('loaded',model,V,T,-watts,120,5.50,.1,'step')
  for h in (5.,50.,500.,5000.):
   for amp in (.025,.050,.100,.250):yield ('ripple',model,amp,h,.70,120,6.02875,min(h/140.,1.),'sine')
def main():
 if sys.argv[1:]==['--overlap']:
  events=[(11.5,0,1.56,6.02875),(11.5,33,1.56,6.02875),(12.17,60,.35,7.05),
          (12.4,60,.35,7.05),(12.4,60,1.56,7.05),(12.4,60,.35,6.02875)]
  tasks=[(phase,m,v,t,.70,b,w,dt,'overlap')for m,phase,dt,(v,t,b,w) in itertools.product(
         ('fitted','low-L','nominal-L','high-L'),(0.,.635),(.021,.0105),events)]
  with ProcessPoolExecutor(8) as pool:
   rows=list(pool.map(trial,tasks))
 elif sys.argv[1:]==['--pulsed']:
  tasks=[(str(phase),m,12.2,20.,.70,120,6.02875,dt,'pulse')
         for m,phase,dt in itertools.product(('hot','fast','late','room'),(0.,.635),(.025,.0125))]
  with ProcessPoolExecutor(6) as pool:
   rows=list(pool.map(trial,tasks))
 else:
  with ProcessPoolExecutor(7) as pool:
   rows=list(pool.map(trial,cases()))
 w=csv.DictWriter(sys.stdout,list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows)
if __name__=='__main__':main()
