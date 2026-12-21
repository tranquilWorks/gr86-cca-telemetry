"""E9.20 live display branch sensitivity, sharing the main wire, fuse feed and return.

No proprietary IC model. Hold both switches on only where the solved supply
is within its comparator window. Use an optimistic instantaneous current
ceiling or an unclipped 150 mOhm path as an overcurrent control. Include
the line's stored energy and a separate remote winding resistance. The
E912 startup coefficient is enforced only as an explicit tracking trial.
"""
import sys,math
from pathlib import Path
from itertools import product
import numpy as np
import input_slew as seq
import input_protected as protected
from inlet import require,write
from input_check import get
ROOT=Path(__file__).resolve().parent.parent
sys.path.append(str(ROOT/'thermal'))
import loads

LOW=.9450855551134101
HIGH=1.0554885404101326
# Incremental branch diode slope is a sensitivity term. VF is at 0.9 A.
STACK={
 'normal':(.985,.10,.15,.15,.2,2.,1.,LOW),
 'hot':(1.15,.12,.24,.25,.2,5.,1.65,HIGH),
 'light':(.72,.05,.10,.15,.10,1.,.5,HIGH),
 'delay':(.72,.05,.10,.15,.10,1.,.5,999.),
}
MODES={'native':('native',0.),'main':('slow',0.),'both':('slow',.001),'cool':('slow',.0007)}


