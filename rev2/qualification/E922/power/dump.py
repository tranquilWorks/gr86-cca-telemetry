"""One 12 V alternator event or a short stress pulse from a running pair.
Time in seconds internally. TI SLYY168 ch. 11, single-pulse approximation.
Uses the startup loads and the pulse-deck pass transistors. No thermal feedback.
"""
from key import circuit
from pulse import display_fet, pulse
from feed import Path, np, os, subprocess, tempfile, csv, sys, ProcessPoolExecutor

def event(case):
 # Voltage, excitation peak, clipped output, source R, nominal time to 10%,
 # hot harness already in series. Short pulse R below includes the harness.
 label,us,clip,rs,td,*diagnostic=case
 control=label.endswith('-open')
 base=14. if td else 12.6
 s,_=circuit(base,0,0,0,'hot',120,.7,6.02875,3.,0,fault='open' if control else '')
 s=s[:s.index('.options')]
 def sub(key,other):
  nonlocal s
  old,=[x for x in s.splitlines() if x.startswith(key+' ')]
  s=s.replace(old+'\n',other+'\n')
 sub('Rdpass','')
 s=s[:s.index('Bdg 0 dg')]+display_fet()+s[s.index('Bboxen boxen'):]
 # Preserve the OV interlock from the stress model.
 be,=[x for x in s.splitlines() if x.startswith('Befuse ')]
 sub('Befuse',be[:-1]+'*clip((19.35-v(limitin))/.25,0,1)}')
 t0=.23
 if td:
  # A 12.5 ms linear ramp has a 10 ms 10-90 rise. Exponential tail,
  # with the 10% point td after 10% on the leading edge. Stop after
  # three decades plus 250 ms for recovery. Extra breakpoint at peak.
  tr=.0125
  tau=(td-.9*tr)/np.log(10.)
  stop=t0+tr+3*tau*np.log(10.)+.25
  sub('VBAT',f'''Vrise rise 0 PWL(0 0 {t0} 0 {t0+tr} 1)
Bbat BAT breturn V={{min({clip},{base}+{us-base}*v(rise)*exp(-max(0,time-{t0+tr})/{tau}))}}''')
  sub('Rtake',f'Rtake BAT asc {rs+.001}')
 else:
  # Force fine breakpoints through the transient only.
  stop=t0+.26
  knots=' '.join(f'{t0+k*2.5e-8:.10f} {us if 4<=k<=804 else base if k==0 or k>=808 else base+(us-base)*min(k,808-k)/4}' for k in range(1081))
  sub('VBAT',f'VBAT BAT breturn PWL(0 {base} {knots})')
  sub('Rtake',f'Bsource BAT asc I={{v(BAT,asc)/(.001+{rs-.1}*clip((time-.23)/.05u,0,1)*clip((.2300202-time)/.05u,0,1))}}')
  sub('Lcable','Lcable cable_r RAW_12V 10u')
  sub('BD105','BD105 clamp105 0 I={max(0,v(clamp105)-114.4)-max(0,-v(clamp105)-114.4)}')
  sub('L105','L105 clamp105_wire clamp105_r 16n')
  sub('CD105','CD105 clamp105 0 180p')
 # Keep the measured nodes and save only the loaded window.
 sig='v(raw_12v) v(rev_blocked_12v) v(drect) v(input_ov) v(dov) v(allow_d) v(don) v(protect_ctrl_vin) v(dctrl) v(protected_12v) v(limitin) v(vin5) v(display_box) v(watts) i(lcable) i(vd105) i(vc106) i(vc1115) v(pvalid) v(dvalid) i(vd101) i(vdfuse) v(ov_bad) v(dov_bad) v(input_gate) v(dg)'
 s+=f'''.options method=gear maxord=2 reltol=5e-5 abstol=1n vntol=1u itl4=200
.tran 4u {stop} .225 4u
.control
save {sig}
run
set numdgt=13
set wr_singlescale
wrdata out.txt {sig}
quit
.endc
.end
'''
 with tempfile.TemporaryDirectory() as tmp:
  p=Path(tmp)
  (p/'dump.cir').write_text(s)
  a=subprocess.run([os.environ['NGSPICE'],'-n','-b','dump.cir'],cwd=p,timeout=120,capture_output=True,text=True)
  if a.returncode or 'aborted' in a.stdout+a.stderr or not (p/'out.txt').exists():raise RuntimeError((case,a.stderr[-450:]))
  t,raw,m,d,u,v,g,h,ic,dc,pr,lim,vin,box,w,i,z,za,zb,va,vb,ia,ib,oa,ob,ga,gb=np.loadtxt(p/'out.txt').T
  assert abs(t[-1]-stop)<1e-8 and np.all(np.diff(t)>0) and w[0]>6 and box[0]>7,(case,t[-1],w[0],box[0])
 def integral(x):return np.trapezoid(x,t)
 def times(x):
  y=np.diff((x>.5).astype(int))
  return [t[1:][y==a] for a in (-1,1)]
 def when(x,k=0):return (x[k]-t0)*1e3 if len(x) else -1
 row=dict(case=label,Us=us,clip_V=clip,R=rs,td_ms=td*1000,raw_max=max(raw),raw_min=min(raw),main_bus=max(pr),display_bus=max(lim),VIN=max(vin),BOX=max(box),
     ctrl=max(max(ic),max(dc)),Vds=max(max(m-pr),max(d-lim)),Vgs=max(max(ga-pr),max(gb-lim)),
     D105_A=max(abs(z)),R101_W=max((m-ic)**2)/12100,R1120_W=max((d-dc)**2)/12100,
     F101_peak=max(abs(ia)),F1101_peak=max(abs(ib)),FH1_peak=max(abs(i)),FH1_A2s=integral(i*i),
     FH1_hot_RMS=np.sqrt(integral(i*i)/np.ptp(t)),VIN_end=vin[-1],BOX_end=box[-1],W_end=w[-1])
 for ref,pin,current,gate,valid,bad in [('D106',u,za,g,va,oa),('D1115',v,zb,h,vb,ob)]:
  off,on=times(gate)
  row.update({ref+'_'+k:x for k,x in dict(peak=max(pin),min=min(pin),uA=1e6*max(abs(current)),
     nJ=1e9*integral(np.maximum(0,pin*current)),trips=len(off),restarts=len(on),OV_ms=when(times(bad)[1]),
     off_ms=when(off),valid_ms=when(times(valid)[1],-1),on_ms=when(on,-1),enabled=int(gate[-1]>.5)).items()})
 if diagnostic:
  # Absolute peak can occur during either edge or the delayed re-arm.
  for key,amp,limit in [('F101',ia,.79),('F1101',ib,.89)]:
   before=t<t0
   during=(t>=t0)&(t<t0+tr)
   after=t>=t0+tr
   ipeak=np.argmax(abs(amp))
   row.update({key+'_'+k:x for k,x in dict(peak_ms=(t[ipeak]-t0)*1e3,signed=amp[ipeak],
      pre=max(abs(amp[before])),rise=max(abs(amp[during])),tail=max(abs(amp[after])),
      over_us=1e6*integral((abs(amp)>limit).astype(float))).items()})
 return {k:round(float(x),8) if not isinstance(x,str) else x for k,x in row.items()}

