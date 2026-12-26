"""Current, power, hot inlet and emergency tests. Units V, A, uF, ms by default."""
from math import sqrt, log, exp
from itertools import product
from channels import BANK,LO,HI,MID0,MID1,PEAK_MID
import switch as sw

# GND, I(SET), I(LIM), reference+TMUX load and independent board allowance.
STEADY=.085+.007+.000102+.085/400.+.00475+.00040
# Fastest SS bound at maximum output, real C and up to 10mA reference start.
PRECHARGE=46.8*PEAK_MID/1.75*.001+.010+.00040
SENSOR=.085*5.10/(.8*4.65)
WARNING=6.732109980


def trajectories(start,probe):
    """Local charge and collapse bounds under complete buck response loss."""
    stages=[('precharge low',.00040),('service low',.003),('service max',STEADY),
            ('LT start',start),('Cmid fast SS',PRECHARGE)]
    assert abs(probe[0]['mid_peak_mA']-start*1e3)<1.e-9
    return stages


def precharge(launch):
    assert launch[0]['LDO']=='LT3042'
    estimated=launch[0]['mid_peak_mA']*1e-3
    for c,fall,loadref in product((10,20,46.8,62.4),(10,15,20,25,50,75,100),(10,20)):
        i=.001*(PEAK_MID*c/1.75+.4+loadref)
        excursion=estimated*(fall/c+.03)
        remain=MID0-excursion
        for ref in (2.50,5.,8.):
            # 1ms auxiliary allowance before supervised release, start from
            # the 12 ms earliest true SENSE acquisition without VDD ramp credit.
            t=4.75+ref+1.
            yield dict(Cmid_uF=c,lag_us=fall,refstart_mA=loadref,
                max_SS_mA=1000*i,spare300_mA=1000*(.3-i),
                ref_ms=ref,precharge_ms=t,spare12_ms=12.-t,drop_V=excursion,
                remaining_V=remain,reg_min_mV=(remain-(HI+.350))*1000,
                ref_min_mV=(remain-5.10-.5)*1000,
                zero_response_time_to_5V6_us=c*((MID0-5.60)/estimated-.03),
                stored_mJ=.0005*c*PEAK_MID**2)


def heat(start,path="5168"):
    # Theta numbers are package proxies. Treat buck loss as in the die,
    # no credit for loss allocation to neighboring copper and magnetics.
    small=path=="5165"
    theta_b=47.7 if small else 38.9
    r_L=(.864 if small else .384)*(1+.00393*105)
    for v,case,neighbor in product((6.25,MID1,PEAK_MID),('run','start','sustained short'),(0,15,30)):
        current=STEADY if case=='run' else start
        # Collapse and hold are separate from a finite, transient startup.
        i=.085 if case=='run' else (125*1.15/((1150 if small else 750)*(1-.0125)))
        out=LO if case=='run' else 0.
        for dev,watts,theta in (
            ('LT3042 + all support',current*v-i*out,34.),
            ('LM'+path+' 70%',current*v*(1/.7-1)+.00088*16.,theta_b),
            ('LM'+path+' 85%',current*v*(1/.85-1)+.00088*16.,theta_b),
            ('Schottky + RMS .300',.56*(current*v/(.70*8.8)+.00088)+.045*.300**2,90.),
            ('L 0.30 Arms copper',r_L*.300**2,100.)):
            t=60+neighbor+watts*theta
            yield dict(part=dev,intermediate_V=v,case=case,added_K=neighbor,
                theta_assumed_K_W=theta,loss_W=watts,screen_C=t,spare125_K=125.-t,
                needed_theta_for125=(65-neighbor)/watts,at10ms_mJ=watts*10,
                demand_no_coreloss_A=current)


