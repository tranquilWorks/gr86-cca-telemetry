"""Counterfactual source accounting under the 256 fuse and timing envelope."""
from itertools import product
from math import sqrt, exp, log
from devices import C, LOAD, HIGH, LOW


def line(rows,foil,load_rows,full):
    # Directly reproduce the 432 full-burden equilibria before modifying
    # the *load*. Preserve regulator losses, added power and fixture current.
    p={k:max(float(r['self_mOhm']) for r in foil if r['port']==k)*.001
       for k in {d['port'] for d in foil}}
    stock=[d for d in rows if d['method']=='full burden']
    assert len(stock)==432
    sensor=.085*5.10/(.80*4.65)
    external=.027+.055+.658*3.46/(.80*4.55)+sensor
    assert all(abs(float(x['external_A'])-external)<1e-8 for x in load_rows)
    # 0.50mA is an engineering allowance on the new buck and on linear,
    # with an additional 0.2mA X reserve for a precision reference.
    # The two efficiencies are tested independently. No credit for
    # removing local losses from light-load, sense or gate overheads.
    choices=[('256 baseline',0,0,0)]
    for label,credit in (('pooled',sensor),('no credit',0)):
        for eta in (.70,.85):
            choices.append((f'buck {int(100*eta)} {label}',credit,LOAD*HIGH/eta,.0005))
        choices.append((f'linear {label}',credit-.0002,0,.0005+LOAD))
    result=[]
    for name,credit,p_add,a_add in choices:
        samples=[]
        for d in stock:
            f=lambda k:float(d[k])
            g,vin,drop,load,duty=(f(k) for k in ('stress','F1_V','drop_V','load_A','peak_duty'))
            common=.100+g*p['F101.1']
            series=.12+.24+.050+.035+g*sum(p[k] for k in ('D101.2','Q101.2','R109.1','R110.1','U121.21'))
            total=common+series
            before=vin-.005-drop-common
            pw=(load-credit)*5.1/f('eta')+f('extra_power_W')
            static=f('total_aux_A')
            added=static+a_add
            z=before-added*total
            local=.5*(z+sqrt(z*z-4*total*(pw+p_add)))
            dc=added+(pw+p_add)/local
            assert abs(before-total*dc-local)<1e-10
            if full:
                # Independent positive-root fixed point check in current.
                y=added
                for _ in range(32):
                    y=added+(pw+p_add)/(before-total*y)
                assert abs(y-dc)<1e-10
            floor=vin-.005-drop-1.8*common-.80*series
            rms=sqrt((dc**2+f('ripple_RMS_A')**2)*(1-duty)+.80**2*duty)
            i_cap=sqrt((.60**2-.8**2*duty)/(1-duty)-f('ripple_RMS_A')**2)
            local_req=(pw+p_add)/(i_cap-added)
            need=max(10+1.8*common+.80*series,local_req+common+i_cap*total)+.005+drop
            if name=='256 baseline':
                for k,v in zip(('equilibrium_VIN_V','equilibrium_DC_A','equilibrium_rms_A','peak_loaded_VIN_V'),
                               (local,dc,rms,floor)):
                    assert abs(f(k)-v)<1e-7
            # Room for the *total* alternate branch at the contractual
            # F101 ceiling, with the other branch held at rated-floor DC.
            spare=.8-(static+pw/floor)
            samples.append((vin,drop,load,rms,local,floor,dc,spare,need))
        for v0,h0,group in product((12,12.5,16),(.72,1.15),('fitted','extra','pressure')):
            a=[s for s in samples if s[0]==v0 and s[1]==h0 and
               (s[2]<.870 if group=='fitted' else s[2]>.90 if group=='pressure' else .87<s[2]<.90)]
            assert len(a)==16
            result.append(dict(path=name,F1_V=v0,D101_V=h0,group=group,
                credited_5V_mA=credit*1e3,added_W=p_add,added_mA=a_add*1e3,
                combinations=len(a),over_rms=sum(s[3]>.600 for s in a),
                under10=sum(s[5]<10 for s in a),
                rms_max_A=max(s[3] for s in a),rms_spare_mA=1000*(.6-max(s[3] for s in a)),
                DC_max_A=max(s[6] for s in a),DC_bus_min_V=min(s[4] for s in a),
                bus_at_800mA_V=min(s[5] for s in a),branch_plus_ripple_mA=min(s[7] for s in a)*1000,
                F1_needed_V=max(s[8] for s in a),all_432_rms_excess=sum(s[3]>.6 for s in samples)))
    return result


def surge(rows):
    assert len(rows)==372
    for key in ('peak_U121','protected_peak','raw_max'):
        for voltage in (40,45,65,68):
            q=max(rows,key=lambda d:float(d[key]))
            top=float(q[key])
            yield dict(node=key,ceiling_V=voltage,exceeded=sum(float(r[key])>voltage for r in rows),
                points=len(rows),peak_V=top,spare_V=voltage-top,source_V=q['source'],
                profile=q['profile'],classification=q['decision'])


