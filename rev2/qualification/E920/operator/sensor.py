"""Qualification of the U1402 delay, U1401 EN and TP505 on independent calibrated edges."""

RISE="vdd_min vdd_max core_min en_min en_max blocked_max tp_min tp_max remote_min remote_max".split()
TIME="vdd_lo vdd_hi pg_lo pg_hi en_lo en_hi tp_ready through".split()
DROP="core_hi_ns core_lo_ns en_hi_ns en_lo_ns core_error_ns en_error_ns".split()
SIGNED={"core_hi_ns","core_lo_ns","legacy_core_to_en_ns","disable_from_run_ns","ph_from_run_ns"}
FAST=(
    "run_high_loss_ns run_vol_uv primary_hi_ns primary_lo_ns primary_low_ns timer_mr_ns raw_low_ns cpu_low_ns "
    "permission_low_ns on_low_ns fast_err_ns legacy_core_to_en_ns legacy_core_late "
    "mr_vol_uv sensor_vol_uv timer_vol_uv raw_vol_uv cpu_vol_uv permission_vol_uv "
    "on_vol_uv fast_err_uv sag_primary_ns sag_timer_ns sag_raw_ns sag_cpu_ns sag_en_ns "
    "sag_mr_width_ns sag_err_ns signed_undershoot_uv positive_overshoot_uv "
    "warning_min_uv sensor_good_min_uv cpu_min_uv logic_high_uv early_reset early_drop "
    "permission_high_uv manual_permission_ns manual_on_ns partial_off_ns observer_ns "
    "raw_high_uv select_vol_uv permission_low_ff permission_high_ff permission_error_ff "
    "raw_assert_ns cpu_assert_ns manual_end_ns raw_hold_ns raw_failures decoupled_restarts "
    "dump_on_ns dump_stop_ns dump_edge_ns dump_edge_err_ns dump_gain_uv dump_fb_drop_uv "
    "dump_residual_uv dump_max_uv dump_overlap dump_rebound "
    "ena_peak_uv ena_vil_spare_uv ena_low_ns ena_through_ns ena_rebounds "
    "gpio42_blocked_uv gpio42_low_ns gpio42_through_ns raw_return_ns "
    "permission_blocked_uv permission_rearms gpio42_pulls held_bus_good "
    "held_latched held_reconnects held_capture_ns "
    "buffer_up_min_uv buffer_up_max_uv buffer_dn_min_uv buffer_dn_max_uv "
    "buffer_low_uv buffer_drive_uv buffer_err_uv buffer_load_ff buffer_delay_ps buffer_err_ps "
    "buffer_slope_ps_v buffer_slope_err_ps_v buffer_faults "
    "permit_cross_ff permit_cross_err_ff permit_charge_fc permit_charge_err_fc "
    "permit_leak_na permit_leak_err_na permit_spikes "
    "reset_sink_ua reset_err_ua esp_fixture_na esp_fixture_err_na reset_ground_uv reset_err_uv "
    "charger_skew_ps charger_error_uv charger_pg_ps charger_raw_ps charger_release_ps charger_brown_ps "
    "charger_up_min_uv charger_up_max_uv charger_dn_min_uv charger_dn_max_uv charger_low_uv "
    "charger_input_uv charger_raw_uv charger_disabled_uv charger_partial_uv charger_on_uv charger_pulses "
    "charger_epoch_ns charger_hold_ns charger_off_ua_ns charger_live_ns charger_steady_ns "
    "charger_min_uv charger_steady_uv charger_source_na charger_source_error_na "
    "charger_output_ua charger_peak_error_ua charger_total_ua charger_total_error_ua "
    "disable_from_run_ns ph_from_run_ns run_od_ns run_div_min_uv run_div_high_uv run_div_max_uv "
    "run_err_ff run_pad_ff run_wire_ff run_sense_ff run_div_ff run_filter_ff run_total_ff run_mr_ff run_q153_ff "
    "run_up_min_uv run_up_max_uv run_dn_min_uv run_dn_max_uv run_sense_err_uv "
    "run_rise_reverse_uv run_fall_reverse_uv run_oper_min_uv run_partial_drop_uv "
    "run_load_na run_load_err_na run_powered_ns run_spikes run_orphan_na run_orphan_err_na run_orphan_low_uv "
    "orphan_hi_ns orphan_low_ns orphan_od_ns orphan_mr_hi_ns orphan_mr_lo_ns "
    "orphan_en_ns orphan_buck_ns orphan_stop_ns orphan_shunt_ns orphan_rebounds "
    "shunt_floor_uv shunt_through_ns shunt_pulses shunt_rebounds "
    "orphan_floor_uv orphan_through_ns orphan_pulses orphan_shunt_rebounds"
).split()
STOP="run_lost_ns buck_en_low_ns ph_stop_ns shunt_strong_ns stop_err_ns overlap_ns overlap_err_ns buck_en_peak_uv".split()
LOW="exc_err_uv exc_peak_uv core_peak_uv".split()