def line(rows,foil,loads,full):
    """Retain historical DC load snapshots. Local converter takes power behind
    a separate series drop instead of treating it as lossless. Ripple has both
    independent and perfectly aligned stresses.
    """
    p={k:max(float(r['self_mOhm']) for r in foil if r['port']==k)*.001
       for k in {d['port'] for d in foil}}
    stock=[d for d in rows if d['method']=='full burden']
    assert len(stock)==432
    assert all(abs(float(x['external_A'])-(.027+.055+.658*3.46/(.8*4.55)+SENSOR))<1e-8 for x in loads)
    panels=[('256',0.,0.,0.,0.,0.,0.)]
    for label,credit in (('credit',SENSOR),('hold original too',0.)):
        for neweta,vd,more,rho in product((.70,.85),(.79,1.15),(.0,.02,.05),(0.,1.)):
            if more==0 and rho:continue
            panels.append((label,credit,STEADY*MID1/neweta,sw.IQ,vd,more,rho))
    for label,credit,watts,iq,vd,ac,rho in panels:
        out=[]
        for d in stock:
            g,v,drop,load,duty,eta,reserve,static,r0=[float(d[k]) for k in
                ('stress','F1_V','drop_V','load_A','peak_duty','eta','extra_power_W','total_aux_A','ripple_RMS_A')]
            common=.100+g*p['F101.1']
            series=.12+.24+.050+.035+g*sum(p[k] for k in ('D101.2','Q101.2','R109.1','R110.1','U121.21'))
            total=common+series
            before=v-.005-drop-common
            pw=(load-credit)*5.1/eta+reserve
            def amps(bus):
                return static+iq+pw/bus+watts/(bus-vd)
            dc=static
            for _ in range(18):
                dc=amps(before-total*dc)
            local=before-total*dc
            assert abs(amps(local)-dc)<1e-12
            if full:
                # Bracket the high-voltage solution independently.
                a,b=6.,before
                for _ in range(48):
                    z=(a+b)/2
                    if z+total*amps(z)>before:b=z
                    else:a=z
                assert abs(local-.5*(a+b))<1e-9
            floor=v-.005-drop-1.8*common-.80*series
            r2=r0*r0+ac*ac+2*rho*r0*ac
            rms=sqrt((dc*dc+r2)*(1-duty)+.8**2*duty)
            available=sqrt((.60**2-.8**2*duty)/(1-duty)-dc*dc) if .60**2>=.8**2*duty+dc*dc*(1-duty) else 0.
            i_cap=sqrt((.60**2-.8**2*duty)/(1-duty)-r2)
            # Invert constant-power sum using the larger quadratic root.
            k=i_cap-static-iq
            b=(pw+watts)/k+vd
            bus=(b+sqrt(b*b-4*vd*pw/k))/2
            assert abs(amps(bus)-i_cap)<1e-10
            need=max(10+1.8*common+.80*series,bus+common+i_cap*total)+.005+drop
            if label=='256':
                for key,val in zip(('equilibrium_VIN_V','equilibrium_DC_A','equilibrium_rms_A','peak_loaded_VIN_V'),
                                   (local,dc,rms,floor)):
                    assert abs(float(d[key])-val)<1e-7
            # Pulse spare at terminal equivalent; do not add branch DC twice.
            peakroom=.8-(static+pw/floor)
            bus_lim=before-total*i_cap
            newroom=(bus_lim-vd)*(k-pw/bus_lim)
            demand=STEADY*MID1
            if newroom>0:
                assert abs(static+iq+pw/bus_lim+demand/(demand/newroom)/(bus_lim-vd)-i_cap)<1e-10
            out.append((v,drop,load,rms,local,floor,dc,peakroom,need,available-r0,newroom))
        for v0,drop0,group in product((12.,12.5,16.),(.72,1.15),('fitted','extra','pressure')):
            a=[s for s in out if s[0]==v0 and s[1]==drop0 and
                (s[2]<.870 if group=='fitted' else s[2]>.90 if group=='pressure' else .87<s[2]<.90)]
            assert len(a)==16
            yield dict(screen=label,credit_mA=credit*1000,add_W=watts,eff=round(STEADY*MID1/watts,2) if watts else '',
                add_diode_V=vd,add_AC_mA=ac*1000,rho=rho,
                F1_V=v0,drop_D101_V=drop0,group=group,cases=len(a),
                RMS_spare_mA=1000*(.60-max(s[3] for s in a)),over600=sum(s[3]>.60 for s in a),
                aligned_ACroom_mA=1000*min(s[9] for s in a),DC_A=max(s[6] for s in a),
                DC_bus_min_V=min(s[4] for s in a),at800_V=min(s[5] for s in a),
                branch_RAW_room_mA=1000*min(s[7] for s in a),required_F1_V=max(s[8] for s in a),
                additional_power_W=min(s[10] for s in a) if watts else '',
                required_efficiency=(STEADY*MID1/min(s[10] for s in a) if min(s[10] for s in a)>0 else 'none') if watts else '',
                all_432_fails=sum(s[3]>.6 for s in out))