def fitter(original,mode,kind,C,tail=0.,kohm=12.,accuracy=.05,extra_mA=0.):
    ohm=loads.upstream()
    main,rate=MODES[mode]
    vf,rd,qon,ron,cable,lead,g,limit=STACK[kind]
    # 12 kOhm case anchored to the E912 ±5% 1 A bin. Other values
    # deliberately use ±5, 10 or 15% estimation without supplier credit.
    if limit!=999.:
        sign=-1 if limit==LOW else 1
        limit=12.*(1.+sign*accuracy)/(kohm*(1.-sign*.0052))
    def apply(path,v,tag,jump,clamp,adjust,observe,**kwargs):
        def electrical(s):
            s=adjust(s)
            def replace(a,b):
                nonlocal s
                require(s.count(a)==1,'display fixture '+a)
                s=s.replace(a,b)
            if main!='native':
                import re
                s=seq.augment(s,main)
                rough=6.02875/11.6+.012
                source=11.81-.30*rough
                target=source-seq.BUDGET[main][0]*rough
                for node,val in (('PROTECTED_12V',source),('reference',source),
                                ('filtered',target),('addpass',target),('vin5',target-.038*rough)):
                    s=re.sub(rf'v\({node}\)=[0-9.]+',f'v({node})={val:.10g}',s)
            if tail:
                old,=[a for a in s.splitlines()if a.startswith('.tran ')]
                _,step,end,z,maximum=old.split()
                replace(old,f'.tran {step} {float(end[:-1])+tail:.12g}u {z} {maximum}')
            # A shared hot feed, followed by the independent power tracks.
            # Subsequent path lengths on the main branch retain the original model.
            common=g*min(ohm['F101.1'],ohm['F1101.1'])
            head=.12+g*(ohm['F1101.1']+ohm['D1111.2'])-common
            post=qon+g*(ohm['Q1103.2']+ohm['U1101.1'])
            far=cable+g*ohm['J705.1']
            ref='dcontrol'if rate else 'defuse'
            servo=''if not rate else f'''
Bservo 0 dcontrol I={{clip(v(defuse,dcontrol),-.05,{.010*rate})}}
Cservo dcontrol 0 10n
Rservo dcontrol 0 1G
.nodeset v(dcontrol)=11.4'''
            replace('Rfuse RAW_12V FUSED_12V 0.12',f'''Rentry RAW_12V both_feed {common}
Rfuse both_feed FUSED_12V 0.12
Vf1101 both_feed dbefore 0
Rdfuse dbefore ddin {head}
Bd1111 ddin drect I={{max(0,(v(ddin,drect)-{vf-.9*rd})/{rd})}}
Cd1111 ddin drect 100p
Rdpass drect defuse {post}
Rd1120 drect dctrl 12100
Cd1111ctrl dctrl 0 {{.1u*CAP_SCALE}}
Bdon dctrl 0 I={{90u*clip(v(dctrl)/2.5,0,1)}}
Cd1115 drect 0 300p
RdUV drect 0 624160
Cd1102 defuse 0 {{1.1u*CAP_SCALE}}
Rd1101 defuse 0 163900
BdisplayIq defuse 0 I={{.3m*clip(v(defuse)/4.,0,1)}}
{servo}
Befuse defuse dpost I={{clip(v({ref},dpost)/{ron},0,{limit})}}
Cforward defuse dpost 200p
Cd1104 dpost 0 {{.1u*CAP_SCALE}}
Rcable2 dpost wire_out {far}
Lcable2 wire_out display_box {lead}u
Cbox display_box 0 {C}u
.nodeset v(defuse)=11.4 v(display_box)=11.1 v(dpost)=11.3 v(drect)=11.6''')
            replace('Bdisplay RAW_12V 0','Bdisplay display_box 0')
            replace('clip(v(RAW_12V)/6.', 'clip(v(display_box)/6.')
            replace('v(vcap) i(vsnub) v(protect_ctrl_vin) v(fused_12v) v(input_ov) v(input_uv)',
                    'v(display_box) i(vf1101) v(drect) v(fused_12v) v(defuse) v(dpost)')
            if rate:replace(' v(ov_bad) v(clamp105) ',' v(dcontrol) v(clamp105) ')
            # Estimate the energized state. ngspice solves the initial
            # node voltages independently using the nonlinear circuit.
            if seed=='flat':return s
            import re
            amps=float(re.search(r'Bdisplay display_box 0 I=\{([.0-9]+)\*',s).group(1))
            guess=12.6-(.1+common)*(.54+amps)-head*amps-vf+(.9-amps)*rd
            if seed!='solved':guess+=float(seed)
            reg=guess-amps*post
            for node,val in (('drect',guess),('defuse',reg),('dcontrol',reg),
                             ('dpost',reg-amps*ron),('display_box',reg-amps*(ron+far))):
                s=re.sub(rf'v\({node}\)=[0-9.]+',f'v({node})={val:.10g}',s)
            return s
        def capture(*a):
            z=observe(*a)
            t,raw,blocked,out,vin,vgs,bias,gate,sense,en,active,fuse,ava,stage,fet,ov,tvs,box,current,rect,_,efuse,post=a
            require(10.<vin[0]<12.6 and 7.<box[0]<12.6 and abs(current[0]-z['display_A']-extra_mA*.001)<.001,
                    'display precondition')
            dt=np.diff(t)
            use=dt>1.e-11
            agg=fuse+current
            monitored=(ov if rate else efuse)-post
            channel=np.clip(monitored/ron,0.,limit)
            # Use the active channel only. Feedthrough through Cforward
            # and charging upstream of this channel remain in F1101.
            at_limit=channel>=limit-1.e-6
            runs=np.diff(np.r_[0,at_limit.astype(int),0])
            above=np.where(runs==1)[0]
            below=np.where(runs==-1)[0]
            longest=max((t[b-1]-t[a]for a,b in zip(above,below,strict=True)),default=0.)
            loss=np.maximum((efuse-post)*channel,0.)
            fast=1.87*12.*(1.-accuracy)/(kohm*1.0052)+.015
            rms=lambda x:float(np.sqrt(np.trapezoid(x**2,t)/(t[-1]-t[0])))
            z.update(mode_name=mode,scenario=kind,RDS=qon,efuse_R=ron,loop_R=cable,loop_uH=lead,
               copper=g,prior_rect_V=vf,ceiling=limit,kohm=kohm,accuracy=accuracy,continuous_slew=rate,box_uF=C,tail_us=tail,
               early_1101=current[0],F1101=max(abs(current)),peak_both=max(abs(agg)),rms_both=rms(agg),
               rms_1101=rms(current),room_1101=.89-max(abs(current)),room_both=1.79-max(abs(agg)),
               therm_1101=.74-rms(current),low_rect=min(rect),high_rect=max(rect),low_switch=min(efuse),
               high_switch=max(efuse),low_box=min(box),high_box=max(box),input_slope=max(np.diff(raw)[use]/dt[use])*1e-6,
               high_box_slew=max(np.diff(box)[use]/dt[use])*1e-6,branch_A2s=np.trapezoid(current**2,t),
               final_box=box[-1],first_box=box[0],active_peak=max(channel),
               clipped_us=longest*1.e6,FLT_typ_spare_us=875.-1.e6*longest,
               fast_trip_A=fast,fast_spare_A=fast-max(channel),
               U1101_W=max(loss),U1101_mJ=1.e3*np.trapezoid(loss,t),
               peak_bypass_A=max(current-channel),negative_delta_V=min(efuse-post))
            return z
        for attempt,seed in enumerate(('solved','flat',.05,-.05,.10,-.10,.15,-.15)):
            try:
                r=original(path,v,tag,jump,clamp,adjust=electrical,observe=capture,**kwargs)
                r.update(seed=seed,op_attempts=attempt+1)
                break
            except ValueError as exc:
                if str(exc)not in ('raw precondition','display precondition'):raise
        else:raise ValueError(('no running DC start',path,mode,kind))
        # Peak F1 in the original probe assumed constant display current.
        # Retain only separately reconstructed sums here.
        fields='''mode_name scenario profile seed op_attempts RDS efuse_R loop_R loop_uH copper prior_rect_V ceiling kohm accuracy
          continuous_slew box_uF source rise_us display_A step_us tail_us lead_nH projection raw_min raw_max
          early_1101 F1101 room_1101 peak_F101 F101_800mA peak_both room_both rms_both rms_1101
          therm_1101 F101_RMS branch_A2s source_interval_us low_rect high_rect low_switch high_switch
          low_box high_box first_box final_box input_slope high_box_slew VIN5_min peak_U121
          slew_up slew_down active_peak clipped_us FLT_typ_spare_us fast_trip_A fast_spare_A
          U1101_W U1101_mJ peak_bypass_A negative_delta_V delivery decision'''.split()
        r['delivery']=r['low_box']>=7. and r['high_box']<=36.
        return {k:r[k]for k in fields}
    return apply


