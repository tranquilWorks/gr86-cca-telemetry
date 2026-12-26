"""A03 synthetic boundary checks independent of the station record generator."""
from decimal import Decimal as D
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'operator'))
import rails


def fixture():
    # Distinct endpoints, at the minimum and maximum permitted load,
    # reserve and timing edges. No physical result is inferred.
    return dict(
        r415_min_mohm=3090,r415_max_mohm=3610,r415_error_mohm=90,
        c408_min_nf=7800,c408_max_nf=34220,c408_error_nf=100,
        c411_min_nf=7950,c411_max_nf=34070,c411_error_nf=250,
        c408_path_uohm=119900,c411_path_uohm=179900,gps_path_error_uohm=100,
        gps_sense_ns=20000000,gps_pg_ns=200100000,gps_raw_ns=200200000,
        gps_first_ns=200200004,gps_valid_ns=200200096,
        gps_epoch_error_ns=100000,gps_skew_ns=2,
        gps_hold_uv=290000,gps_peak_uv=3450000,gps_input_uv=2710000,
        gps_input_1500_uv=4610000,gps_input_2000_uv=4610000,gps_error_uv=10000,
        gps_recover_ns=1499999,gps_recover_error_ns=1,
        gps_excess_end_ns=1600000,gps_window_ns=3600022,gps_probe_error_ns=11,gps_spikes=0,
        gps_peak_ua=490000,gps_100ns_ua=488000,gps_1us_ua=190000,
        gps_peak_error_ua=10000,r415_peak_ua=575000,r415_error_ua=6000,
        r128_peak_ua=928500,r128_error_ua=1500,c409_start_nc=27220,
        c409_error_nc=500,gps_injection_na=2250,gps_injection_error_na=50,
        gps_orphan_ns=19996,gps_orphan_error_ns=2,gps_lift_uv=29500,gps_lift_error_uv=500,
        gps_gate_load_ff=49500,gps_gate_error_ff=500)