def coincidence(stages,limits):
    # Hold branch DC and stress headroom while the LDO demands current.
    # Include all upstream losses in the equivalent continuous input. The
    # independent point envelope checks primary switch + residual DC demand.
    # These are different pressures on F101, not simultaneous extra currents.
    for load,current in stages[2:]:
        for eta,v,vd,credit,supply in product((.70,.85),(10.,10.6887986,12.,16.),(.79,1.15),
                    (0.,SENSOR),(.871181,.930)):
            bus=v-vd
            steady=(supply-credit)*5.10/(.8*v)+.2/v+.017234
            draw=MID1*current/(eta*bus)+sw.IQ
            # Nearest *lower* tested bus for duty, but take maximum pulse
            # across all service VIN to avoid a trend assumption on peak.
            p=[q for q in limits if q['circuit']=='primary' and q['load']==load and 8.8<=q['VIN']<=16]
            peak=max(q['peak_A'] for q in p)+sw.IQ
            micro=max(q['primary_micro_max_mA'] for q in p)*.001
            yield dict(load=load,mid_mA=1000*current,eff=eta,bus_V=v,drop_V=vd,bank_A=supply,
                       credit_mA=1000*credit,original_A=steady,branch_dc_A=draw,
                       unsmoothed_A=peak,one_us_A=micro,
                       DC_spare_mA=1000*(.8-steady-draw),
                       switch_spare_mA=1000*(.8-steady-peak),
                       micro_spare_mA=1000*(.8-steady-micro),
                       allowable_extra_input_mA=1000*(.8-steady-max(draw,peak,micro)))


def surge(rows):
    assert len(rows)==372
    for key in ('protected_peak','peak_U121','raw_max'):
        p=max(rows,key=lambda d:float(d[key]))
        high=float(p[key])
        for item,volt in (('100V bypass and diode',100),('50 percent control',50),
                          ('LM5165 operating',65),('LM5165 absolute',68),
                          ('LM5168 operating',115),('LM5168 absolute',120)):
            yield dict(key=key,part=item,total=len(rows),over=sum(float(x[key])>volt for x in rows),
                 deepest_V=high,ceiling_V=volt,spare_V=volt-high,source_V=p['source'],
                 profile=p['profile'],decision=p['decision'])


def input_bank(rows):
    q=[x for x in rows if x['ref']=='Q101' and x['study']=='fitted']
    assert len(q)==108
    for v,nom in product((10.,12.,16.,24.),(0,1.,2.,4.,8.)):
        p=max((x for x in q if float(x['Vin_V'])==v),key=lambda x:float(x['capacitive_A']),default=None)
        if not p:continue
        c,t,old=[float(p[k]) for k in ('actual_uF','slew_ms','capacitive_A')]
        assert abs(c*v/t/1e3-old)<1e-7
        add=1.56*nom
        pulse=add*v/t/1e3
        yield dict(input_V=v,add_nom_uF=nom,add_high_uF=add,ramp_ms=t,old_A=old,
                plus_A=pulse,remaining_mA=(.8-old-pulse)*1000,energy_mJ=add*v*v*.0005,
                pulse_025_A=add*.250,stored_reverse_charge_uC=add*v)