def cases(pilot=False):
    for mode in MODES:
        for t,q in (('short','normal'),('full','hot'),('fast','light'),('fast','delay')):
            for rise in ((20.,)if pilot else (20.,200.,500.,1000.,2000.,4000.)):
                for load in ((.70,)if pilot else (.50,.70,.75)):
                    yield mode,t,q,120.,16.,rise,load,.025 if rise<=20. else .125 if rise<=500. else .5,0.
            if not pilot:
                for cap in (1.,22.):
                    yield mode,t,q,cap,16.,20.,.70,.025,0.
                yield mode,t,q,120.,14.,20.,.70,.025,0.
                yield mode,t,q,120.,16.,20.,.70,.005,0.
                yield mode,t,q,120.,16.,20.,.70,.1,2000.


def variations(pilot=False):
    for resistance in (14.3,14.,14.7):
        for mode,accuracy,entry in product(('native','main','both')if not pilot else('native','both'),
                   (.05,.10,.15)if not pilot else(.05,),
                   (('full','hot'),('short','normal'))):
            profile,kind=entry
            for rise,load,cap,step in ((20.,.70,120.,.025),(20.,.75,120.,.005),
                            (500.,.70,120.,.125),(2000.,.70,120.,.5),
                            (20.,.70,470.,.025),(20.,.70,1000.,.025)):
                if pilot and (load!=.70 or cap!=120. or rise!=20.):continue
                args=mode,profile,kind,cap,16.,rise,load,step,0.
                yield args,resistance,accuracy


def starvation(args,resistance,accuracy):
    mode,profile,kind,C,v,rise,amps,step,tail=args
    if kind!='normal':return None
    current=12.*(1.-accuracy)/(resistance*1.0052)
    if current>amps:return None
    return dict(R1104_k=resistance,IC_bound=accuracy,case=profile,mode=mode,
           load=amps,limit=current,DC_spare=current-amps,rise_us=rise,cap=C,
           min_aggregate=amps+1.084e-3,reason='DC demand exceeds switch limit',decision='HOLD')


def run(dest,scratch,pilot=False,alt=False):
    b=next(a for a in get('tvslead',dest,'watch-')if a['candidate']=='candidate')
    old=protected.solve
    out=[]
    blocked=[]
    try:
        trials=variations(pilot)if alt else ((args,12.,.05)for args in cases(pilot))
        for args,resistance,accuracy in trials:
            mode,profile,kind,C,v,rise,amps,step,tail=args
            refusal=starvation(args,resistance,accuracy)
            if refusal:
                blocked.append(refusal)
                continue
            protected.solve=fitter(old,mode,kind,C,tail,resistance,accuracy)
            r=protected.run_case(scratch/str(len(out)),b,4.,profile,v,rise,amps,step)
            print(len(out),resistance,accuracy,mode,kind,rise,amps,*[round(r[k],5)for k in
                  ('raw_min','raw_max','peak_F101','F1101','peak_both','low_box','rms_1101','slew_up')],flush=True)
            out.append(r)
    finally:protected.solve=old
    result='limit' if alt else 'screen'
    if blocked:
        require(alt and not pilot,'unexpected starve')
        write(dest/'watch-starve-HOLD.csv',blocked)
    write((scratch if pilot else dest)/('watch-'+result+'-HOLD.csv'),out)

if __name__=='__main__':run(Path(sys.argv[1]),Path(sys.argv[2]),'pilot'in sys.argv[3:],'limit'in sys.argv[3:])
