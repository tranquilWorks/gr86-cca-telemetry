"""Unfitted second-converter trial. No credit toward any installed limit.

First test the optimistic average DC conversion. Keep the actual switched
display feed, common supply, current-limiting element, remote cable and
all charging current. Switching ripple needs its own budget.
"""
import re
from pathlib import Path
from tempfile import TemporaryDirectory
import numpy as np

import limit_model as lim
from limit_model import m,source,require
import score

def element(volts,eta,current,rdrop,cin,choke,rdc,iq):
    # Optimistic averaged regulator downstream of U1101. A drooping
    # characteristic and static current ceiling feed a separate 22 uF
    # output through a current probe. Reflect full delivered power at
    # its input in each step. No regenerative current credit.
    return f"""
Rdr dpost dbridge {rdc}
Ldr dbridge dbuck {choke}u
Rdin dbuck din_cap 0.01
Cdin din_cap 0 {cin}u
Bdeliver 0 dsend I={{clip((min({volts},v(dbuck)-.40)-v(dsend))/{rdrop},0.,{current})}}
Vdrain dsend dout 0
Rdec dout dout_cap .01
Cdec dout_cap 0 22u
Bwork dbuck 0 I={{{iq}*clip(v(dbuck)/6,0,1)+max(0.,v(dout)*i(vdrain))/({eta}*max(v(dbuck),4.))}}
.nodeset v(dbuck)=10.8 v(dbridge)=10.8 v(dsend)={volts} v(dout)={volts} v(dout_cap)={volts}
"""