def expect(ok,why):
    if not ok:
        raise ValueError('U1402 '+why)


def verify(bus,edge,tick):
    """Times in ns on the reset trace clock. Every rise endpoint includes voltage uncertainty."""
    d=bus.get('excitation')
    links=('cycle','clock','acquisition_id')
    fields=('vdd_err_ns','core_err_ns','en_err_ns','tp_err_ns','error_uv','node_upper_fF',
            'source_dc_min','source_min','source_max','source_ripple','source_err_uv','pin_rising',
            'enable_rises','lost','withdrawn','load_low_uA','load_high_uA')
    keys=set((*TIME,*RISE,*fields,*SUPERVISOR))
    expect(type(d) is dict and set(d)==keys|set(links) and all(d[k]==bus[k] for k in links)
           and all(type(d[k]) is int for k in keys),'capture identity or fields')
    expect(d['enable_rises']==1 and not d['lost'] and not d['withdrawn'],'chatter or missing edges')
    u=d['error_uv']
    v,c,e,p=(d[n+'_err_ns'] for n in ('vdd','core','en','tp'))
    expect(u>0 and min(v,c,e,p)>0 and max(v,c,e,p)<=tick*1000,'uncertainty')
    expect(0<d['node_upper_fF']<=45660,'probe loading')
    expect(0<=d['load_low_uA']<=d['load_high_uA']<=75000,'load range')
    # VDD crossings span 3.023950 through 3.19395125 V at primary
    # U1402.5. Preserve PG separately as a required converter witness.
    a,b,h,k,r,s,t,z=(d[n] for n in TIME)
    w=d["primary_mr_err_ns"]
    expect(0<w<=tick*1000 and d["primary_mr_lo"]<=d["primary_mr_hi"],'primary MR edge')
    first=max(a-v,d["primary_mr_lo"]-w)
    last=max(b+v,d["primary_mr_hi"]+w)
    expect(a<=b and h<=k and r<=s and first<=last,'threshold order')
    expect(r-e-last>=12000000 and r-e>=k+c,'early excitation')
    expect(s+e-first<=28010000,'late excitation')
    expect(t-p>=s+e and z-p>=t+p and z-p>=1000*(edge['recording_ready']+tick)
           and t+p<=1000*(edge['recording_ready']-tick),'TP505 time coverage')
    # Include every interval before release and every low-to-high crossing.
    # A slow F1 rise can cross 12 V after the regulated rails are already valid.
    if 'gate' in edge:
        expect(first>=1000*(edge['gate']-tick),'pre-ignition qualification')
    expect(s+e<=1000*(edge['worker']-tick),'worker without qualification')
    v0,v1,core,m,n,off,l,j,o,q=(d[name] for name in RISE)
    # R153.1 is the source node. U1402.5 is the supervised bus after
    # R153, R177 and distribution losses. U202.1 measures its local branch.
    # Retain every source bound, check rising and held limits locally too.
    du=d['source_err_uv']
    expect(du>0 and 3250000+du<=d['source_min']<=d['source_dc_min']<=d['source_max']<=3460000-du
           and d['source_dc_min']>=3280000+du and 0<=d['source_ripple']<=30000-du,'source supply')
    expect(3116050+u<v0<=d['pin_rising']<=v1<=3460000-u and
           d['pin_rising']-u>=3193952,'local supply')
    expect(10*(core-u)>=7*(v1+u) and core<=v1+2*u,'CORE level')
    expect(0<=off and off+u<670000 and 900000+u<=m<=n<=min(1300000-u,v1+2*u),'enable level')
    expect(4900000+u<=l<=j<=5100000-u,'TP505 envelope')
    expect(4750000+u<=o<=q<=5250000-u,'remote envelope')
    # U202 and U1402 both monitor the local +3V3 rail. The separately
    # observed local crossings have to support the claimed reset delay.
    reset=1000*edge['reset_n']
    expect(reset-tick*1000-(b+v)>=180000000 and
           reset+tick*1000-(a-v)<=420000000,'inconsistent reset release')
    if 'sense' in edge:
        expect(a-v<=1000*(edge['sense']+tick) and b+v>=1000*(edge['sense']-tick),
               'inconsistent SENSE edge')
    supervisors(d,reset,1000*tick)
    from clock_capture import verify as verify_clock
    verify_clock(bus,d,edge,tick)