def additions(rows):
    start=[d for d in rows if d['ref']=='Q101' and d['study']=='fitted']
    assert len(start)==108
    for v,nom in product((10,12,16,24),(0,1.1,2.3,4.8,10.1)):
        group=[d for d in start if float(d['Vin_V'])==v]
        if not group:continue
        worst=max(group,key=lambda d:float(d['capacitive_A']))
        given=float(worst['capacitive_A'])
        t=float(worst['slew_ms'])
        c=float(worst['actual_uF'])
        assert abs(c*v/t/1000-given)<1e-7
        # New MLCC upper sensitivity. Preserve both original input banks
        # because C1402/8 no longer share the 5V_VIN capacitor branch.
        new=1.56*nom
        add=new*v/t/1000
        yield dict(Vin_V=v,additional_nom_uF=nom,additional_high_uF=new,
            fitted_high_uF=c,assumed_ms=t,original_A=given,revised_A=given+add,
            room_before_load_mA=(.800-given-add)*1000,
            add_mJ=.0005*new*v*v,added_at_025Vus_A=new*.25,
            installed_slew_V_per_ms=v/t)


def filter_rows(rows):
    # Additional ripple headroom is an input-equivalent error, not the
    # available terminal ripple. Compute conditional maximum coupling.
    picked=[d for d in rows if d['selected']=='True']
    assert len(picked)==240
    a=min(float(d['spare_late_mV']) for d in picked)
    b=min(float(d['spare_early_mV']) for d in picked)
    assert 1.88<a<1.91 and .60<b<.63
    for v,nom,esr in product((8,10,12,16),(1,2.2,4.7,10),(0,.03)):
        duty=5/v
        c=.35*nom
        # TI COT equation 17, 230 kHz estimate. PFM worst charge per ON
        # stroke with no interconnect replenishment, not a waveform bound.
        cot=LOAD*(esr+duty*(1-duty)/(.230*c))
        pfm=.264*esr+.5*264*.264**2/(v-5)/c
        yield dict(bus_V=v,Cin_nom_uF=nom,Cin_eff_uF=c,ESR_ohm=esr,
            lead_remaining_mV=b,lag_remaining_mV=a,COT_pp_mV=cot*1000,
            pfm_charge_equiv_mV=pfm*1000,lead_share_COT_percent=b/(10*cot),
            lead_share_PFM_percent=b/(10*pfm),
            DC_8mV_R_mOhm=8/(LOAD*HIGH/(.70*v)+.00050))


def falling(rows):
    # Times on the *unchanged* bus. First downcross bracket (no credit
    # for unrecorded propagation). No extrapolation beyond capture.
    def bracket(key,q):
        return next(((float(x['time_after_source_edge_us']),float(y['time_after_source_edge_us']))
                    for x,y in zip(q,q[1:]) if float(x['VIN5_V'])>=key>float(y['VIN5_V'])),None)
    for n in sorted({d['row'] for d in rows},key=int):
        q=[d for d in rows if d['row']==n]
        marker=bracket(6.732109980,q)
        assert marker
        for h,path in ((2,'listed HS'),(4,'double HS'),(6,'triple HS')):
            needed=HIGH+LOAD*(h+.864*(1+.00393*100)+.23)
            edge=bracket(needed,q)
            yield dict(case=n,group=q[0]['group'],scenario=path,warning_V=6.732109980,
                warning_earliest_us=marker[0],warning_latest_us=marker[1],
                required_bus_V=needed,at8_spare_V=8-needed,
                us_at_025Vus=(6.732109980-needed)/.25,min_model_trace_V=min(float(d['VIN5_V']) for d in q),
                bounded_interval_us=(edge[0] if edge else float(q[-1]['time_after_source_edge_us']))-marker[1],
                below_in_trace=bool(edge))


def heat():
    for v,load,tag,theta in product((8,10,12,14,16,24,38.9),(.085,.150),
                                    ('DGN','DDA','COT70','COT85'),(0,15)):
        if tag=='DGN' or tag=='DDA':
            # Test full output drop and a .50mA input loss assumption.
            loss=load*(v-LOW)+v*.0005
            r=63.9 if tag=='DGN' else 45.4
            peak_energy=.5*C*(2*v*HIGH-HIGH**2)
        else:
            eta=.70 if tag=='COT70' else .85
            # Apply all loss to IC, even inductor loss, for this proxy.
            loss=load*HIGH*(1/eta-1)+v*.0005
            r=47.7
            peak_energy=.5*C*HIGH**2*(1/eta-1)
        t=60+theta+r*loss
        yield dict(case=tag,Vin_V=v,load_A=load,neighbor_K=theta,proxy_theta_K_W=r,
            total_loss_W=loss,charging_only_mJ=peak_energy*1e3,at_60_C=t,
            spare_to125_K=125-t,allowed_K_W=(125-60-theta)/loss)


