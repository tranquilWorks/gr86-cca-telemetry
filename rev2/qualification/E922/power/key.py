"""F1 key and crank. NGspice, E920 two cable returns, time in ms.
Behavioral recovery, switch and level-1 FET fits, bounded-power load.
The separate COT replay supplies boot and step demands. The display
uses a parameterized SHDN delay. Each LTC4367 has its own fitted ladder
and qualification timer. Timing parameters match for simultaneous release.
"""
from feed import gen,display_timer,Path,os,subprocess,np,tempfile,ProcessPoolExecutor,csv,sys
def circuit(supply,floor,fall,rise,model,cbox,demand,main,dt,crank,**ov):
 high=model not in ('room',)
 slow=model.startswith('hot')
 load=max(.01,demand)
 deck,t=gen('start',('hot' if high else 'room'),12.2,20.,load,cbox,main,dt,**ov)
 s=deck[:deck.index('Bload VIN5')]
 s+=deck[deck.index('Vdfuse entry'):deck.index('Befuse limitin')]
 def sub(key,other):
  nonlocal s
  line,=[x for x in s.splitlines() if x.startswith(key+' ')]
  s=s.replace(line+'\n',other+'\n')
 if model.endswith('-1265'):s=s.replace('CAP_SCALE=1.56','CAP_SCALE=1.265')
 # Crank from sustained operation. Key-on from a connected, disabled board.
 T=475.+rise+fall if crank else 235.
 if crank:
  src=f'PWL(0 {supply} 230m {supply} {230+fall}m {floor} {260+fall}m {floor} {260+fall+rise}m {supply} {T}m {supply})'
 else:
  src=str(supply)
 sub('VIGN', 'VIGN IG breturn PWL(0 0 2m 0 2.1m 12)')
 sub('VBAT', 'VBAT BAT breturn '+src)
 sub('I122','B122 VIN5 0 I={20u*clip(v(vin5)/2,0,1)}')
 sub('R110','R110 BUCK_FEED VIN5 .524')
 sub('Rdpass','Rdpass drect dpre .263')
 sub('R109','R109 PROTECTED_12V BUCK_FEED .024')
 # Ramp approximates 30..60uA / 7.3..13nF, first board check needed.
 sense=17 if slow else 8
 wait,run=(37.5,28.0) if slow else (21.,12.)
 # 470 nF slew command. Zero means SHDN switches on right at controller release.
 ramp= .095/.588 if slow else .14025/.32
 lim=.8*(1.05/.9948 if high else .95/1.0052)
 rev=0
 en=28+run
 ltime=0 if model=='low' else en
 # Count only external application load above the TK of its supply.
 box=f'{demand}*clip((v(display_box)-5)/2,0,1)' if demand>=0 else f'{-demand}/max(v(display_box),6)*clip((v(display_box)-5)/2,0,1)'
 ldraw='1.3+4.85*clip(v(stage)/1.75,0,1)' # 6.15W on fast boot
 # Open-drain release timer sees the *actual* resistor network with positive feedback.
 signals='v(raw_12v) v(vin5) v(EN) v(stage) i(vd101) i(vdfuse) v(display_box) v(release) v(allow) v(watts) v(limitin) v(dg) v(dv) v(senseok) v(ctr) i(lcable) v(don) v(input_ov) v(dov) v(boxen) v(drect)'
 s+=f'''
B122decision targetok 0 V={{clip(.5+(v(U122S)-{.81584+(.008 if slow else -.008 if model=='low' else 0)}+.01584*v(senseok))*3000,0,1)}}
R122sw targetok senseok 1
C122sw senseok 0 .27u
R122sense senseok delayok 1
C122sense delayok 0 {sense/.693147}u
* 2 percent hysteresis between SENSE crossings.
Bctr 0 ctr I={{clip(20*(v(delayok)-.50),0,1)*1m*clip({wait+1}-v(ctr),0,1)-clip(20*(.55-v(delayok)),0,1)*v(ctr)}}
Cctr ctr 0 1u
Rctr ctr 0 1e10
Breleased qualify 0 V={{clip((v(ctr)-{wait-1.})*500,0,1)}}
Rqd qualify release 1
Cqd release 0 180n
Cuv EN 0 36p
Buv EN 0 I={{v(EN)*(1-v(release))*.02}}
Btimer 0 stage I={{clip(40*(v(release)-.49),0,1)*1m*clip(125-v(stage),0,1)-clip(40*(.515-v(release)),0,1)*v(stage)/2}}
Cstage stage 0 1u
Rstage stage 0 1e10
Bwatts raw_w 0 V={{clip((v(release)-.99)*100,0,1)*(1.30+4.85*clip(v(stage)/1.75,0,1)*clip(2000*(2.4-v(stage)),0,1)+5.75*clip(2000*(v(stage)-{run+4}),0,1)-{7.05-main}*clip(2000*(v(stage)-{run+4.5}),0,1))}}
Rinlet raw_w watts 1
Cinlet watts 0 100n
Bload VIN5 0 I={{v(watts)/max(v(vin5),6)*clip(v(VIN5)/6,0,1)}}
* U1103, then U1101, 1.5 ohm ballast and cable. Off behavior approximated.
{display_timer(6)}
VD1101 limitin di 0
BD1101 di 0 I={{max((v(di)-29.5)/.24353,0)}}
Bdg 0 dg I={{clip(50*(v(don)-.495),0,1)*3m*clip(20-v(dg),0,1)-clip(50*(.515-v(don)),0,1)*v(dg)/20}}
Cdg dg 0 1u
Rdg dg 0 1e8
Bdfet dpre limitin I={{clip(min(v(dpre,limitin)/.015,10*(v(dg)-v(limitin))),0,5)}}
Cdfet dpre limitin 100p
Bboxen boxen 0 V={{clip(20*(v(don)-.5),0,1)*clip((v(stage)-{ltime})*100.,0,1)}}
Bdvdt 0 dv I={{v(boxen)*{ramp}m*clip(21-v(dv),0,1)-(1-v(boxen))*v(dv)/6.6}}
Cdvdt dv 0 1u
Rdvdt dv 0 1e10
Befuse limitin dout I={{clip(min(v(limitin,dout)/.25,(v(dv)-v(dout))/.02),0,{lim})}}
Cforward limitin dout 200p
Cd1104 dout 0 {{.1u*CAP_SCALE}}
Rcable2 dout wire_out 1.785
Lcable2 wire_out display_box 5u
Cbox display_box 0 {cbox}u
Rbox display_box 0 51k
Bdisplay display_box 0 I={{{box}}}
.ic V(dtimer)={rev*1.01499} V(don)={rev} V(ptimer)={rev*1.01499} V(allow_d)={rev} V(ctr)={rev*(wait+1)} V(stage)={rev*125} V(dg)={rev*20} V(dv)={rev*21}
.nodeset v(input_gate)={rev*22} v(INPUT_GATE_DRIVE)={rev*22} v(PROTECTED_12V)={rev*11.5} v(vin5)={rev*11} v(en)={rev*11} v(dout)={rev*11} v(limitin)={rev*11} v(display_box)={rev*10}
.options method=gear maxord=2 reltol=1e-4 abstol=10n vntol=5u itl4=100
.tran {dt}u {T}m 0 {dt}u
.control
save {signals}
run
set numdgt=16
set wr_singlescale
wrdata out.txt {signals}
quit
.endc
.end
'''
 return s,T