def coupling(bodies,stages,scan=sw.scan):
    p=[r for r in bodies if r['selected']=='True']
    assert len(p)==240
    a=min(float(d['spare_late_mV']) for d in p)
    b=min(float(d['spare_early_mV']) for d in p)
    assert 1.88<a<1.91 and .60<b<.63
    for label,load in stages[2:]:
        for vin,ncap in product((8.8,10.,12.,16.,45.2317718),(1.,4.,8.)):
            # Integrate switch-minus-mean charge over actually high time.
            # At light CCM (i0 below DC) the positive lobe is a suffix only.
            cap=.35*ncap
            vals=[]
            for d in scan(vin,load):
                assert d and d['mode']=='CCM'
                t=d['on_ns']*.001
                off=1/d['MHz']-t
                u,v,mid=d['low_A'],d['high_A'],d['icap_A']
                pos=t*((u+v)/2-mid) if u>=mid else .5*t*(v-mid)**2/(v-u)
                assert pos+1e-14>=mid*off
                prof=(pos/cap+.030*v)*1000
                packet=(mid/(d['MHz']*cap)+.030*v)*1000
                vals.append((prof,packet,mid))
            w=max(x[0] for x in vals)
            pk=max(x[1] for x in vals)
            yield dict(stage=label,bus_V=vin,nom_uF=ncap,effective_uF=cap,ESR_ohm=.030,
                 lead_remaining_mV=b,lag_remaining_mV=a,COT_pp_mV=w,
                 single_pulse_mV=pk,allowed_lead_pct=100*b/w,allowed_lag_pct=100*a/w,
                 allowed_unsupplied_pct=100*b/pk,DC_8mV_R_mOhm=8/(sw.IQ+MID1*load/(.70*vin)))


def falling(rows,stages):
    def pair(x):
        return next((float(q['time_after_source_edge_us']) for p,q in zip(x,x[1:])
            if float(p['VIN5_V'])>=WARNING>float(q['VIN5_V'])),None)
    for n in sorted({x['row'] for x in rows},key=int):
        p=[x for x in rows if x['row']==n]
        marker=pair(p)
        assert marker
        t=float(p[-1]['time_after_source_edge_us'])-marker
        for label,i in stages[2:4]:
            for c in (10.,15.,20.,46.8):
                # Stresses disconnect LM5168 at marker, or earlier, without
                # reverse current via SW. Cmid isolated only by the rectifier
                # in front of the input. Real loss must include input recharge.
                need=5.60
                reserve=c*((MID0-need)/i-.03)
                # 8.8 V is a screened line floor, not an AEC UVLO threshold.
                # Assume a .79-V series loss for this earlier challenge.
                early=(8.80+.79-WARNING)/.25
                yield dict(row=n,group=p[0]['group'],stage=label,drain_mA=i*1000,Cmid_uF=c,
                    marker_us=marker,captured_us=t,isolated_us=reserve,
                    spare_to_SD_us=reserve-2.20,spare_to_full_capture_us=reserve-t,
                    early_to_marker_us=early,spare_early_SD_us=reserve-early-2.2,
                    spare_to_100us_us=reserve-100.,spare_for20_us=reserve-20.)


def command():
    # Commands for the FIRST stage only. Both EN inputs are assumed high
    # impedance. Check the logic at the physical pins on either edge.
    for path,on,off in [('5165',1.262,1.109),('5168',1.55,1.35)]:
        for rail in (1.70,3.,3.11605):
            yield dict(chip=path,trigger=rail,lowest_high_margin_mV=(rail-.030-on)*1000,
                processor_orphan_mV=(1.7-off)*1000,
                input_low_margin_mV=(off-.33)*1000,
                low_3V3_shutdown_marker=.30,additional_start_latch='none',partial_supply='scope')


def r128(raw):
    # Fitted load assumptions are kept verbatim where no sensor credit is
    # supportable. Only the explicitly recomposed "simultaneous load" and
    # its documented leakage pressure can earn the delta.
    for row in raw:
        at=float(row['total_A'])
        for credit in (0.,SENSOR):
            qualified=(not credit or row['bound']=='simultaneous load')
            new=at-credit
            yield dict(slot=row['population'],limit=row['bound'],old_A=at,full_credit_mA=1000*credit,
                credit_reconstructible=qualified,post_A=new,raw_spare_mA=1000*(.93-new),
                at_accepted_input_mW=1000*new*5.1,
                exact_new_via_mA=1000*max(0,(.93-new)),
                gate='new raw capture')