def observe(spec,volts=7.8,eta=.85,current=1.,rdrop=.06,cin=2.2,choke=.01,rdc=.04,iq=.001,lag=0.,main=0.,pair=0.,ind=.005,cp=300.,imp=.18,pre=0.):
    measures={}
    dc={}
    extra=[0.]
    base_feed=[0.]
    def install(*args,adjust,observe,**kwargs):
        folder=args[0]
        def adjust2(s):
            native=s=adjust(s)
            def edit(needle,sub):
                nonlocal s
                require(s.count(needle)==1,needle)
                s=s.replace(needle,sub)
            if main>0.:
                net=lim.network("PROTECTED_12V","main_load","zp",main,imp,lag,ind,cp,.001,pre)
                edit('C103 PROTECTED_12V 0',net+'C103 main_load 0')
                edit('R109 PROTECTED_12V BUCK_FEED','R109 main_load BUCK_FEED')
            if pair:
                net=lim.network("dnew","defuse","za",pair,imp,lag,ind,cp,.001,pre)
                edit('Rdpass drect defuse ', net+'Rdpass drect dnew ')
            edit('Rcable2 dpost wire_out ',element(volts,eta,current,rdrop,cin,choke,rdc,iq)+'Rcable2 dout wire_out ')
            s=re.sub(r'v\(display_box\)=[0-9.]+',f'v(display_box)={volts-.2}',s)
            s=re.sub(r'v\(dpost\)=[0-9.]+','v(dpost)=10.8',s)
            seed=re.sub('^Bzplim .*',f'Rzptrial zpp main_load {imp}',s,flags=re.M)
            seed=re.sub('^Bzpa .*','',seed,flags=re.M)
            seed=re.sub('^Bzalim .*',f'Rzatrial zap defuse {imp}',seed,flags=re.M)
            seed=re.sub('^Bzaa .*','',seed,flags=re.M)
            # The auxiliary CPL can have a second, unpowered operating
            # point. Use the unmodified running inlet to initialize the
            # estimate if necessary. Re-solve DC on the complete circuit
            # before transients and verify actual voltages and currents.
            try:
                base=lim.setup(seed)
                restart=0
            except ValueError as exc:
                if str(exc) not in ('raw precondition','display precondition'):
                    raise
                start=lim.setup(native)
                start.update(dsend=volts-rdrop*spec[6],dout=volts-rdrop*spec[6],
                             dout_cap=volts-rdrop*spec[6],dbuck=start['dpost']-.025,
                             din_cap=start['dpost']-.025,dbridge=start['dpost']-.025,
                             display_box=volts-(rdrop+.2)*spec[6])
                base=lim.setup(lim.powered(seed,start))
                restart=1
            measures['alternate_seed']=restart
            base_feed[0]=base.get('dnew',0.)/12000.
            dc.update({4:base['vin5'],17:base['display_box'],21:base['defuse'],22:base['dpost']})
            nominal=base['dout']*spec[6]/(eta*base['dbuck'])+iq
            offset=nominal+base.get('dnew',0.)/12000.
            # The original fixture compares an output load with a fuse
            # current. Supply the calculated current correction to that
            # check, then verify power and both currents independently.
            if abs(spec[6]+extra[0]-offset)>1e-7:
                raise lim.Preload(offset-spec[6])
            # In the presence of the CPL, even the limiter's final DC
            # solution can fall onto the unpowered branch. Sweep only
            # the initial *guess* on the 12 V feed and confirm that the
            # actual loaded solution still agrees with the linear seed.
            for attempt,offset in enumerate((0.,.01,-.01,.025,-.025,.05,-.05,.10,-.10,.15,-.15)):
                guess={k:v+(offset if 9.<v<12.6 else 0.) for k,v in base.items()}
                proposed=lim.powered(s,guess)
                try:
                    solved=lim.setup(proposed)
                except ValueError as exc:
                    if str(exc) not in ('raw precondition','display precondition'):
                        raise
                    continue
                require(max(abs(solved[k]-base[k]) for k in ('vin5','display_box','defuse','dpost'))<.001,'DC branch')
                s=proposed
                measures.update(dc_tries=attempt+1,guess_V=offset)
                break
            else:
                raise ValueError('no active preflight')
            edit('\nquit\n','\nwrdata delivery.txt v(dbuck) v(dout) i(vdrain) i(ldr) v(din_cap) v(dout_cap)\nquit\n')
            if main:
                sense='v(zpin) v(main_load) i(vzpprobe)'
                if pair:sense+=' v(zain) v(defuse) i(vzaprobe)'
                edit('\nquit\n','\nwrdata switch.txt '+sense+'\nquit\n')
            return s
        def grab(*a):
            q=observe(*a)
            t=a[0]
            t2,db,do,amp,draw,cap,local=np.loadtxt(folder/'delivery.txt',skiprows=1).T
            require(np.array_equal(t,t2) and np.max(np.diff(t))<spec[-1]*1.001e-6,'step')
            require(min(db)>6. and min(do)>0. and min(a[17])>6.,'outside model')
            dc_delta=max(abs(a[k][0]-b)for k,b in dc.items())
            require(dc_delta<1e-3 and abs(amp[0]-spec[6])<2e-5 and abs(draw[0]-spec[6]-extra[0]+base_feed[0])<2e-5,'DC')
            # KCL for independent input and output capacitors including the
            # full remote draw and both partial time endpoints.
            def total(y):
                return 1.e6*float(np.trapezoid(y,t))
            loss=total(do*amp)*(1./eta-1.)+iq*total(db)
            data=total(draw-iq-do*amp/(eta*db))-cin*(cap[-1]-cap[0])
            remote=total(amp-spec[6])-spec[7]*(a[17][-1]-a[17][0])-22.*(local[-1]-local[0])
            err=max(abs(data),abs(remote))
            require(np.max(amp)<current+1.e-5 and np.min(amp)>-1.e-5,'output load')
            require(err<.005,'charge budget')
            measures.update(input_low_V=min(db),input_high_V=max(db),local_low_V=min(do),local_high_V=max(do),
                startup_output_A=amp[0],startup_input_A=draw[0],peak_A=max(amp),
                headroom_V=min(db)-.4-volts,step_error_mV=dc_delta*1000.,charge_uC=err,
                regulator_loss_W=loss/(1e6*t[-1]),Rdc_loss_W=rdc*total(draw**2)/(1e6*t[-1]))
            if main:
                fields=np.loadtxt(folder/'switch.txt',skiprows=1).T
                require(np.array_equal(t,fields[0]),'switch samples')
                for j,channel in enumerate(['main','display'] if pair else ['main']):
                    hi,lo,curr=fields[1+3*j:4+3*j]
                    loss=(hi-lo)*curr
                    require(min(loss)>-1.e-5,'reverse power')
                    measures.update({channel+'_peak_A':float(max(curr)),channel+'_hi_V':float(max(hi)),
                        channel+'_lo_V':float(min(hi)),channel+'_max_W':float(max(loss)),
                        channel+'_energy_mJ':total(loss)/1000.})
            return q
        return m.orig(*args,adjust=adjust2,observe=grab,**kwargs)
    old,previous=source.display.fitter,source.protected.solve
    try:
        source.display.fitter=lambda *a:old(*a,extra_mA=1000.*extra[0])
        with TemporaryDirectory() as tmp:
            for _ in range(4):
                try:
                    r=source.test(install,Path(tmp),m.lead,spec)
                    break
                except lim.Preload as correction:
                    extra[0]=float(correction.args[0])
            else:raise ValueError('inconsistent regulated starting point')
    finally:
        source.display.fitter=old
        source.protected.solve=previous
    return {**r,**measures}