def run(spec,debug=False):
 supply,floor,tf,tr,model,cbox,demand,main,dt,dip=spec
 w,T=circuit(*spec)
 with tempfile.TemporaryDirectory() as tmp:
  p=Path(tmp)
  (p/'cycle.cir').write_text(w)
  if debug:Path('last.cir').write_text(w)
  q=subprocess.run([os.environ['NGSPICE'],'-n','-b','cycle.cir'],cwd=p,timeout=100,capture_output=True,text=True)
  if q.returncode or not (p/'out.txt').exists():raise ValueError((spec,q.stderr[-550:]))
  time,raw,vi,en,stage,a,b,box,enable,prot,load,lim,dg,dv,sen,ctr,common,don,ov,dov,cmd,drect=np.loadtxt(p/'out.txt').T
  t=1e3*time
  if debug: print('initial',raw[0],prot[0],vi[0],en[0],stage[0],dv[0],box[0],ctr[0],sen[0],a[0],b[0])
  assert abs(T-t[-1])<1.e-5 and all(np.diff(t)>0),(spec,t[-1],q.stderr[-400:])
  if debug:
   import shutil
   shutil.copy(p/'cycle.cir','sample.cir');shutil.copy(p/'out.txt','sample.out')
 if dip:
  select=t>225
  don,ov,dov,cmd,drect=[x[select] for x in (don,ov,dov,cmd,drect)]
  t,raw,vi,en,stage,a,b,box,enable,prot,load,lim,dg,dv,sen,ctr,common=[x[select]for x in (t,raw,vi,en,stage,a,b,box,enable,prot,load,lim,dg,dv,sen,ctr,common)]
  t-=225.;T-=225.
  assert min(load[:10])>4 and min(box[:10])>7,(spec,min(load[:10]),min(box[:10]))
 idx=(enable>=.5).astype(int)
 up=t[1:][np.diff(idx)>0]
 down=t[1:][np.diff(idx)<0]
 slew=np.diff(vi)/np.diff(t)*.001
 z=t>1
 l=t>max(T-10,0)
 def peak(x):return np.max(abs(x[z]))
 def rms(x):return np.sqrt(np.trapezoid(x[l]**2,t[l])/np.ptp(t[l]))
 def arg(x):return t[z][np.argmax(abs(x[z]))]
 def last(x):return x[-1]
 when=lambda x: x[-1] if len(x) else -1
 y=dict(V=supply,floor=floor,fall_ms=tf,rise_ms=tr,case=model,Cbox=cbox,display=demand,main_W=main,dt_us=dt,crank=dip,
  starts=len(up),stops=len(down),last_up_ms=when(up),last_down_ms=when(down),raw_end=last(raw),vi_end=last(vi),box_end=last(box),load_end=last(load),main_peak=peak(a),display_peak=peak(b),pair_peak=peak(common),main_max_ms=arg(a),display_max_ms=arg(b),main_end=rms(a),display_end=rms(b),slew_up=max(slew),slew_dn=-min(slew),EN_excess=max(en-vi),EN_low=min(en),pair_end=rms(common),
  display_on=np.count_nonzero(np.diff((don>.5).astype(int))>0),display_off=np.count_nonzero(np.diff((don>.5).astype(int))<0),
  allowed=last(don),main_allowed=last(prot),ready=last(cmd),U101=max(ov),U1103=max(dov),
  stable_min_VIN=min(vi[l]),stable_min_BOX=min(box[l]),steady_rect_d=min(drect[l]))
 return {k:round(float(v),7)if isinstance(v,(float,np.floating))else v for k,v in y.items()}