SUPERVISOR=(
    "primary_mr_lo primary_mr_hi primary_mr_err_ns primary_mr_min_uv primary_mr_max_uv "
    "release_lo release_hi mr_lo mr_hi release_err_ns mr_err_ns mr_upper_fF "
    "mr_low_uv mr_high_uv supervisor_low_uv sensor_ground_uv auxiliary_min_uv "
    "auxiliary_max_uv auxiliary_ready_ns reset_low_uv reset_high_uv "
    "ct_min_pf ct_max_pf ct_err_pf ct_leak_pa ct_leak_err_pa "
    "ct_residual_uv ct_residual_err_uv model_review active_x_min_uv active_run_min_uv "
    "active_mr_min_uv active_mr_drop_uv run_min_uv "
    "dump_clear_lead_ns dump_err_ns dump_high_uv dump_active_uv dump_residual_uv "
    "dump_fb_min_uv dump_dwell_ns dump_glitch dump_cold dump_before_uv "
    "probe_fF c1412_min_fF c1412_max_fF c1412_error_fF "
    "fb_trough_uv fb_crest_uv fb_error_uv dump_fb_max_uv "
    "esp_low_uv esp_high_uv esp_spare_uv esp_rebounds esp_delay_ns esp_err_ns "
    "esp_load_ff raw_load_ff gpio42_pre_uv raw_preserve_uv"
).split()