def run():
    g=fixture()
    assert set(g)==set(rails.GATE)
    zero={k:0 for k in g}
    count=0
    def refuse(why,fn,*args):
        nonlocal count
        try:fn(*args)
        except ValueError as exc:
            assert str(exc)==why,(why,str(exc))
            count+=1
        else:raise AssertionError((why,"incorrect acceptance"))

    def startup(extra):
        state={"tail":(0,0,0,D("1.55"),D("7.282"),D(".05"))}
        rails.charge_start(g|extra,state,D("-2.01"),D(-2),D(-2),D(".01"),0,0,0,0,0,0,0)
        return state

    def window(state,a,b,vin=5,en=3,hi=D("3.43")):
        rails.charge_start(zero,state,a,b,D(-2),D(".01"),vin,vin,en,en,hi,hi,0)

    # Traverse both independent threshold orders. Reproduce one-ns
    # signed misses on both edges of the supervisor and U406 guard.
    for delay in (180200000,244000000,419800000):
        raw=20000000+delay
        for offset in (-25000,0,25000):
            last=max(raw,raw+offset)
            edges=dict(gps_pg_ns=raw+offset,gps_raw_ns=raw,gps_first_ns=last+4,gps_valid_ns=last+96)
            state=startup(edges)
            refuse("GNSS gate order",startup,edges|dict(gps_first_ns=last+3))
            refuse("GNSS gate order",startup,edges|dict(gps_valid_ns=last+97))
            early,late,steady,*_=state["gate"]
            step=D(".001")
            window(state,early-step,early,en=D(".29"),hi=0)
            refuse("GNSS early charge",window,state,early-step,early,5,D(".290001"),0)
            window(state,late,late+step,D("2.71"),D("2.01"))
            refuse("GNSS startup interval",window,state,late,late+step,5,D("2.009999"))
            refuse("GNSS pulse mismatch",window,state,late,late+step,5,D("3.470001"))
            window(state,steady,steady+step,D("4.61"))
            refuse("GNSS charge interval",window,state,steady,steady+step,D("4.609999"))
            refuse("GNSS coarse startup",window,state,early,early+step+D(".000000001"))
    for delta in (-1,1):
        raw=20000000+((180200000-1)if delta<0 else (419800000+1))
        refuse("GNSS delayed reset",startup,dict(gps_raw_ns=raw,gps_first_ns=raw+4,gps_valid_ns=raw+96))

    # Challenge each error field separately, including an apparent exact
    # measurement and values unsuitable for unit conversion.
    for name in [k for k in g if "_error_" in k or k=="gps_skew_ns"]:
        for value in (0,"NaN","-Infinity"):
            try:startup({name:value})
            except ValueError:count+=1
            else:raise AssertionError((name,value))
    # Retain the former pulse and loading hazards even after the repair.
    for why,extra in (
        ("C408 installed capacitance",dict(c408_min_nf=1000)),
        ("C411 installed capacitance",dict(c411_max_nf=34500)),
        ("R415 installed resistance",dict(r415_min_mohm=2970)),
        ("GNSS reservoir paths",dict(c408_path_uohm=2099)),
        ("GNSS gate loading",dict(gps_gate_load_ff=49501)),
        ("GNSS gate loading",dict(gps_injection_na=2850)),
        ("GNSS gate loading",dict(gps_injection_na=2251)),
        ("GNSS passive shutdown",dict(gps_orphan_ns=19997)),
        ("GNSS passive shutdown",dict(gps_orphan_ns=4)),
        ("GNSS passive shutdown",dict(gps_orphan_error_ns=0)),
        ("GNSS passive shutdown",dict(gps_lift_error_uv=0)),
        ("GNSS passive shutdown",dict(gps_lift_uv=29501)),
        ("GNSS input pulse",dict(gps_recover_ns=2000000)),
        ("GNSS 1.5 ms review hold",dict(gps_recover_ns=1500000)),
        ("GNSS output peak",dict(gps_peak_ua=490001)),
        ("GNSS output charge",dict(c409_start_nc=27221)),
        ("GNSS total peak",dict(r128_peak_ua=928501))):
        refuse(why,startup,extra)

    # A 500 µV ground-lift uncertainty used to override the independent
    # 10 mV VIN uncertainty. Keep the source physically consistent, so
    # the separate R415 peak control cannot hide the one-µV misses.
    for lift in (500,14999):
        probe=dict(gps_lift_error_uv=lift,gps_lift_uv=30000-lift)
        startup(probe)
        for key,point,reason in (
            ("gps_input_uv",2709999,"GNSS input pulse"),
            ("gps_input_1500_uv",4609999,"GNSS 1.5 ms review hold"),
            ("gps_input_2000_uv",4609999,"GNSS input pulse"),
            ("gps_input_1500_uv",5690001,"GNSS input pulse"),
            ("gps_input_2000_uv",5690001,"GNSS input pulse")):
            refuse(reason,startup,probe|{key:point})
        startup(probe|dict(gps_input_1500_uv=5690000,gps_input_2000_uv=5690000))

    # A pulse starting 1.5 ms after the activation can leave both point
    # samples above 4.60 V and still invalidate the sustained recovery.
    # Repeat on a full bin and on the earlier suffix including that bin.
    intersample=D("3.667561")
    late_gate=startup({})
    t=late_gate["gate"][1]+D(".0015")
    window(late_gate,t,t+D(".0004"),D("4.61"))
    refuse("GNSS late charge dip",window,late_gate,t,t+D(".0004"),intersample)
    refuse("GNSS 1.5 ms review hold",startup,{"gps_input_1500_uv":3667561})
    refuse("GNSS recovery order",startup,{"gps_input_1500_uv":4610001})
    for bad in (dict(gps_window_ns=3600021),dict(gps_excess_end_ns=1600001),
                dict(gps_excess_end_ns=22),dict(gps_window_ns=2000000000)):
        refuse("GNSS late tail coverage",startup,bad)
    refuse("GNSS coarse startup",window,late_gate,t+D(".0005"),t+D(".001500001"))
    startup(dict(gps_excess_end_ns=23,gps_window_ns=2000045))

    # An independent PG-only withdrawal does not invent a RAW fall.
    # When RAW does lead the drop, the first possible crossing owns the
    # original no-credit deadline, including the bin that first crosses it.
    raw=dict(raw_fell=0,raw_edge_us=0,pg_edge_us=0,en_edge_us=0,edge_error_us=".1",
             c409_min_uF="1.55",c409_max_uF="7.282",c409_error_uF=".05",
             c409_esr_ohm=".19",c409_esr_error_ohm=".01",c407_esr_ohm=".79",c407_esr_error_ohm=".01",
             c406_measured_max_nF=155,c406_error_nF=1,r413_ohm=180,r413_error_ohm=9,
             r414_kohm=1000,r414_error_kohm=33,u405_source_max_uA=".21",
             u405_source_error_uA=".05",other_sink_max_uA="3.9",other_sink_error_uA=".1")
    assert rails.charger_tail(raw,{},D(0),D(".009"))==D("-.0000001")
    for name in ("raw_edge_us","pg_edge_us","en_edge_us"):
        cut=raw|dict(raw_fell=1)|{name:"-5000"}
        assert rails.charger_tail(cut,{},D(0),D(".0049999"))==D("-.0050001")
        refuse("U405 residual source",rails.charger_tail,cut,{},D(0),D(".004999901"))
        refuse("GNSS disable timing",rails.charger_tail,cut|{name:"-9999.8001"},{},D(0),D(".01"))
    print("PASS",count,"independent charger refusals and 9 ordered U406 release paths. Synthetic HOLD.")


if __name__=="__main__":
    if not __debug__:raise SystemExit("Assertions required")
    run()
