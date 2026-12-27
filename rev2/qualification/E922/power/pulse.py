"""Applied pulses, including deliberate overstress. Two fully energized branches.
The source rise rate, delay, lead inductance, rectifier, clamp slopes and MOSFET
are hypotheses. A static TVS slope is not an energy or a lifetime model.
"""
from feed import *
def display_fet():
 return f'''
Bdg 0 dgate I={{clip(100*(v(don)-.495),0,1)*IUP*clip((v(limitin)+11-v(dgate)),0,1)-clip(100*(.505-v(don)),0,1)*clip(v(dgate,limitin)/10,0,0.03)}}
Rdg1 dgate dg 10
Rdg2 dgate dslew 5.1k
Cdmain dslew 0 7.3n
Rdg3 dg limitin 1e9
VQ1103 drect dqdrain 0
Mdpass dqdrain dg dqs dqs n_q101 W=1 L=1
Rdqr dqs limitin {{0.075*RDS_SCALE+.035}}
Cdqgs dg dqs {{CgsQ}}
Cdqgd dg dqdrain {{CgdQ}}
Cdqds dqdrain dqs 50p
Ddqbody dqs dqdrain d_body
Bd1114 dg limitin I={{max((v(dg,limitin)-15.6)/20,0)}}
Dd1114f limitin dg d_small
'''