def supervisors(d,reset,tick):
    """The primary remains the 3.07 V monitor. The 2.4 V auxiliary
    is not a substitute for the original SENSE-to-RESET clock.
    All measured crossings already include voltage and probe error.
    """
    v,e=d['vdd_err_ns'],d['en_err_ns']
    r,m=d['release_err_ns'],d['mr_err_ns']
    expect(0<r<=tick and 0<m<=tick and 0<d['mr_upper_fF']<=50000,'supervisor uncertainty')
    a,b=d['vdd_lo']-v,d['vdd_hi']+v
    pm=d["primary_mr_err_ns"]
    u=d['error_uv']
    expect(10*(d["primary_mr_min_uv"]-u)>=7*(d['vdd_max']+u) and
           d["primary_mr_min_uv"]<=d["primary_mr_max_uv"]<=6000000-u,'primary MR valid')
    expect(4840000+u<=d['active_x_min_uv']<=5100000-u and
           3340000+u<=d['active_run_min_uv']<=d['active_x_min_uv']+2*u and
           3200000+u<=d['active_mr_min_uv']<=d['primary_mr_max_uv'] and
           d['primary_mr_min_uv']<=d['active_mr_min_uv'] and
           0<=d['active_mr_drop_uv']<=205000-u and
           3001000+u<=d['run_min_uv']<=d['active_run_min_uv'],'active minimum')
    x,y=d['release_lo']-r,d['release_hi']+r
    h,k=d['mr_lo']-m,d['mr_hi']+m
    expect(d['release_lo']<=d['release_hi'] and d['mr_lo']<=d['mr_hi'] and
           x-max(b,d["primary_mr_hi"]+pm)>=12000000 and
           y-max(a,d["primary_mr_lo"]-pm)<=28000000,'primary release')
    expect(y<=h and k-x<=4000 and d['auxiliary_ready_ns']+m<=h,
           'MR propagation')
    expect(d['en_lo']-e>=y and d['en_hi']+e-x<=15000,'enable propagation')
    expect(reset-tick-k>=180000000 and reset+tick-h<=420000000,'MR reset release')
    # Include independent tolerances at the primary output and receiving
    # MR. Direct relative measurements cover ground displacement.
    u=d['error_uv']
    mn,mx=d['auxiliary_min_uv'],d['auxiliary_max_uv']
    expect(3116050+u<mn<=mx<=3460000-u and
           0<=d['sensor_ground_uv']<=80000-u and
           0<=d['supervisor_low_uv']<=400000-u and
           0<=d['mr_low_uv']<=480000-u and 4*(d['mr_low_uv']+u)<=mn-u and
           10*(d['mr_high_uv']-u)>=7*(mx+u) and d['mr_high_uv']<=mx+2*u,'receiver levels')
    expect(0<=d['reset_low_uv']<=250000-u and
           4*(d['reset_high_uv']-u)>=3*(mx+u) and d['reset_high_uv']<=mx+2*u,'CPU levels')
    # U202 pin 6 and the ESP32-S3 pin 3 are separated by R203.
    # Observe both ends. The direct relative margin compares simultaneous
    # local supplies and pad voltages, including probe and ground error.
    dt=d["esp_err_ns"]
    expect(0<=d["esp_low_uv"]<=600000-u and d["esp_spare_uv"]>=u and
           4*(d["esp_high_uv"]-u)>=3*(mx+u) and d["esp_high_uv"]<=mx+2*u and
           0<dt and dt<d["esp_delay_ns"] and d["esp_delay_ns"]+dt<=2000 and
           not d["esp_rebounds"],"ESP reset")
    expect(0<d["esp_load_ff"]<=50000 and 0<d["raw_load_ff"]<=40000 and
           0<=d["gpio42_pre_uv"]<=733000-u and 0<=d["raw_preserve_uv"]<=450000-u,
           "reset loading or permission")
    q,l,j=d['ct_err_pf'],d['ct_leak_err_pa'],d['ct_residual_err_uv']
    expect(min(q,l,j)>0 and 241080+q<=d['ct_min_pf']<=d['ct_max_pf']<=250920-q
           and 0<=d['ct_leak_pa']<=25000-l and 0<=d['ct_residual_uv']<=mx+2*u,'CT envelope')
    # Characterization flags are additional, never credit for violating
    # either 180–420 ms requirement. Do not silently normalize a miss.
    fit=(d['ct_residual_uv']+j<=1000 and
         reset-tick-k>=203962000 and reset+tick-h<=370953000 and
         reset-tick-b>=215962000 and reset+tick-a<=398953000)
    expect(d['model_review']==int(not fit),'unreported model departure')
    # Probe at both MOSFET terminals. A simultaneous VGS measurement
    # is required and cannot be inferred from the U1403 logic output.
    z=d['c1412_error_fF']
    expect(0<d['probe_fF']<=12000 and z>0 and
           32340+z<=d['c1412_min_fF']<=d['c1412_max_fF']<=33660-z and
           d['node_upper_fF']>=d['c1412_max_fF']+z+d['probe_fF'],'enable load')
    q=d['dump_err_ns']
    expect(0<q<=tick and d['dump_clear_lead_ns']>e+q and not d['dump_glitch'] and
           0<=d['dump_active_uv']<=150000-u,'discharge nonoverlap')
    f=d['fb_error_uv']
    expect(f>0 and 792000+f<=d['fb_trough_uv']<=d['fb_crest_uv']<=808000-f,
           'settled feedback')
    expect(-300000+u<d['dump_fb_min_uv']<=d['fb_trough_uv'] and
           d['fb_crest_uv']<=d['dump_fb_max_uv']<12000000-u and
           0<=d['dump_residual_uv']<=350000-u and
           0<=d['dump_before_uv']<=5500000-u and d['dump_cold'] in (0,1),'discharge prebias')
    if d['dump_cold']:
        expect(d['cycle']=='A' and d['dump_before_uv']+u<=350000 and
               d['dump_dwell_ns']==d['dump_high_uv']==0,'unproven cold start')
    else:
        expect(2500000+u<=d['dump_high_uv']<=5500000-u and
               d['dump_dwell_ns']>=11000000+2*q,'warm discharge')