def shutdown():
    # Reduced exponential, initially loaded at 5.15V. Positive leakage
    # back into the dump dominates. No credit for additional DC loads.
    v0=5.15
    for r,u,t in product((20.,22.5,30.),(0,100,500,2000),(0.,8.,10.,11.,12.)):
        final=u*1e-6*r
        need=r*C*log((v0-final)/(.350-final))
        res=final+(v0-final)*exp(-t*.001/(r*C))
        yield dict(dump_ohm=r,inflow_uA=u,strong_ms=t,remaining_V=res,
             to350_mV=(.350-res)*1e3,need_ms=need*1e3,initial_W=v0*v0/r,
             initial_A=v0/r,stored_mJ=.5*C*v0*v0*1e3,overlap_150mA_V=.150*r,
             max_inflow_uA=1e6*(.35-v0*exp(-t*.001/(r*C)))/(r*(1-exp(-t*.001/(r*C)))) if t else '')


def sequencing(logic_load):
    # Signed static endpoint sweeps about U1402 / R204 and the passive
    # discharge after SENSOR_GOOD is below its 0.40V endpoint.
    selected=[q for q in logic_load if q['tag']=='125C' and q['model']=='coherent'
              and float(q['parasitic_pF'])<=2 and float(q['CAN_MHz'])<=4.02 and q['running']=='True']
    base=min(min(float(q['enabled_spare_uA']),float(q['static_spare_uA'])) for q in selected)
    assert 21<base<21.1 and all(float(q['SENSOR_GOOD_uA'])==15 for q in selected)
    for (a,b),bias in product(((180,90.9),(150,160),(120,150),(91,180)),(.5,1,5)):
        on=[]
        valid=[]
        cold=[]
        off=[]
        drawn=[]
        for i,j,k in product((-1,1),repeat=3):
            p=12000*(1+.0125*i)
            t=a*1000*(1+.0125*j)
            l=b*1000*(1+.0125*k)
            beta=l/(p+t+l)
            z=l*(p+t)/(p+t+l)
            # Independent ground motion across the feed and the pin.
            on.extend([(v+.030*s+p*1.35e-6*s)*beta+s*(.03+z*bias*1e-6)
                       for s,v in ((-1,3.),(1,3.46))])
            valid.append((3.11605-.03-p*1.35e-6)*beta-.03-z*bias*1e-6)
            cold.append((1.70+.03+p*1.35e-6)*beta+.03+z*bias*1e-6)
            z_off=l*t/(t+l)
            off.append((.4+.03)*l/(t+l)+.03+z_off*bias*1e-6)
            # Full independent leakage rather than share any term with
            # the divider. R204 drop included in loaded high.
            drawn.append(3.49e6/(p+t+l)+1.35+bias)
        for cap in (12,18,47):
            tau_us=(a*b/(a+b))*1.0125*cap*.001
            def handoff(threshold):
                if max(off)>=threshold:return None
                return 1.4+tau_us*log((max(on)-max(off))/(threshold-max(off)))
            t0=handoff(.67)
            yield dict(top_k=a,bot_k=b,EN_uA=bias,Ctotal_pF=cap,min_on_V=min(on),
                    min_at311605_V=min(valid),max_on_V=max(on),pre_1p70_open_drain_high_V=max(cold),final_low_V=max(off),
                    active_uA=max(drawn),logic_reserve_uA=base+15-max(drawn),
                    LM_high_mV=(min(on)-1.262)*1e3,direct_LDO_high_mV=(min(on)-2)*1e3,
                    LM_low300_mV=(.300-max(off))*1e3,time_to_1109_us=handoff(1.109),
                    time_to_670_us=t0 if t0 else 'held',spare_to_4100_ns=1000*(4.1-t0) if t0 else '',
                    time_to_300_us=handoff(.300) or 'held')


def launch_overlap():
    # Cold upper bank. Existing F1 allowance retained once, not added
    # separately to each component of the ramp.
    pre=150+721.836141+14.78+5+28.010+.020
    tail=320.460+1063.97193+442.650
    for time in (.9,6,8,10,12,14,34,58,75):
        arrival=pre+time
        flt=arrival+tail
        oil=flt+180
        yield dict(ramp_ms=time,pre_ms=pre,entry_ms=arrival,spare_930_ms=930-arrival,
                   latest_FLT_ms=flt,spare_FLT_ms=2757.082-flt,
                   budgeted_end_ms=oil,at3s_spare_ms=3000-oil)