def reverse(stages):
    # Upper direction into the branch before the added Schottky gives 0.25 V/us
    # times C. Independently bound charge sharing on the AFTER-diode capacitor
    # if SW backfeeds the buck Vin plane after an abrupt disconnection.
    for cmid,cin,v0,knee in product((15.,20.,46.8),(1.4,6.24),(6.60,7.65),(.0,.3,.7)):
        vin=cmid*(v0-knee)/(cmid+cin)
        assert abs(cmid*(v0-vin-knee)-cin*vin)<1e-10
        yield dict(Vmid=v0,Cmid_uF=cmid,Cin_uF=cin,body_drop_V=knee,
            isolated_Vin_V=vin,charge_into_input_uC=cin*vin,mid_after_V=vin+knee,
            SW_spare_03_V=.3-knee,total_return_drain_to_03_uC=cmid*(v0-.3),
            SW_diode='pressure',fast_reapply_A=cin*.250,
            rail_hold_us=cmid*(v0-5.60)/stages[3][1])


def highline():
    # The downstream terminal can be charged even while the upstream side
    # disappears. Include EN still active from a 3V3 hold-up.
    for vin in (0.,.30,2.5,5.,6.73210998,8.80,45.2317718,65.,115.):
        for cmid in (15.,20.,46.8):
            for iset in (0.,.10,1.):
                # Current in mA, C in uF. The FB divider is deliberate.
                rmax=(40.7+10.)*1.0125
                count=cmid*rmax*log((7.65+iset*rmax)/(.3+iset*rmax))
                dt=cmid*rmax*log((7.65+iset*rmax)/(5.60+iset*rmax))
                yield dict(VIN=vin,Cmid_uF=cmid,other_drain_mA=iset,
                    min65_operating_V=vin-3.,max65_operating_V=65.-vin,
                    min68_operating_V=vin-6.,max68_operating_V=115.-vin,
                    passive_drain_to_03_ms=count,passive_drain_to_reg_limit_ms=dt,
                    hold_in_4p2ms=count>4.20,charge_when_3V3_off_uC=7.65*cmid)


def interruption(raw,loads,small):
    """Use signed times from the unmodified 256 ingress, without reusing its rail credit."""
    groups={}
    for r in raw:
        groups.setdefault(int(r['row']),[]).append((float(r['time_after_source_edge_us']),
                                                    float(r['VIN5_V'])))
    assert len(groups)==6
    for num,p in sorted(groups.items()):
        def before(v):
            # Bound the first sampled falling bracket across the whole
            # record, not just the final transition after a recross.
            return next((a,b) for (a,u),(b,w) in zip(p,p[1:]) if u>=v>w)
        t0,tw=before(WARNING)
        for (label,d),vd,(key,limit),cap in product(loads[2:4],(.79,1.15),
                (('screen',8.8),('extended',8.),('100pct',0.)),
                ((15.,46.8) if small else (20.,46.8))):
            # Extrapolation at 100% duty, hot resistance and no ripple.
            # It cannot establish the actual achievable duty or the
            # voltage on the isolated diode cathode during a dip.
            ohms=(4.+.864*1.41265) if small else (3.82+.384*1.41265)
            cut=limit or max(3. if small else 6.,MID0+d*ohms)
            a,b=before(vd+cut)
            period=(tw-a)+2.20
            lag=cap*((MID0-5.6)/d-.030)
            assert lag>0
            yield dict(path='5165' if small else '5168',case=num,start=label,mid_mA=d*1000,
               condition=key,Vlimit=cut,diode_V=vd,Cmid_uF=cap,t_early_us=a,t_late_us=b,
               marker_begin_us=t0,marker_end_us=tw,span_to_marker_us=tw-a,
               energy_only_us=lag,spare_for_SD_us=lag-period,
               spare_to_last_us=lag-(p[-1][0]-a),needed_C_uF=d*period/(MID0-5.60-.030*d),
               discharge_not_controlled='HOLD')