def drops(rows):
    """Verify measured falling thresholds and all disabled intervals across six cuts."""
    from itertools import groupby
    for _,seq in groupby(rows,lambda row:row['phase']):
        for i,row in enumerate(seq):
            vals=[]
            for k in (*DROP,*LOW,*FAST):
                x=row.get(k,'')
                n=x[1:] if k in SIGNED and x.startswith('-') else x
                expect(n.isascii() and n.isdigit() and len(n)<=13 and x==str(int(x)),'shutdown fields')
                vals.append(int(x))
            a,b,r,s,c,e,u,y,x=vals[:9]
            fast=dict(zip(FAST,vals[9:],strict=True))
            stop=[]
            for field in STOP:
                v=row.get(field,'')
                expect(v.isascii() and v.isdigit() and len(v)<=10,'converter shutdown fields')
                stop.append(int(v))
            run,disable,halt,strong,err,overlap,pair,peak=stop
            if i==0:
                # An open U154 driver can leave residual RUN charge
                # after EN has fallen. Include signed early shutdown
                # without granting any late time. Both old deadlines
                # are now checked against the earlier guarded origin.
                begin=min(run-err,fast["run_high_loss_ns"]-fast["fast_err_ns"])
                expect(err>0 and min(run,disable,halt)>=err and
                       max(disable,halt)+err-begin<30000,'converter stop')
                expect(max(disable,halt)+2*err<=strong and strong+err-begin<=150000,
                       'converter discharge shunt')
                expect(pair>0 and overlap+pair<100,'converter overlap')
                expect(1650000<=peak-u and peak+u<=7000000,'converter enabled level')
            else:
                expect(not any(stop[:-1]) and peak+u<=900000,'converter rebound')
            expect(u>0,'shutdown uncertainty')
            if i==0:
                # Captured worst-case upper bound through switch-off, then
                # continue on the independently guarded interval maximum rows.
                expect(a<=b and r<=s and min(c,e)>0 and r-e>=0
                       and max(b+c,s+e)<=100000,'shutdown order')
                withdrawal(fast,a,b,r,s,c,e,run,err)
                expect(fast["disable_from_run_ns"]==disable-run and
                       fast["ph_from_run_ns"]==halt-run,"RUN signed stop")
                # An early PG warning can have already isolated a still
                # powered system. A powered reset/EN baseline is required
                # on both paths. The initial SD activity must agree with PG.
                early=b+c<0
                ok=(x+u<=600000 if early else 2296000<=x-u and x+u<=3460000)
                expect(a-c>=0 or early,'ambiguous pre-cut PG state')
                expect(900000<=y-u and y+u<=1300000 and ok and row['reset_n']=='1' and
                       row['sd_active'] in ('0','1') and (b+c>-2200 or row['sd_active']=='0'),
                       'shutdown powered baseline')
                # exc_peak includes all pre-cut baselines and the entire
                # PG-only powered interval, even for the high-Z exposure.
                expect(fast["warning_min_uv"]-fast["fast_err_uv"]<=y+u,
                       'inconsistent powered enable')
            else:
                expect(not any((a,b,r,s,c,e)) and not any(fast.values()) and
                       y+u<670000 and x+u<=600000,'false enable on shutdown')


def comparator(d,run_hi,run,err,mr,q,u):
    """U1404 push-pull transfer and U154 high-impedance exposure.
    Repeat on a separately triggered fast loss, with opposite probe loading.
    """
    f=d["run_err_ff"]
    expect(f>0 and all(f<d["run_"+k+"_ff"]<=limit-f for k,limit in (
              ("pad",20000),("wire",30000),("sense",60000),("div",25000),
              ("mr",60000),("q153",2800000))),"RUN capacitance")
    # Measure each term. The same bound f applies independently to the
    # fitted part, parasitic-only witness and actual assembled node.
    base,cap,total=(d["run_"+k+"_ff"] for k in ("div","filter","total"))
    expect(26460+f<=cap<=27540-f,"RUN filter")
    expect(26460+f<=total<=52540-f and abs(base+cap-total)<=3*f,"RUN filter total")
    # Instrument the two thresholds at the IC pins. Opposed threshold
    # errors subtract from hysteresis. Both endpoints of a wrong-way
    # excursion contribute separately, even on the same scope channel.
    up,peak,dn,valley,v=(d[k] for k in ("run_up_min_uv","run_up_max_uv",
                         "run_dn_max_uv","run_dn_min_uv","run_sense_err_uv"))
    expect(v>0 and 490000+v<=up<=peak<=510000-v and
           470400+v<=valley<=dn<=489600-v,"RUN thresholds")
    reverse=max(d["run_rise_reverse_uv"],d["run_fall_reverse_uv"])
    expect(up-dn-2*v>reverse+2*v,"RUN hysteresis")
    expect(v<=d["run_oper_min_uv"]<=valley and
           d["run_partial_drop_uv"]+v<=300000,"RUN input floor")
    expect(u<=d["run_div_min_uv"]<=370400-u and
           610000+u<=d["run_div_high_uv"]<=d["run_div_max_uv"]<=5500000-u
           and d["run_spikes"]==0,"RUN divider")
    # 3.001 V load line is independent of the higher actual run voltage.
    li=d["run_load_err_na"]
    expect(0<li<d["run_load_na"]<=800000-li,"RUN source loading")
    # If MR was already low at the 100 mV overdrive point, preserve
    # its signed timing. The direct 70% limits still apply independently.
    expect(q<=d["run_od_ns"]<=run_hi+20000-2*q and
           mr-d["run_od_ns"]+2*q<=2000 and run+err-run_hi+q<=60000 and
           2*q<d["run_powered_ns"]<=50000-2*q,"RUN timing")
    i=d["run_orphan_err_na"]
    expect(i>0 and d["run_orphan_na"]-i>=50000 and
           d["run_orphan_low_uv"]<=300000-u and d["orphan_rebounds"]==0,
           "RUN orphan stress")
    hi,low,od,h,l,en,buck,stop,strong=(d["orphan_"+k+"_ns"]for k in
        ("hi","low","od","mr_hi","mr_lo","en","buck","stop","shunt"))
    expect(min(hi,od,h,l,en,buck,stop,strong)>=q and hi<=low and h<=l and
           max(hi,od,h,l,en,low,buck,stop)+q<=100000 and
           low+2*q<=50000 and low-hi+2*q<=60000 and l-od+2*q<=2000 and od-hi+2*q<=20000 and
           h<=en+2*q and en-min(h,hi,low)+2*q<=20000 and en-l+2*q<=4100,
           "RUN orphan sensor")
    expect(max(buck,stop)-hi+2*q<30000 and
           max(buck,stop)+2*q<=strong<=hi+150000-2*q,"RUN orphan converter")
    # A single crossing cannot establish Q152 conduction through the
    # discharge. Anchor each independent end to its *later* RUN-low edge.
    # Y powers this gate. The floor covers the full uncertainty window.
    for label,origin,start_err,rebound in (
            ("shunt",run,err,"shunt_rebounds"),
            ("orphan",low,q,"orphan_shunt_rebounds")):
        expect(2500000+u<=d[label+"_floor_uv"]<=5100000-u and
               d[label+"_through_ns"]-q>=origin+start_err+4200000 and
               d[label+"_pulses"]==d[rebound]==0,("powered" if label=="shunt" else label)+" shunt continuity")


