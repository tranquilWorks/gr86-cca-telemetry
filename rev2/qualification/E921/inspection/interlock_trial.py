"""Independent A08 exports, fail-closed evidence and edge boundaries."""
import csv
import json
import os
from pathlib import Path
import sys
import tempfile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'operator'))
import interlock as gate
import interlock_prepare as prep

count=0
PHASES='mount write sync rollover ble loss'.split()
PROFILE={'020':20000,'100':100000,'20225':202250,'250':250000,'plateau':250000,'pg':0}


def refuse(why,fn):
    global count
    try:
        fn()
    except ValueError as error:
        assert str(error)=='interlock '+why,(why,str(error))
        count+=1
    else:
        raise AssertionError(why)


def sample(mode,stim='actual',offset=0,opened=0,speed=20000):
    up=mode=='held'
    end=(1300 if up else 2200)-12
    period=10**9//speed
    return dict(link_first_ns=-4000000,link_last_ns=-3300,
        link_sample_ps=10,link_threshold_ps=20,link_quant_ps=8,link_skew_ps=24,link_ppm=20,
        link_level_uv=20001,link_error_uv=20000,link_card_ff=9820,link_total_ff=39820,link_err_ff=180,
        link_period_min_ps=period-30,link_period_max_ps=period+30,
        link_low_ps=10101,link_high_ps=period//2-5500,link_rise_ps=9899,link_fall_ps=9899,
        link_setup_ps=5101,link_hold_ps=5101,link_tod_min_ps=100,link_tod_max_ps=13899,
        link_rx_setup_ps=101,link_rx_hold_ps=101,link_tx_edges=811,link_rx_edges=810,link_unresolved=0,
        od15_ns=0 if stim=='pg' else 113,trigger_err_uv=0 if stim=='pg' else 100,
        slew_floor_uv_us=PROFILE.get(stim,210000),start_ns=-180000000,core_ns=-200,clear_ns=-50,
        core75_ns=-240,switch_idle_ns=24742,switch_err_ns=12,switch_peak_ua=95,
        switch_err_ua=5,switch_through_ns=140000331,switch_unresolved=0,
        q_ns=124,on_ns=313,clock_sel_ns=end-68,clock_open_ns=end-28,clock_vil_ns=end,
        clock_supply_min_uv=2710000,clock_supply_max_uv=3450000,select_high_margin_uv=14600,vil_margin_uv=12500,
        clk_pin_high_uv=3590000,clk_over_uv=280000,clk_low_uv=10000,clk_peak_ua=39500,clk_err_ua=500,
        slew_mv_ns=2990,slew_err_mv_ns=10,
        base_pf=34475900,c812_pf=155900,c806_pf=155900,socket_cap_err_pf=100,
        legacy_feed_na=10900,selector_feed_na=1900,clock_leak_na=12900,clock_load_na=49900,feed_err_na=100,
        clk_off_ns=end+200,off_until_ns=141000000,off_clk_uv=290000,clamp_unresolved=0,
        r809_mohm=1063025,r809_err_mohm=100,sel4_ns=311,sel10_ns=310,bus_open_ns=end,
        last_pass_ns=end,edge_err_ns=5,origin_err_ns=6,skew_ns=1,
        through_ns=800000,valid_to_ns=end+13,logic_min_uv=3126051,logic_max_uv=3450000,
        level_err_uv=10000,on_max_uv=340000,sel_max_uv=440000,u803_low_uv=340000,
        logic_valid_ns=-170000000,arm_ns=-149999988,
        tap_abs_uv=7800,pwm_late_uv=39800,pwm_early_uv=41800,rail_err_uv=200,
        diff_a_uv=4900,diff_b_uv=4900,diff_err_uv=100,
        c810_ff=493400,ref_extra_ff=24900,ref_cap_err_ff=100,
        tau_low_ns=3610,tau_high_ns=4240,tau_err_ns=10,
        c811_ff=16270,mon_ff=24950,mon_err_ff=50,
        input_mid_ff=350,ref_mid_ff=1450,return_ff=1450,mid_err_ff=50,
        clear_low_uv=790000,gpio_offset_ps=5000000 if up else offset,gpio_err_ps=250,
        permission_offset_ps=(5000000 if up else offset)+3000,permission_err_ps=250,
        permission_active_uv=1360000,permission_off_uv=440000,
        tx_busy_ns=781221,lost=0,slips=0,rearm=0,credited=0,open_before_q=opened,
        host_turn=0,turn_begin_ps=0,turn_end_ps=0,turn_err_ps=0,
        clk_open_high=0,host_rises=0,socket_extra=0,socket_unresolved=0)