def cases():
 for model in ['hot','room','low']:
  for v in (12.15,16.0):
   for demand in (-3.,-4.5,.7):
    yield (v,0,0,0,model,120,demand,5.50,4.,0)
  for vi in (6.,9.0,10.8,11.5):
   for rise in (5.,.020):
    yield (12.15,vi,.1,rise,model,120,.70,6.02875,3.,1)
  for cap in (47,470):
   yield (12.15,6.,.1,2,model,cap,-4.50,5.5,3.,1)
 for model in ['hot-1265','low-1265','hot','low']:
  for demand in (.70,-4.50):
   for rise in (.020,.040,.1,1.):
    if demand==.70 and rise==.020 and '-' not in model:continue
    yield (12.15,11.5,.1,rise,model,120,demand,6.02875,1.,1)
def service():
 # Both installed loads through the hot shared loom. The 11.5 V control
 # is outside the operating range. Negative values denote BOX watts.
 for v in (11.5,12.,13.8,16.):
  for w,p in ((-3.,5.5),(.70,6.02875)):
   yield (v,0,0,0,'hot',120,w,p,3.,0)
def main():
 with ProcessPoolExecutor(8)as pool:
  out=None
  for row in pool.map(run,service() if 'service' in sys.argv else cases()):
   if out is None:
    out=csv.DictWriter(sys.stdout,list(row),lineterminator='\n')
    out.writeheader()
   out.writerow(row)
   sys.stdout.flush()
if __name__=='__main__':main()