def withdrawal(d,a,b,r,s,c,e,run,err):
    """Last powered sample at t=0 precedes actual shutdown. An early
    storage warning can predate it. Report that signed interval too.
    """
    q,u=d["fast_err_ns"],d["fast_err_uv"]
    hi,lo,out,mr,raw,cpu,permission,on=(d[k+"_ns"]for k in
        ("primary_hi","primary_lo","primary_low","timer_mr","raw_low","cpu_low","permission_low","on_low"))
    expect(q>0 and u>0 and hi>=q and lo>=hi and run>=err and min(out,mr,raw,cpu,permission,on)>=q,
           "shutdown reference")
    # Old PG-to-EN guard is an independent recorded result, never a
    # substitute for the hardware withdrawal at RUN and U1402 MR.
    run_hi=d["run_high_loss_ns"]
    expect(q<=run_hi and run_hi-q<=run+err and d["run_vol_uv"]+u<=300000,
           "RUN origin or residual")
    expect(s+e-min(run-err,hi-q,run_hi-q)<=20000,"late shutdown")
    expect(s+e-(lo-q)<=4100,"MR30 shutdown")
    comparator(d,run_hi,run,err,lo,q,u)
    delay=s+e-(a-c)
    expect(d['legacy_core_to_en_ns']==delay and d['legacy_core_late']==int(delay>20000),
           'legacy PG readback')
    expect(max(out,mr,raw,cpu,permission,on,s+e)+q<=100000 and
           max(out,mr,raw,cpu,permission,on,s+e)+q-(run-err)<=100000,'reset or permission limit')
    # Handle only the RUN-first path here. Capture a separate signed
    # SENSE-first withdrawal, including the 5% underdrive pressure point.
    expect(hi<=out+2*q and lo<=out+2*q and out<=mr+2*q and mr<=raw+2*q and raw<=cpu+2*q and
           out+2*q-lo<=500 and mr+2*q-out<=400 and raw+2*q-mr<=1000
           and s+e-(out-q)<=9000,'shutdown propagation')
    # Reject resolved reversals on the RUN-first path. The analog EN
    # node can start falling during RESET slew, before guaranteed LOW.
    expect(r+e>=hi-q and s+e>=out-q,'enable before withdrawal')
    # RUN/PG can revoke the socket *before* raw reset. Test an
    # independent forced reset where GPIO42 is kept high through the
    # entire observation, plus loss at the fastest permitted rail decay.
    expect(permission+2*q-raw<=4800 and on+2*q-raw<=6050,'reset permission')
    man,off,partial=(d[x+"_ns"]for x in ("manual_permission","manual_on","partial_off"))
    expect(min(man,off,partial)>2*q and man+2*q<=4800 and max(off,partial)+2*q<=6050 and
           d["observer_ns"]-max(partial,man,off)>2*q+2800,'independent reset permission')
    f=d["permission_error_ff"]
    expect(f>0 and 28000+f<=d["permission_low_ff"]<=d["permission_high_ff"]<=42000-f,
           'permission capacitance')
    expect(d["raw_high_uv"]>=1350000+u and d["raw_high_uv"]<=d["logic_high_uv"]+2*u and
           d["select_vol_uv"]<=450000-u and not d["raw_failures"] and
           not d["decoupled_restarts"],'raw reset path')
    # In the independent receiver proof the reset front at U802.1
    # starts the timer, the CPU follows, and the intentionally forced
    # request remains high through every observed gate, before release.
    start,end,finish,hold=(d[x+"_ns"] for x in
        ("raw_assert","cpu_assert","manual_end","raw_hold"))
    expect(min(start,end,finish,hold)>q and start+2*q<=end and end+2*q<=finish and
           finish-start-2*q>=max(man,off)+2*q and hold-2*q>=finish-start+2*q,
           'raw reset sample order')
    # Each cut starts with excitation enabled. Verify a falling EN
    # threshold before shunt current, then the warm return in this
    # phase independently of the earlier A01 tested discharge.
    j=d['dump_edge_err_ns']
    rise,start,end=(d[key+'_ns']for key in ('dump_edge','dump_on','dump_stop'))
    expect(0<j and rise-j>s+e and start-rise>=2*j and
           end-start-2*j>=11000000 and not d['dump_overlap'] and not d['dump_rebound'],
           'warm discharge timing')
    expect(2500000+u<=d['dump_gain_uv']<=5500000-u and
           0<=d['dump_max_uv']<=150000-u and 0<=d['dump_residual_uv']<=350000-u and
           0<=d['dump_fb_drop_uv']<300000-u,'warm discharge levels')
    # Earlier CORE withdrawal alone must not create a sensor cycle
    # or grant the same seated card a new retry after a CPU reset.
    v=d["logic_high_uv"]
    expect(3116050+u<v<=3460000-u and 900000+u<=d["warning_min_uv"]<=min(1300000-u,v+2*u) and
           d["permission_high_uv"]>=1350000+u and d["permission_high_uv"]<=v+2*u and
           10*(d["sensor_good_min_uv"]-u)>=7*(v+u) and d["sensor_good_min_uv"]<=v+2*u and
           4*(d["cpu_min_uv"]-u)>=3*(v+u) and d["cpu_min_uv"]<=v+2*u and
           d["early_reset"]==d["early_drop"]==0,'early PG ride-through')
    for key,upper in (("mr",510000),("sensor",400000),("timer",480000),("raw",250000),
                      ("cpu",425000),("permission",450000),("on",350000)):
        expect(0<=d[key+"_vol_uv"]<=upper-u,"shutdown levels")
    # cpu_vol_uv keeps the 1.70 V endpoint (425 mV low). Also
    # inspect the entire voltage trajectory against both the ESP
    # ceiling and one fourth of its instantaneous local supply.
    expect(d["cpu_vol_uv"]<=d["ena_peak_uv"]<=600000-u and
           d["ena_vil_spare_uv"]>=u and not d["ena_rebounds"] and
           raw-2*q<=d["ena_low_ns"]<=cpu+2*q and
           d["ena_through_ns"]-q>=100000 and d["ena_through_ns"]>=on+2*q,
           "ESP reset hold")
    # An unforced reset must not leave an artificial request or permit
    # a seated card to reconnect without a new GPIO42 assertion.
    fall,restore,cover=d["gpio42_low_ns"],d["raw_return_ns"],d["gpio42_through_ns"]
    expect(q<=fall and fall+q<=100000 and restore-raw-2*q>=180000000 and
           fall+2*q<=restore and restore+2*q<=cover and
           0<=d["gpio42_blocked_uv"]<=733000-u and
           0<=d["permission_blocked_uv"]<=450000-u and
           d["permission_rearms"]==d["gpio42_pulls"]==0,"reset GPIO permission")
    # Deliberately pinning the request high with a healthy card is
    # a different test. Start with BUS already high so U807 sees a
    # real falling edge. The observation must cover the reset delay.
    expect(d["held_bus_good"]==d["held_latched"]==1 and
           d["held_reconnects"]==0 and d["held_capture_ns"]-2*q>=180000000,
           "held GPIO pressure")
    # The hardware gate, unlike the CPU delay, is exercised in both
    # directions with the other input independently held enabled. Keep a
    # separate partial-power test where digital timing is undocumented.
    t,k=d["charger_skew_ps"],d["charger_error_uv"]
    expect(k>0 and 0<t and
           all(t<d["charger_"+x+"_ps"]<=limit-2*t for x,limit in (
               ("pg",100000),("raw",100000),("release",100000),("brown",2000000))),
           "charger veto")
    expect(1880000+k<=d["charger_up_min_uv"]<=d["charger_up_max_uv"]<=2320000-k and
           880000+k<=d["charger_dn_min_uv"]<=d["charger_dn_max_uv"]<=1240000-k and
           880000+k<=d["charger_low_uv"]<=v+u and
           d["charger_input_uv"]<=400000-k and d["charger_raw_uv"]<=250000-k and d["charger_disabled_uv"]<=400000-k and
           d["charger_partial_uv"]<=300000-k and
           2000000+k<=d["charger_on_uv"]<=min(v+u,3460000-k) and
           not d["charger_pulses"],"charger levels")
    # The cold or retained GNSS test also measures both polarity extrema.
    # This independent PG chatter test includes the forced late return
    # at power, warm re-enable and unpowered/back-driven VCC cases.
    t=d["charger_epoch_ns"]
    expect(t>0 and d["charger_hold_ns"]>=2*t+10000000 and
           d["charger_off_ua_ns"]+2*t<=10000000 and d["charger_off_ua_ns"]>t and
           d["charger_live_ns"]-t>=restore+q and
           d["charger_steady_ns"]-d["charger_live_ns"]>2*t and
           d["charger_steady_ns"]-d["charger_live_ns"]+2*t<=2000000,
           "charger recovery")
    expect(d["charger_min_uv"]>=2700000+k and
           d["charger_min_uv"]<=d["charger_steady_uv"] and
           4600000+k<=d["charger_steady_uv"]<=5700000-k and
           d["charger_steady_ns"]-d["charger_live_ns"]+2*t<=1500000,
           "charger recovery hold")
    expect(0<d["charger_source_error_na"] and
           d["charger_source_na"]+d["charger_source_error_na"]<=250 and
           0<d["charger_peak_error_ua"]<d["charger_output_ua"]<=500000-d["charger_peak_error_ua"] and
           0<d["charger_total_error_ua"]<d["charger_total_ua"]<=930000-d["charger_total_error_ua"],
           "charger current")
    # AUP dual Schmitt transfer is measured at its actual bias. All
    # voltages except the absolute falling floor and DC drop are referred
    # to 3.00 V. Independent real Q/clear timing remains mandatory.
    eu=d["buffer_err_uv"]
    et=d["buffer_err_ps"]
    slope=d["buffer_slope_err_ps_v"]
    expect(eu>0 and 1880000+eu<=d["buffer_up_min_uv"]<=d["buffer_up_max_uv"]<=2320000-eu
           and 880000+eu<=d["buffer_dn_min_uv"]<=d["buffer_dn_max_uv"]<=1240000-eu
           and 880000+eu<=d["buffer_low_uv"]<=v+u and 0<=d["buffer_drive_uv"]<=110000-eu,
           "dual buffer levels")
    expect(0<et<d["buffer_delay_ps"]<=4800-et and
           0<slope<d["buffer_slope_ps_v"]<=10000-slope
           and 0<d["buffer_load_ff"]<=15000 and d["buffer_faults"]==0,
           "dual buffer timing")
    for mag,unc,limit in [("permit_cross_ff","permit_cross_err_ff",1500),
                          ("permit_charge_fc","permit_charge_err_fc",2000),
                          ("permit_leak_na","permit_leak_err_na",4500),
                          ("reset_sink_ua","reset_err_ua",400),
                          ("esp_fixture_na","esp_fixture_err_na",18000),
                          ("reset_ground_uv","reset_err_uv",30000)]:
        expect(d[unc]>0 and 0<=d[mag]<=limit-d[unc],"permission or reset loading")
    expect(d["permit_spikes"]==0 and 0<=d["ena_low_ns"]-raw and
           d["ena_low_ns"]-raw+2*q<=1000,"reset control pulse")
    expect(0<=d["signed_undershoot_uv"]<=300000-u and 0<=d["positive_overshoot_uv"]<=6000000-u,
           'MR absolute limits')
    p,m,f,z,x,w,j=(d["sag_"+k+"_ns"]for k in
        ("primary","timer","raw","cpu","en","mr_width","err"))
    expect(j>0 and min(p,m,f,z,x)>=j and p<=m+2*j and m<=f+2*j and f<=z+2*j and p<=x+2*j and
           p+j<=47000 and m-p+2*j<=400 and
           f-m+2*j<=1000 and w-2*j>=1000 and max(f,z)+j<=50000 and x-p+2*j<=9000,
           'forced SENSE limit')