def sweep(mode='release',stim='actual',speed=20000):
    if mode=='held':return [sample(mode,stim,speed=speed)]
    return [sample(mode,stim,-500000,1,speed)]+[sample(mode,stim,i*4000,speed=speed) for i in range(-26,27)]


def checks():
    for mode in ('held','release'):
        edge=sample(mode)
        gate.trial(edge,mode,'actual')
        for turn in (-1,1):
            slope=dict(edge,host_turn=turn,turn_begin_ps=-4400,turn_end_ps=5100,turn_err_ps=250)
            gate.trial(slope,mode,'actual')
            for changes in (dict(turn_begin_ps=-250),dict(turn_end_ps=250),dict(turn_err_ps=0),
                            dict(turn_end_ps=5101),dict(host_turn=0),dict(host_turn=turn*2)):
                refuse("clock handoff interval",lambda:gate.trial(dict(slope,**changes),mode,'actual'))
        boundary=dict(edge,through_ns=edge["bus_open_ns"]+10012,tx_busy_ns=0)
        gate.trial(boundary,mode,'actual')
        gate.trial(dict(boundary,through_ns=boundary["through_ns"]+1),mode,'actual')
        refuse('short clock tail',lambda:gate.trial(
            dict(boundary,through_ns=boundary["through_ns"]-1),mode,'actual'))
        gate.trial(dict(edge,switch_idle_ns=24741),mode,'actual')
        for tag,num,why in (
                ("core75_ns",-241,"switch extinction"),
                ("core75_ns",-187,"switch extinction"),
                ("switch_idle_ns",24743,"switch extinction"),
                ("switch_idle_ns",100000,"switch extinction"),
                ("switch_idle_ns",150000,"switch extinction"),
                ("switch_err_ns",0,"switch extinction"),
                ("switch_through_ns",140000330,"switch residual"),
                ("switch_peak_ua",96,"switch residual"),
                ("switch_peak_ua",-1,"switch residual"),
                ("switch_err_ua",0,"switch residual"),
                ("switch_unresolved",1,"switch residual")):
            refuse(why,lambda:gate.trial(dict(edge,**{tag:num}),mode,'actual'))
        for key in gate.TIMES:
            refuse('isolation deadline',lambda:gate.trial(
                dict(edge,**{key:edge['bus_open_ns']+1}),mode,'actual'))
        for delay in (2450,3000):
            refuse('isolation deadline',lambda:gate.trial(dict(edge,last_pass_ns=delay),mode,'actual'))
        for key,val,why in [('edge_err_ns',0,'timing uncertainty'),('skew_ns',0,'timing uncertainty'),
             ('origin_err_ns',0,'timing uncertainty'),('level_err_uv',0,'monitor supply'),
             ('valid_to_ns',edge['valid_to_ns']-1,'nonpositive rail slack'),
             ('through_ns',3011,'nonpositive rail slack'),
             ('through_ns',3012,'short clock tail'),('socket_extra',1,'late socket clock'),
             ('socket_unresolved',1,'late socket clock'),('clk_open_high',2,'late socket clock'),
             ('host_rises',-1,'late socket clock'),
             ('bus_open_ns',edge['last_pass_ns']-13,'transfer after isolation'),
             ('tx_busy_ns',799989,'capture loss, rearm or credit'),
             ('permission_offset_ps',800000000,'permission trace span'),
             ('permission_offset_ps',-180000120000,'permission trace span'),
             ('permission_err_ps',0,'permission trace span'),
             ('permission_active_uv',1359999,'permission levels'),
             ('permission_off_uv',440001,'permission levels'),
             ('gpio_offset_ps',800000000,'request trace span'),
             ('gpio_offset_ps',-180000120000,'request trace span'),
             ('logic_valid_ns',-169999999,'logic dwell'),('arm_ns',-149999989,'logic dwell'),
             ('tap_abs_uv',7801,'rail distortion'),('pwm_late_uv',39801,'rail distortion'),
             ('pwm_early_uv',41801,'rail distortion'),('rail_err_uv',0,'rail distortion'),
             ('diff_a_uv',4901,'comparator margins'),('diff_b_uv',4901,'comparator margins'),
             ('diff_err_uv',0,'comparator margins'),
             ('c810_ff',493401,'reference capacitance'),('c810_ff',446599,'reference capacitance'),
             ('ref_extra_ff',5099,'reference capacitance'),('ref_extra_ff',24901,'reference capacitance'),
             ('ref_cap_err_ff',0,'reference capacitance'),('tau_low_ns',3609,'reference pole'),
             ('tau_high_ns',4241,'reference pole'),('tau_err_ns',0,'reference pole'),
             ('c811_ff',15729,'loaded input capacitance'),('c811_ff',16271,'loaded input capacitance'),
             ('mon_ff',24951,'loaded input capacitance'),('mon_ff',16369,'loaded input capacitance'),
             ('mon_err_ff',0,'loaded input capacitance'),('input_mid_ff',349,'divider capacitance'),
             ('ref_mid_ff',1451,'divider capacitance'),('return_ff',1451,'divider capacitance'),
             ('mid_err_ff',0,'divider capacitance'),('logic_min_uv',3126050,'monitor supply'),
             ('logic_max_uv',3450001,'monitor supply'),('clear_low_uv',790001,'disable levels'),
             ('on_max_uv',340001,'disable levels'),('sel_max_uv',440001,'disable levels'),
             ('u803_low_uv',340001,'disable levels'),('gpio_err_ps',0,'GPIO42 uncertainty'),
             ('lost',1,'capture loss, rearm or credit'),('rearm',1,'capture loss, rearm or credit'),
             ('clock_sel_ns',edge['clock_sel_ns']-1,'clock clamp timing'),
             ('clock_supply_min_uv',2709999,'clock select and VIL'),
             ('clock_supply_max_uv',3590001,'clock select and VIL'),
             ('select_high_margin_uv',14599,'clock select and VIL'),('vil_margin_uv',12499,'clock select and VIL'),
             ('select_high_margin_uv',3600000,'clock select and VIL'),
             ('vil_margin_uv',900000,'clock select and VIL'),
             ('clk_low_uv',-300000,'clock terminal levels'),
             ('clk_pin_high_uv',100000,'clock terminal levels'),
             ('clk_over_uv',139999,'clock terminal levels'),
             ('clk_pin_high_uv',3590001,'clock terminal levels'),('clk_low_uv',9999,'clock terminal levels'),
             ('clk_over_uv',280001,'clock terminal levels'),('clk_peak_ua',39501,'clock drive'),
             ('clk_err_ua',0,'clock drive'),('slew_mv_ns',2991,'clock drive'),('slew_err_mv_ns',0,'clock drive'),
             ('base_pf',34475901,'clock socket capacitance'),('c812_pf',155901,'clock socket capacitance'),
             ('c806_pf',155901,'clock socket capacitance'),('socket_cap_err_pf',0,'clock socket capacitance'),
             ('c812_pf',100,'clock socket capacitance'),('c806_pf',0,'clock socket capacitance'),
             ('legacy_feed_na',10901,'clock leakage split'),('selector_feed_na',1901,'clock leakage split'),
             ('selector_feed_na',0,'clock leakage split'),('clock_leak_na',10699,'clock leakage split'),
             ('clock_leak_na',12901,'clock switch leakage'),('clock_load_na',49901,'clock switch leakage'),
             ('feed_err_na',0,'clock switch leakage'),('off_clk_uv',290001,'partial-power clamp'),
             ('off_until_ns',140000324,'partial-power clamp'),('clk_off_ns',140000302,'partial-power clamp'),
             ('clamp_unresolved',1,'partial-power clamp'),('r809_mohm',1036974,'R809 discharge load'),
             ('r809_mohm',1063026,'R809 discharge load'),('r809_err_mohm',0,'R809 discharge load'),
             ('credited',1,'capture loss, rearm or credit'),('slips',1,'capture loss, rearm or credit'),
             ('tx_busy_ns',800001,'capture loss, rearm or credit'),('edge_err_ns',True,'event fields'),
             ('start_ns',-203,'prehistory'),('od15_ns',800000,'comparator coverage')]:
            refuse(why,lambda:gate.trial(dict(edge,**{key:val}),mode,'actual'))
        gate.trial(dict(edge,clk_open_high=1,clock_open_ns=edge['clock_vil_ns']-12,
            clock_sel_ns=edge['clock_sel_ns']+1,r809_mohm=1036975,
            clk_off_ns=140000301,off_until_ns=140000325),mode,'actual')
        refuse('clock clamp timing',lambda:gate.trial(dict(edge,clk_open_high=1,
            clock_open_ns=edge['clock_vil_ns']-11),mode,'actual'))
        refuse('clock clamp timing',lambda:gate.trial(dict(edge,
            bus_open_ns=edge['clock_open_ns']-1,last_pass_ns=edge['clock_open_ns']-1),mode,'actual'))
        # A low CLK can be coincident with final break. Do not let
        # reporting an earlier low hide a break past the same deadline.
        match=dict(edge,clock_open_ns=edge["clock_vil_ns"],clock_vil_ns=edge["clock_vil_ns"]-12)
        gate.trial(match,mode,"actual")
        refuse("clock clamp timing",lambda:gate.trial(
            dict(match,clock_vil_ns=match["clock_vil_ns"]-1),mode,"actual"))
        refuse("clock clamp timing",lambda:gate.trial(
            dict(match,clock_sel_ns=match["clock_sel_ns"]-1),mode,"actual"))
        legacy=edge.copy()
        legacy['sel1_ns']=legacy.pop('clock_sel_ns')
        refuse('event fields',lambda:gate.trial(legacy,mode,'actual'))
        refuse('request trace span',lambda:gate.trial(
            dict(edge,start_ns=-9600000,gpio_offset_ps=-9600120000),mode,'actual'))
        gate.trial(dict(edge,c810_ff=446600,ref_extra_ff=5100,c811_ff=15730,mon_ff=16050),mode,'actual')
    early=dict(sample('held'),gpio_offset_ps=1000*(1288-124+12)+250)
    refuse('early request withdrawal',lambda:gate.trial(early,'held','actual'))
    gate.trial(dict(early,gpio_offset_ps=early['gpio_offset_ps']+1),'held','actual')
    refuse('false PG voltage origin',lambda:gate.trial(sample('held'),'held','pg'))
    refuse('trigger uncertainty',lambda:gate.trial(dict(sample('held','020'),trigger_err_uv=121),'held','020'))
    for rate in (10000,20000):
        for mode in ("held","release"):
            data=sample(mode,speed=rate)
            gate.active(data,rate,"sync","actual")
            # A real transfer cannot occur under an idle ceiling that
            # already held before arm. Preserve power loss on stored energy.
            gate.active(dict(data,switch_idle_ns=data["arm_ns"]+19),rate,"sync","actual")
            for mark in (data["arm_ns"]+18,-160000000):
                refuse("switch idle before arm",lambda:gate.active(
                    dict(data,switch_idle_ns=mark),rate,"sync","actual"))
            refuse("SD link impossible transfer count",lambda:gate.active(
                dict(data,clock_open_ns=data["link_first_ns"]+500),rate,"sync","actual"))
            blank=dict(data,link_first_ns=0,link_last_ns=0)
            blank.update(dict.fromkeys(gate.sd_link.FIELDS,0))
            gate.active(blank,rate,"mount","actual")
            refuse("SD link absent transfer",lambda:gate.active(dict(blank,host_rises=1),rate,"mount","actual"))
            refuse("SD link coverage",lambda:gate.active(blank,rate,"mount","pg"))
            refuse("SD link coverage",lambda:gate.active(blank,rate,"write","actual"))
            for k,v,why in (
                ("link_period_min_ps",10**9//rate-500,"period"),("link_period_max_ps",10**9//rate+500,"period"),
                ("link_sample_ps",0,"uncertainty"),("link_threshold_ps",0,"uncertainty"),
                ("link_quant_ps",0,"uncertainty"),("link_skew_ps",0,"uncertainty"),
                ("link_ppm",0,"uncertainty"),("link_low_ps",10100,"clock"),("link_high_ps",10100,"clock"),
                ("link_rise_ps",9900,"clock"),("link_fall_ps",9900,"clock"),("link_fall_ps",100,"clock"),
                ("link_setup_ps",5100,"card timing"),("link_hold_ps",5100,"card timing"),
                ("link_level_uv",20000,"threshold"),("link_card_ff",9821,"load"),("link_total_ff",39821,"load"),
                ("link_total_ff",10179,"load"),("link_tx_edges",10**12,"impossible transfer count"),("link_tx_edges",0,"coverage"),("link_rx_edges",0,"missing response"),
                ("link_unresolved",1,"coverage"),("link_tod_min_ps",99,"response delay"),
                ("link_tod_max_ps",13900,"response delay"),("link_rx_setup_ps",100,"host aperture"),
                ("link_rx_hold_ps",100,"host aperture"),("link_first_ns",-40000000,"trace span"),
                ("link_last_ns",2300,"trace span"),("link_last_ns",-3999960,"trace span")):
                refuse("SD link "+why,lambda:gate.active(dict(data,**{k:v}),rate,"sync","actual"))
    def case(events):
        return dict(speed_khz=20000,stimulus='250',mode='release',trigger_nv=6780109980,events=events)
    raw=sweep(stim='250')
    gate.measure(case(raw))
    for bad,why in [(raw[1:],'fully open control'),(raw[:1]+raw[2:],'early sweep coverage'),
        (raw[:-1],'late sweep coverage'),
        ([dict(raw[0],gpio_offset_ps=-104500)]+raw[1:],'open control overlaps sweep'),
        (raw[:-1]+[dict(raw[-1],open_before_q=1)],'inconsistent open control'),(raw[:4]+raw[5:],'phase gap or duplicate'),
        (raw[:4]+raw[3:],'phase gap or duplicate'),(raw[:27]+[dict(raw[27],last_pass_ns=2189)]
          +raw[28:],'isolation deadline')]:
        refuse(why,lambda:gate.measure(case(bad)))
    def phase4(i,x):
        changed=list(raw)
        changed[i]=dict(changed[i],permission_offset_ps=x)
        return case(changed)
    gate.measure(phase4(1,-100250))
    gate.measure(phase4(0,-101501))
    refuse("inconsistent permission control",lambda:gate.measure(phase4(0,-250)))
    refuse("selector open overlaps sweep",lambda:gate.measure(phase4(0,-101500)))
    refuse("early selector coverage",lambda:gate.measure(phase4(1,-100249)))
    for x in (-5500,-3500,-3499,6000):
        refuse("selector gap or duplicate",lambda:gate.measure(phase4(26,x)))
    # Actual and typed GPIO sweeps remain complete even if the
    # measured selector chronology never reaches its late extreme.
    moved=[dict(d,permission_offset_ps=d['gpio_offset_ps']-3750)for d in raw]
    gate.measure(case(moved))
    moved[-1]["permission_offset_ps"]-=1
    refuse("late selector coverage",lambda:gate.measure(case(moved)))
    held=sample("held")
    edge=1000*(1288-124+12)+250
    gate.trial(dict(held,permission_offset_ps=edge+1),"held","actual")
    refuse("early permission withdrawal",lambda:gate.trial(dict(held,permission_offset_ps=edge),"held","actual"))
    for obsolete in (6748322504,6786341671,6775723093,6732109980,6765113119,6780109979):
        refuse('late trigger',lambda:gate.measure(dict(case(raw),trigger_nv=obsolete)))


CARD={"card010":-5000000,"card030":-5000000,"gate":450000000}


def retained(stim,rate):
    origin=0 if stim=="gate" else 303
    return dict(sample("held",stim,speed=rate),clock_sel_ns=origin,clock_open_ns=origin+15,
        clock_vil_ns=origin+68,core75_ns=origin+245,core_ns=origin+360,switch_through_ns=141000000,clear_ns=origin+388,q_ns=origin+408,
        on_ns=origin+470,bus_open_ns=origin+40,last_pass_ns=origin+40,sel4_ns=origin,sel10_ns=origin,
        od15_ns=0,gpio_offset_ps=500000000,permission_offset_ps=500003000,origin_err_ns=40,slew_floor_uv_us=1900 if stim=="card010" else 2500,
        trigger_err_uv=76 if stim=="card010" else 100,
        gate_active_uv=18000,gate_cp_low_uv=890000,gate_cp_high_uv=2010000,
        gate_mr_low_uv=890000,gate_mr_high_uv=2010000,gate_q_high_uv=2010000,
        gate_q_low_uv=440000,gate_pg_uv=390000,gate_rail_delta_uv=280000,gate_shunt_uv=350000,
        clock_supply_min_uv=3000000,gate_sink_dc_ua=2600,gate_sink_peak_ua=19900,gate_sink_err_ua=100,
        gate_slew_uv_us={"gate":0,"card010":10500,"card030":30500}[stim],
        gate_slew_err_uv_us=0 if stim=="gate" else 500,gate_cp_low_ps=600,
        gate_cp_high_ps=600,gate_mr_low_ps=1000,gate_recovery_ps=200,
        gate_d_setup_ps=700,gate_d_hold_ps=200,gate_edge_ps=2800,gate_skew_ps=100,
        gate_ack_ps=200,gate_clear_ps=39800,gate_set_ns=origin+28,gate_sink_ns=origin+108,
        gate_low_ns=499000,gate_stub_uv=290000,gate_park_ns=511000,gate_pg_return_ns=550000,
        gate_enable_ns=185000000,gate_sync_ns=4999998960,gate_time_err_ns=1000,
        gate_span_ns=5000000960,gate_early=0,gate_rebound=0,gate_mask_errors=0,
        gate_unresolved=0,gate_reset=0,gate_false_credit=0)


def card_controls():
    for rate in (10000,20000):
        for stim in CARD:
            x=retained(stim,rate)
            valid=dict(stimulus=stim,mode='held',trigger_nv=CARD[stim],speed_khz=rate,events=[x])
            gate.measure(valid)
            def changed(**changes):
                gate.measure(dict(valid,events=[dict(x,**changes)]))
            # Exercise coincidence and one ns of resolved separation on
            # both rates and all three independent card-origin stimuli.
            changed(gate_set_ns=x["arm_ns"]+13)
            low=x["clock_open_ns"]-12
            changed(gate_low_ns=low,host_rises=0)
            refuse("clock rises while parked",lambda:changed(gate_low_ns=low,host_rises=1))
            changed(gate_low_ns=low+1,host_rises=1)
            changed(gate_low_ns=x["link_last_ns"]+13)
            for field,value,why in (
                    ("gate_set_ns",x["arm_ns"]+12,"veto latency"),
                    ("gate_set_ns",-160000000,"veto latency"),
                    ("gate_low_ns",x["link_last_ns"]+12,"veto MCU withdrawal"),
                    ("gate_low_ns",-5000000,"veto MCU withdrawal")):
                refuse(why,lambda:changed(**{field:value}))
            # Opposite rail polarity matters for both same-clock extrema.
            changed(logic_max_uv=3150000)
            refuse("veto rail mismatch",lambda:changed(logic_max_uv=3149999))
            reverse=dict(clock_supply_max_uv=3450000,clk_over_uv=150000)
            changed(clock_supply_min_uv=x["logic_min_uv"]+300000,**reverse)
            refuse("veto rail mismatch",lambda:changed(
                clock_supply_min_uv=x["logic_min_uv"]+300001,**reverse))
            # Independent lower limits at 250 ppm. Count one truncated
            # microsecond per contact deadline and one ms for millis().
            # The old 182 ms synthetic target met 180 ms but cannot fit
            # both physical deadlines in the issued worker.
            enable=x["q_ns"]+500000+(183952000500-6250)//1000-1000+1
            changed(gate_enable_ns=enable)
            for t in (182000000,enable-1):
                refuse("veto worker rearm",lambda:changed(gate_enable_ns=t))
            # Separate Fraction result including 1,353 wire periods.
            from fractions import Fraction
            wire=Fraction(1353*10**9,321600)
            elapsed=Fraction(111072125025,100)+wire
            assert int(elapsed)==1114928339
            first=x["gate_enable_ns"]+int(elapsed)-2000+1
            changed(gate_sync_ns=first)
            for t in (x["gate_enable_ns"]+110002000,x["gate_enable_ns"]+1110721250-2000+1,first-1):
                refuse("veto worker sync",lambda:changed(gate_sync_ns=t))
            for field,error in (("off_until_ns",6),("switch_through_ns",12),("gate_park_ns",6)):
                limit=x["gate_sync_ns"]-x["gate_time_err_ns"]-error
                extra=dict(through_ns=x["gate_span_ns"]+1000000)
                changed(**extra,**{field:limit-998750251})
                refuse("veto header timer",lambda:changed(**extra,**{field:limit-998750250}))
                for val in (limit,x["gate_sync_ns"]+500000):
                    refuse("veto recovery overlap",lambda:changed(**extra,**{field:val}))
            floor=x["clock_open_ns"]+25000-18
            gate.measure(dict(valid,events=[dict(x,switch_idle_ns=floor)]))
            refuse("switch extinction",lambda:gate.measure(
                dict(valid,events=[dict(x,switch_idle_ns=floor+1)])))
            refuse('late trigger',lambda:gate.measure(dict(valid,trigger_nv=CARD[stim]-1)))
            if stim!='gate':
                cap=1900 if stim=="card010" else 5700
                def trigger(slope,uncertainty):
                    return gate.measure(dict(valid,events=[dict(x,slew_floor_uv_us=slope,trigger_err_uv=uncertainty)]))
                trigger(cap,cap//25)
                refuse("trigger uncertainty",lambda:trigger(cap,cap//25+1))
                refuse("veto differential slew",lambda:trigger(cap+1,cap//25))
                if stim=="card010":
                    refuse("veto differential slew",lambda:trigger(2500,100))
            for k,value,why in (
                 ("gate_sink_dc_ua",2601,"veto shunt current"),("gate_sink_peak_ua",19901,"veto shunt current"),
                 ("gate_sink_peak_ua",24901,"veto shunt current"),("gate_sink_err_ua",0,"veto shunt current"),
                 ("gate_active_uv",17999,"veto logic levels"),("gate_cp_high_uv",2009999,"veto logic levels"),
                 ("gate_q_high_uv",2009999,"veto logic levels"),("gate_q_high_uv",1209999,"veto logic levels"),("gate_q_low_uv",440001,"veto logic levels"),
                 ("gate_mr_high_uv",2009999,"veto logic levels"),("gate_mr_low_uv",890001,"veto logic levels"),
                 ("gate_cp_low_uv",890001,"veto logic levels"),("gate_pg_uv",390001,"veto PG and shunt"),("gate_pg_uv",769013,"veto PG and shunt"),
                 ("gate_shunt_uv",350001,"veto PG and shunt"),("gate_shunt_uv",440001,"veto PG and shunt"),("gate_rail_delta_uv",280001,"veto rail mismatch"),
                 ("gate_cp_low_ps",599,"veto capture aperture"),("gate_cp_high_ps",599,"veto capture aperture"),
                 ("gate_mr_low_ps",999,"veto capture aperture"),("gate_d_setup_ps",699,"veto capture aperture"),
                 ("gate_d_hold_ps",199,"veto capture aperture"),("gate_recovery_ps",199,"veto capture aperture"),
                 ("gate_skew_ps",0,"veto capture aperture"),("gate_edge_ps",2801,"veto capture aperture"),
                 ("gate_ack_ps",199,"veto clear timing"),("gate_clear_ps",39801,"veto clear timing"),
                 ("gate_set_ns",x["gate_set_ns"]+1,"veto latency"),
                 ("gate_sink_ns",x["gate_sink_ns"]+1,"veto latency"),
                 ("clear_ns",x["clear_ns"]+1,"veto latency"),
                 ("on_ns",x["clock_sel_ns"]+489,"veto latency"),
                 ("bus_open_ns",755,"veto signal isolation"),
                 ("gate_low_ns",501500,"veto MCU withdrawal"),("gate_park_ns",502000,"veto MCU withdrawal"),
                 ("gate_stub_uv",290001,"veto MCU withdrawal"),
                 ("gate_pg_return_ns",490001,"veto automatic recovery"),
                 ("gate_enable_ns",180000000,"veto automatic recovery"),
                 ("gate_time_err_ns",0,"veto automatic recovery"),
                 ("gate_sync_ns",4999998961,"veto automatic recovery"),
                 ("gate_span_ns",5000000959,"veto automatic recovery"),
                 *((k,1,"veto mask or continuity")for k in ("gate_early","gate_mask_errors","gate_unresolved",
                    "gate_reset","gate_false_credit","gate_rebound")),
                 ("gate_slew_err_uv_us",501,"forced gate origin" if stim=="gate" else "veto slew coverage")):
                refuse(why,lambda:gate.measure(dict(valid,events=[dict(x,**{k:value})])))


def rows(path):
    with path.open('w') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow(prep.HEAD)
        for j,phase in enumerate(PHASES):
            rates=(10000,20000)
            plan=[(rates[j%2],'actual',m)for m in ('held','release')]
            if phase=='mount':
                plan.extend((hz,wave,mode)for hz in rates for wave in PROFILE for mode in ('held','release'))
                plan.extend((hz,wave,'held')for hz in rates for wave in CARD)
            for i,(hz,stim,mode) in enumerate(plan):
                name=f'{phase}-{i}.raw'
                (path.parent/name).write_text('synthetic '+name)
                for r in ([retained(stim,hz)]if stim in CARD else sweep(mode,stim,hz)):
                    if stim in ('100','250','020','20225'):
                        r.update(clk_open_high=int(stim=='100'),host_rises=99 if hz==10000 else 198)
                    if stim in ('020','20225'):
                        r.update(host_turn=1 if stim=='020' else -1,
                                 turn_begin_ps=-4970,turn_end_ps=4770,turn_err_ps=130)
                    w.writerow([phase,i,name,hz,stim,mode,CARD.get(stim,0 if stim=='pg' else 6780109980),
                                *[r.get(k,'')for k in prep.HEAD[7:]]])


def physical(root):
    card_controls()
    src=root/'instrument'
    src.mkdir()
    run=src/'run.json'
    meta=dict({k:'dry-'+k for k in gate.BIND},artifacts=dict(interruption_review=dict(
        acquisition_id='a'*32)))
    run.write_text(json.dumps(meta))
    dest=root/'vault'
    table=src/'events.csv'
    rows(table)
    result=prep.stage(run,table,dest)
    assert len(list(dest.glob('*.scope')))==42
    assert len(list(dest.glob('*.owner.json')))==42
    indices=json.loads((dest/'indices.json').read_text())
    assert result==indices
    rows_in=[dict(phase=k,t_us='0',interlock_index=result[k])for k in PHASES]
    os.environ['GR86_A08_RAW']=str(dest)
    os.environ['GR86_I05_CUSTODY']=str(root/'ledger')
    gate.verify(meta,src,rows_in)
    refuse('fresh directory required',lambda:prep.stage(run,table,dest))
    for key in gate.BIND:
        refuse('unit or acquisition',lambda:gate.verify(dict(meta,**{key:'other'}),src,rows_in))
    refuse('phase order',lambda:gate.verify(meta,src,rows_in[:1]*2))
    refuse('phase coverage',lambda:gate.verify(meta,src,rows_in[:1]))
    index=indices['mount']
    witness=dest/(index+'.json')
    data=witness.read_bytes()
    doc=json.loads(data)
    first=doc['cases'][0]['raw_sha256']
    scope=dest/(first+'.scope')
    owner=dest/(first+'.owner.json')
    def test():
        gate.verify(meta,src,rows_in)
    for path,why in ((witness,'index digest'),(scope,'waveform digest')):
        old=path.read_bytes()
        path.write_bytes(old+b' ')
        refuse(why,test)
        path.write_bytes(old)
    old=owner.read_bytes()
    owner.write_text(json.dumps(dict(index=index,slot=1)))
    refuse('scope owner',test)
    owner.write_text('{"index":"a","index":"b"}')
    refuse('duplicate property',test)
    owner.write_bytes(old)
    linked=scope.with_suffix('.alias')
    os.link(scope,linked)
    refuse('empty or linked raw data',test)
    scope.unlink()
    scope.symlink_to(linked)
    refuse('raw file missing or linked',test)
    scope.unlink()
    refuse('raw file missing or linked',test)
    linked.rename(scope)
    test()
    original=table.read_text()
    for case,why in [(original.replace('mount-1.raw','mount-0.raw'),'slot or file'),
                     (original.replace('mount-1.raw','../mount.raw'),'slot or file'),
                     (original.replace('mount,0,','mount,1,',1),'slot or file'),
                     (original.replace('mount,0,','sync,0,',1),'phase order'),
                     (original.replace('10000,020','10000,100'),'case order'),
                     (original.replace('mount,0,mount-0.raw,10000','mount,0,mount-0.raw,20000'),'case order')]:
        table.write_text(case)
        refuse(why,lambda:prep.stage(run,table,root/'failed'))
        assert not (root/'failed').exists()
    # Recreate authentic index, per-slot ownership and waveform digests.
    # Stopped-host and high-CLK records on separate rows are insufficient.
    for speed,minimum,over in (('10000',99,102),('20000',198,202)):
        for mode in ('held','release'):
            for update,why in [
                (dict(host_rises=minimum-1),'no high clock opening under drive'),
                (dict(clk_open_high=0),'no high clock opening under drive'),
                (dict(host_rises=over),'host clock count'),
                (dict(socket_extra=1),'late socket clock'),
                (dict(socket_unresolved=1),'late socket clock'),
                (dict(link_hold_ps=5100),'SD link card timing'),
                (dict(link_rx_hold_ps=100),'SD link host aperture'),
                (dict(link_tod_max_ps=13900),'SD link response delay'),
                (dict(link_unresolved=1),'SD link coverage') ]:
                with table.open('w') as f:
                    w=csv.DictWriter(f,prep.HEAD,lineterminator='\n')
                    w.writeheader()
                    for row in csv.DictReader(original.splitlines()):
                        if row['speed_khz']==speed and row['mode']==mode and row['stimulus']=='100':
                            row.update(update)
                        w.writerow(row)
                refuse(why,lambda:prep.stage(run,table,root/'failed'))
                assert not (root/'failed').exists()
            for stim in ('250','020','20225'):
                with table.open('w') as f:
                    w=csv.DictWriter(f,prep.HEAD,lineterminator='\n')
                    w.writeheader()
                    for row in csv.DictReader(original.splitlines()):
                        if row['speed_khz']==speed and row['mode']==mode and row['stimulus']==stim:
                            row.update(host_rises=minimum-1)
                        w.writerow(row)
                refuse('missing clock handoff polarity',lambda:prep.stage(run,table,root/'failed'))
                assert not (root/'failed').exists()
    table.write_text(original)
    (src/'mount-1.raw').write_bytes((src/'mount-0.raw').read_bytes())
    refuse('repeated capture',lambda:prep.stage(run,table,root/'failed'))
    print('PASS 24 isolation profiles and 12 actual phase records, six card-side controls, scope provenance and terminal clearance')


if __name__=='__main__':
    if not __debug__:raise SystemExit('Assertions required')
    checks()
    with tempfile.TemporaryDirectory() as tmp:physical(Path(tmp).resolve())
    print('PASS',count,'independent interlock refusals. Synthetic HOLD.')
    import charge_gate_trial
    charge_gate_trial.run()
    import fuse_trial
    fuse_trial.run()
    import oil_trial
    oil_trial.run()