def sensitivity(case):
 # Remove the diode and its capacitance on the faulted node. Also bracket
 # low C, cold/hot V50, leakage and the adverse rail transient.
 v,fault,volts,pf,na,bank,delay=case
 a=pulse((v,.25,10.,bank,delay,20.,.025),fault=fault,v50=volts,cap=pf,leak=na)
 return dict(fault=fault or 'none',V50=volts,pF=pf,nA=na,**{k:a[k] for k in
  ('V','C','lag_us','u101','u1103','vds','vin','vlimit','D1101_A','D106_trip_us','D1115_trip_us','D106_off_us','D1115_off_us','D106_avalanche_uA','D1115_avalanche_uA','D106_nJ','D1115_nJ')})
def low_lead(case):
 # Hold L fixed to isolate a 10 mOhm reduction beyond the estimated Cu delta.
 return dict(lead_mohm=50,**pulse(case,lead=.05))

if __name__=='__main__':
 os.environ['TV']='114.4,1.,16,180'
 if 'lead' in sys.argv:
  # H2 TVS pour. Adverse TV clamp at the original three display failures,
  # D101 reverse, pass FET and peak TVS current challenges.
  fun=low_lead
  opts=[(v,r,l,b,d,20.,dt) for v,r,l,b,d,dt in [
   (177,.25,10,.35,6,.025),(177,.25,10,1.56,6,.025),(177,.25,10,1.56,20,.025),
   (-100,4,1,1.56,6,.025),(-100,.25,10,.35,6,.025),(177,.25,1,.35,20,.005)]]
 elif 'sensitivity' in sys.argv:
  fun=sensitivity
  opts=[(177.,f,4.35,150,100,b,d) for f in ('open106','open1115') for b,d in ((.35,6.),(1.56,6.),(1.56,20.))]
  opts.extend((177.,'',x,c,n,1.56,6.) for x,c,n in [(4.5,1,0),(4.35,20,0),(3.90,75,10),(3.43,150,100)])
  opts.extend((v,f,4.35,150,100,1.56,6.) for f in ('open','') for v in (24.,36.,101.))
 elif 'isolate' in sys.argv:
  fun=event
  opts=[(k+f,us,v,.5,.4,True) for k,us,v in [('B',101.,35.),('A',79.,79.)] for f in ('','-open')]
 else:
  fun=event
  opts=[('B',101.,35.,.5,.4),('A',79.,79.,.5,.4),('fast',177.,177.,.25,0.),('reverse',-100.,0.,.25,0.)]
 with ProcessPoolExecutor(4) as pool:
  w=None
  for row in pool.map(fun,opts):
   if not w:
    w=csv.DictWriter(sys.stdout,list(row),lineterminator='\n')
    w.writeheader()
   w.writerow(row)
   sys.stdout.flush()