def pulse(spec,*,capture=None,lead=.060,**ov_options):
 voltage,z,wire,bank,delay,width,dt=spec
 initial=16. if z>=4 else 12.6
 end=20.1+width
 total=end+100
 deck,_=gen('pulse','hot',12.2,20,.70,120,6.02875,dt,**ov_options)
 s=deck[:deck.index('.nodeset ')]
 def sub(k,other):
  nonlocal s
  old,=[t for t in s.splitlines() if t.startswith(k+' ')]
  s=s.replace(old+'\n',other+'\n')
 sub('VBAT',f'VBAT BAT breturn PWL(0 {initial} 20u {initial} 20.1u {voltage} {end}u {voltage} {end+.1}u {initial})')
 sub('Rtake',f'Bsource BAT asc I={{v(BAT,asc)/(.001+{z-.1}*clip((time-20u)/.05u,0,1)*clip(({end+.1}u-time)/.05u,0,1))}}')
 sub('Lcable',f'Lcable cable_r RAW_12V {wire}u')
 s=s.replace('CAP_SCALE=1.56',f'CAP_SCALE={bank}')
 sub('Cdelay',f'Cdelay allow_d 0 {delay/.693147}u')
 sub('Bload','Bload VIN5 0 I={6.02875/max(6.,v(vin5))*clip(v(vin5)/7.,0,1)}')
 sub('Rdpass','')
 sub('Befuse','Befuse limitin dout I={max(0,min(v(limitin,dout)/.25,.845))*clip((19.35-v(limitin))/.25,0,1)}')
 # Display active network mirrors the main controller family and MOSFET.
 s+=f'''
Cenable EN 0 36p
{display_timer(delay)}
{display_fet()}
VD1101 limitin di 0
BD1101 di 0 I={{max((v(di)-29.5)/.24353,0)}}
.ic V(dtimer)=1.01499 V(ptimer)=1.01499 V(allow_d)=1 V(don)=1
.nodeset v(dout)=11 v(display_box)=11 v(limitin)=11.4 v(input_gate)=22 v(INPUT_GATE_DRIVE)=22 v(PROTECTED_12V)=11.5 v(vin5)=11 v(dgate)=22
.options method=gear maxord=2 reltol=5e-5 abstol=1n vntol=1u
.tran {dt}u {total}u 0 {dt}u
.control
run
set numdgt=11
set wr_singlescale
wrdata out.txt v(raw_12v) v(vin5) v(EN) v(u122s) v(diode101,rev_blocked_12v) i(vd101) i(vdfuse) v(display_box) v(limitin) v(protected_12v) v(input_gate,protected_12v) v(dg,limitin) v(rev_blocked_12v) v(drect) i(vd103) i(vd1101) i(vd105) i(lcable) i(vq101) i(vq1103) v(input_ov) v(dov) v(protect_ctrl_vin) v(dctrl) v(input_uv) v(duv) v(clamp105) i(vz106) i(vz1115) i(vc106) i(vc1115) v(allow_d) v(don) v(ov_bad) v(dov_bad) v(pvalid) v(dvalid) v(fh1in,fh1out)
quit
.endc
.end
'''
 knee,slope,ll,cc=map(float,os.getenv('TV','104,.905,12,300').split(','))
 sub('R105lead',f'R105lead clamp105_r clamp105 {lead}')
 sub('L105',f'L105 clamp105_wire clamp105_r {ll}n')
 sub('BD105',f'BD105 clamp105 0 I={{(max(0,v(clamp105)-{knee})-max(0,-v(clamp105)-{knee}))/{slope}}}')
 sub('CD105',f'CD105 clamp105 0 {cc}p')
 if capture:Path(capture).write_text(s)
 with tempfile.TemporaryDirectory()as tmp:
  f=Path(tmp)/'pulse.cir';f.write_text(s)
  for i in range(3):
   sim=s if not i else s.replace('reltol=5e-5 abstol=1n vntol=1u','reltol=2e-4 abstol=50n vntol=5u trtol=3 itl4=220').replace('method=gear maxord=2','method=gear maxord=1' if i==2 else 'method=trap maxord=2')
   f.write_text(sim)
   a=subprocess.run([os.environ['NGSPICE'],'-b','-n',f],capture_output=True,text=True,cwd=tmp,timeout=29)
   if 'aborted' not in a.stdout+a.stderr:break
  if a.returncode or 'aborted' in a.stderr+a.stdout or not (f.parent/'out.txt').exists():raise RuntimeError((spec,a.stderr[-430:],a.stdout[-235:]))
  t,raw,vin,en,watch,rev,F,J,box,lim,pr,gate,dg,r,q,x,y,b,c,g,h,ov,od,u,w,m,n,tvvolt,za,zb,ca,cb,ok,dk,trip,dtrip,pv,dv,fh=np.loadtxt(f.parent/'out.txt').T
  if t[-1]*1e6<total-.0001:raise ValueError((spec,t[-1],a.stderr[-280:],a.stdout[-110:]))
  assert np.all(np.diff(t)>0)and min(lim[0],pr[0],vin[0],box[0])>8,spec
 heat=lambda u,i:1000*np.trapezoid(np.maximum(0.,u*i),t)
 d=dict(method=i,V=voltage,R=z,L=wire,C=bank,lag_us=delay,width=width,dt_us=dt,raw=max(raw),neg=min(raw),d101_rev=max(-rev),F101=max(abs(F)),F1101=max(abs(J)),common=max(abs(c)),cable_A2s=heat(c,c)/1e3,ic_vin=max(max(u),max(w)),uv_hi=max(max(m),max(n)),knee=knee,slope=slope,ll=ll,cc=cc,
   vin=max(vin),watch=max(watch),en=max(en),min_en=min(en),en_diff=max(en-vin),vlimit=max(lim),box=max(box),vgs=max(max(gate),max(dg)),neg_vgs=min(min(gate),min(dg)),
   u101=max(ov),u1103=max(od),raw_rect=max(max(r),max(q)),vds=max(max(r-pr),max(q-lim)),Q101_mJ=heat(r-pr,g),Q1103_mJ=heat(q-lim,h),F101_A2s=heat(F,F)/1e3,F1101_A2s=heat(J,J)/1e3)
 for k,u,i in [('D103',pr,x),('D105',tvvolt,b),('D1101',lim,y)]:
  d[k+'_A']=max(abs(i));d[k+'_mJ']=heat(u,i)
 # VZ includes C*dV/dt. VC captures junction conduction alone.
 # First detected OV and removal of drive from t=20 us, -1 if absent.
 def at(test):
  match=t[(t>=20e-6)&test]
  return match[0]*1e6-20 if len(match) else -1
 for ref,o,zp,cp,act,cmd,valid in [('D106',ov,za,ca,trip,ok,pv),('D1115',od,zb,cb,dtrip,dk,dv)]:
  d.update({ref+'_'+k:v for k,v in dict(min_V=min(o),pk_uA=1e6*max(abs(zp)),avalanche_uA=1e6*max(cp),
      nJ=1e6*heat(o,cp),trip_us=at(act>.5),off_us=at(cmd<.5),
      valid_end=int(valid[-1]>.5),gate_end=int(cmd[-1]>.5)).items()})
 d.update(FH1_peak_V=max(abs(fh)),FH1_mJ=heat(fh,c),u101_vgs_end=gate[-1],u1103_vgs_end=dg[-1])
 return {k:round(float(v),8) for k,v in d.items()}
if __name__=='__main__':
 opts=[(v,r,l,b,d,20.,.025) for v,r,l,b,d in itertools.product([-100.,-40.,24.,36.,60.,101.,177.],[.25,4.],[1.,10.],[.35,1.56],[6.,20.])]
 opts+=[(v,.25,1.,.35,20.,20.,.005) for v in (-100.,36.,60.,101.,177.)]
 with ProcessPoolExecutor(6) as pool:
  w=None
  for row in pool.map(pulse,opts):
   if not w:w=csv.DictWriter(sys.stdout,list(row),lineterminator='\n');w.writeheader()
   w.writerow(row)
