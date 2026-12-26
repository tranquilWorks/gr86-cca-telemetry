"""A07 first pressure witness. Read-only review of installed and environmental captures."""
from hashlib import sha256
from pathlib import Path
import argparse
import json
import os
import re
import tempfile

from interlock import BIND, digest, read, unique, vault

PROFILES=("cold","hot","warm","slow","installed")
PINS=("J701","J702","J703","J704")
PULSES=("up_100ns","down_100ns","up_1us","down_1us")
FLAGS=("pressure_before_f1 f1_origin physical_shutdown unbroken_boot true_cold_or_warm "
       "synchronous_clocks latency_bounded no_command_backlog nonintrusive_fixtures "
       "calibrated load_and_harness station_restored no_sampling_faults "
       "trip_visibility no_clip no_missing_samples dispatch_independent "
       "no_sd_restart_on_port no_oil_restart_on_sd no_phantom_with_flt_high "
       "rate_readback all_pins_signed all_pulses_signed "
       "common_return_reversal separated_return_pressure precharged_and_remote "
       "full_shutdown_trace restart_trace actual_oil_returns supply_and_clamps full_cadence paired_adc_loads").split()
FIELDS=("first_ns last_ns edge_ns skew_ns drift_ppm high_ns ramp_start_ns ramp_end_ns "
        "flt_ns ask_ns answer_ns recovered_ns fault_ns fault_seen_ns sd_disabled_ns restored_ns "
        "gate_off_ns gate_high_uv gate_low_uv gate_rise_margin_ns gate_pf gate_err_pf "
        "logic_rise_ns fault_pf fault_err_pf shdn_mv_per_us "
        "fresh_nf life_nf cap_err_nf cold_uv current_min_na current_max_na current_err_na "
        "static_ua static_err_ua c507_ua inrush_ua aged_ua sensor_peak_ua peak_err_ua "
        "sensor_low_uv sensor_high_uv board_low_uv board_high_uv "
        "remote_low_uv remote_high_uv drop_uv excitation_err_uv pin_err_uv residual_err_uv "
        "pressure_mpsi pressure_err_mpsi ambient_mc temp_err_mc "
        "missing clipped false_valid faults extra_resets stale ambiguous").split()
PORT=("effective_nf error_nf load_ua load_err_ua rise_ns rise_err_ns low_uv high_uv error_uv").split()
FIRST=(r"Oil first boot=([A-F0-9]{16}) cal=([A-F0-9]{8}) rate=([1-9][0-9]{1,3}) "
       r"psi10=(0|[1-9][0-9]{0,3}) ref_us=([1-9][0-9]{0,18}) sig_us=([1-9][0-9]{0,18}) "
       r"calc_us=([1-9][0-9]{0,18}) done_us=([1-9][0-9]{0,18}) now_us=([1-9][0-9]{0,18})")


def check(ok,why):
    if not ok:
        raise ValueError("A07 oil "+why)


def numerics(d,keys):
    check(type(d) is dict and d.keys()==set(keys)
          and all(type(v) is int and abs(v)<=10**15 for v in d.values()),"integer measurements")


def bind(meta,token,proof):
    # The unedited begin+finish transcript is the acquisition anchor. Its
    # nonce pair is already authenticated by phase.verify and the traveler.
    original={k:proof[k] for k in ("context","begin","finish")}
    canonical=json.dumps(original,sort_keys=True,separators=(",",":"),allow_nan=False)
    check(re.fullmatch("[0-9a-f]{32}",token) and int(token,16),"acquisition ID")
    return dict({k:meta[k] for k in (*BIND,"calibration_crc","calibration_sha256",
                "run_id","utc_date","installed_boot","harness","media")},
                acquisition_id=token,step="A07",phase=sha256(canonical.encode()).hexdigest())


def host(window,serial,boot,crc):
    d=window["values"]
    match=re.fullmatch(FIRST,window["uart"])
    check(match and match[1]==boot and match[2]==crc,"boot or calibration witness")
    rate,psi,ref,sig,calc,done,current=map(int,match.groups()[2:])
    check(10<=rate<=2000 and (window["profile"]!="slow" or rate==2000),"rate")
    pressure,u=d["pressure_mpsi"],d["pressure_err_mpsi"]
    check(0<u and u<=pressure<=150000-u and psi<=1500
          and abs(pressure-psi*100)+u<=serial,"calibrated pressure")
    check(ref!=sig and max(ref,sig)<calc<=done<current and calc-sig<=10000 and calc-ref<=25000,
          "stale conversion")
    # The request cannot have been accepted before its first RX edge, nor
    # the sample timer read after its line went out. Propagate clock drift
    # and one full microsecond of quantisation outwards, using integers.
    ask,end=d["ask_ns"],d["answer_ns"]
    drift=d["drift_ppm"]
    edge=d["edge_ns"]+d["skew_ns"]
    check(0<drift<1000000 and d["flt_ns"]+2*edge<ask<end-2*edge
          and end+2*edge<d["last_ns"],"UART interval")
    def dt(us,sign):
        # Cover either elapsed-time error or frequency error in ppm.
        # Of the two, a slow oscillator gives the larger upper bound.
        delta=current-us+sign
        if sign>0:
            rate=1000000-drift
            return (delta*10**9+rate-1)//rate
        return delta*(1000000-drift)//1000
    # Relative readings alone also fit a stale boot with every timer
    # shifted by the same amount. This capture starts at first F1.
    check(ask-edge-dt(0,1)>0,"boot predates first power")
    earliest=ask-edge-dt(min(sig,ref),1)
    last=end+edge-dt(done,-1)
    check(earliest>d["flt_ns"]+edge and end+edge-dt(sig,-1)<=last,
          "before valid excitation")
    check(last<=3000000000,"three second F1 deadline")
    check(last-(d["flt_ns"]-edge)<=180000000,"valid to dispatch")


def port_steps(steps):
    check(type(steps) is dict and steps.keys()==set(PINS),"port coverage")
    for pin in PINS:
        ports=steps[pin]
        check(type(ports) is dict and ports.keys()==set(PULSES),"pulse coverage")
        for label,d in ports.items():
            numerics(d,PORT)
            u=d["error_nf"]
            check(0<u and 350+u<=d["effective_nf"]<=1470-u,"socket bypass")
            # Separate switch directions. Sign is recorded by the pulse name.
            t,e=d["rise_ns"],d["rise_err_ns"]
            width=100 if label.endswith("100ns") else 1000
            # Each slew must be witnessed. A fast edge cannot substitute
            # for the distinct longer stimulus in the same acquisition.
            check(0<e<t and 5*(t-e)>=4*width and t+e<=width,"load edge")
            i=d["load_err_ua"]
            check(0<i<d["load_ua"] and d["load_ua"]-i>=75000,"load step")
            v=d["error_uv"]
            check(0<v and 4900000+v<=d["low_uv"]<=d["high_uv"]<=5100000-v,
                  "socket excitation")


def startup(d):
    numerics(d,FIELDS)
    check(all(d[k]==0 for k in ("missing","clipped","false_valid","faults","extra_resets",
                                "stale","ambiguous")),"invalid observations")
    e=d["edge_ns"]+d["skew_ns"]
    check(min(d["edge_ns"],d["skew_ns"])>0 and d["first_ns"]+e<0,"time uncertainty")
    n=d["cap_err_nf"]
    check(0<n and 11200+n<=d["fresh_nf"]<=18400-n and 9400+n<=d["life_nf"]<=18400-n,
          "C501 C533 effective")
    v=d["residual_err_uv"]
    check(v>0 and abs(d["cold_uv"])+v<=3900,"warm prebias")
    u=d["current_err_na"]
    check(0<u and 3750+u<=d["current_min_na"]<=d["current_max_na"]<=5550-u,"dVdT current")
    u=d["static_err_ua"]
    check(0<u and u<=d["c507_ua"]<=min(300-u,d["static_ua"]) and d["static_ua"]+u<=850,
          "static load")
    check(0<d["peak_err_ua"]<d["inrush_ua"] and d["inrush_ua"]+d["peak_err_ua"]<=79000 and
          d["peak_err_ua"]<d["aged_ua"]<=80000-d["peak_err_ua"] and
          d["peak_err_ua"]<d["sensor_peak_ua"]<=85000-d["peak_err_ua"],
          "port inrush")
    t,r,s,f=(d[k] for k in ("high_ns","ramp_start_ns","ramp_end_ns","flt_ns"))
    check(0<t-e and t+e<=930000000,"F1 to excitation")
    check(t+2*e<r and r-t+2*e<=320460000 and r+2*e<s and s-r+2*e<=1063971930,
          "port ramp")
    check(s+2*e<f and f-s+2*e<=442650000 and f+e<=2757082000,"FLT release")
    v=d["pin_err_uv"]
    check(v>0 and 1000000+v<=d["gate_high_uv"]<=4000000-v
          and -300000+v<=d["gate_low_uv"]<=400000-v
          and d["gate_rise_margin_ns"]-2*e>=0 and -d["last_ns"]<d["gate_off_ns"]<=5000-2*e,
          "SHDN timing")
    check(0<d["logic_rise_ns"]<=3000-2*e and d["shdn_mv_per_us"]>0,"FLT edge")
    for node in ("fault","gate"):
        c,u=d[node+"_pf"],d[node+"_err_pf"]
        check(0<u<c and c+u<=100,"fixture capacitance")
    v=d["excitation_err_uv"]
    for node in ("sensor","board","remote"):
        low,high=(4750000,5250000) if node=="remote" else (4900000,5100000)
        check(v>0 and low+v<=d[node+"_low_uv"]<=d[node+"_high_uv"]<=high-v,
              "excitation envelope")
    check(0<=d["drop_uv"]<=95000-2*v,"harness drop")
    bad,seen,recovery,sd=(d[k] for k in ("fault_ns","fault_seen_ns","recovered_ns","sd_disabled_ns"))
    check(d["answer_ns"]+2*e<bad and bad+2*e<=seen and seen-bad+2*e<=5000000
          and seen+2*e<sd and sd+2*e<d["restored_ns"]<recovery-2*e
          and recovery-d["restored_ns"]+2*e<=3000000000 and recovery+2*e<d["last_ns"],
          "stimulus sequence")


def protection(d,span_ns):
    numerics(d,LIMITS)
    e=d["voltage_err_uv"]
    check(e>0 and d["uvlo_uv"]+150000+2*e<=d["valid_low_uv"]<=d["valid_high_uv"]
          <=d["ovp_uv"]-150000-2*e and 0<d["uvlo_uv"]<d["ovp_uv"],"UVLO OVP")
    check(d["rtn_uv"]>=0 and d["rtn_uv"]+e<=50000,"private RTN")
    check(0<d["sink_err_ua"]<d["dvdt_peak_ua"]<=10000-d["sink_err_ua"],"dVdT discharge")
    # Programmed stresses are nominal stimuli. Check that the measured
    # stimulus agrees within its own uncertainty. Apply the rail and current
    # limits to the complete traces, with independent signs for each pin.
    check(d["sender_set_uv"]==5300000 and d["reversal_set_uv"]==100000
          and d["bias_set_na"]==1000,"U502 test settings")
    # The nominal disturbance must remain distinguishable from both
    # a service stimulus and a stationary return at zero.
    check(0<e<50000 and d["sender_uv"]-e>5250000 and abs(d["sender_uv"]-5300000)<=e
          and d["before_uv"]+e<0<d["after_uv"]-e
          and abs(d["before_uv"]+50000)<=e and abs(d["after_uv"]-50000)<=e,
          "U502 return reversal")
    b=d["bias_err_na"]
    check(0<b<1000 and all(abs(d["bias"+pin+"_"+sign+"_na"])>b
          and abs(d["bias"+pin+"_"+sign+"_na"]-target)<=b
          for pin in ("3","5") for sign,target in (("pos",1000),("neg",-1000))),
          "U502 forced input")
    # All three runs include the complete sensor conversion cadence. Track
    # the smallest deliberate pre-acquisition dwell and largest absolute
    # rail change between paired apertures, independently per ADC load.
    u,t=d["sample_err_uv"],d["settle_err_ns"]
    for case in ("nominal","plus","minus"):
        check(t>0 and 10000000+2*t<=d[case+"_dwell_ns"]<=span_ns-2*t,"stimulus dwell")
        check(u>0 and 0<=d[case+"_span_uv"]<=1000-2*u,"excitation skew")
    # At the simultaneous lowest VDD sample the pin voltage is at
    # least the pin minimum and at most VDD + max(pin - VDD). Reject
    # extrema that cannot coexist even with the most favorable signs
    # of the three independent measurement errors.
    tail=d["supply_min_uv"]
    check(tail+e<=400000,"U502 supply tail")
    for pin in ("2","3","5","6"):
        check(d["low"+pin+"_uv"]-e>=-300000 and d["over"+pin+"_uv"]+e<=300000,
              "U502 voltage")
        check(d["low"+pin+"_uv"]-e<=tail+2*e+d["over"+pin+"_uv"],
              "U502 extrema")
        # A measured signed peak at the actual pin remains the acceptance
        # witness. A calculated slew-only screen does not qualify a hard short.
        check(0<d["clamp_err_ua"]<d["peak"+pin+"_ua"]<=1000-d["clamp_err_ua"],
              "U502 input current")
    check(0<d["shutdown_uv_ms"] and 0<d["shutdown_err_uv_ms"],"U502 slew")


LIMITS=("uvlo_uv ovp_uv valid_low_uv valid_high_uv voltage_err_uv rtn_uv sink_err_ua "
        "dvdt_peak_ua low2_uv low3_uv low5_uv low6_uv over2_uv over3_uv over5_uv over6_uv "
        "supply_min_uv sample_err_uv settle_err_ns nominal_dwell_ns plus_dwell_ns minus_dwell_ns "
        "nominal_span_uv plus_span_uv minus_span_uv "
        "peak2_ua peak3_ua peak5_ua peak6_ua sender_set_uv reversal_set_uv bias_set_na "
        "sender_uv before_uv after_uv bias_err_na bias3_pos_na bias3_neg_na bias5_pos_na bias5_neg_na "
        "clamp_err_ua shutdown_uv_ms shutdown_err_uv_ms").split()


def challenge(meta,token,profile):
    return sha256((meta["serial"]+"|"+meta["run_id"]+"|"+token+"|"+profile).encode()).hexdigest()[:16].upper()


def verify_index(root,meta,token,proof,station,foreign=(),deployment=None):
    from decimal import Decimal
    key=proof.get("oil_index")
    check(digest(key),"missing waveform index")
    doc=read(root,key+".json",key)
    check(type(doc) is dict and doc.keys()=={"identity","profiles"}
          and doc["identity"]==bind(meta,token,proof),"identity")
    w=doc["profiles"]
    check(type(w) is list and len(w)==len(PROFILES),"profile count")
    boots={station["before_boot"],station["after_boot"],*foreign}
    extra=set()
    seen=set()
    for label,row in zip(PROFILES,w):
        check(type(row) is dict and set(row)=={"profile","boot","uart","scope","checks",
              "values","protection","steps"} and row["profile"]==label,"coverage")
        f=row["checks"]
        check(type(f) is dict and set(f)==set(FLAGS) and all(x is True for x in f.values()),"coverage")
        h=row["scope"]
        check(digest(h) and h not in seen,"duplicate or missing waveform")
        seen.add(h)
        read(root,h+".scope",h,True)
        mac=int.from_bytes(bytes.fromhex(meta["unit"].replace(":","")),"little")
        nonce=(proof["begin"]["command"].split()[-1] if label=="installed"
               else challenge(meta,token,label))
        response=re.fullmatch(r"BOOT "+nonce+f" {mac:016X} ([0-9A-F]{{16}})",row["boot"])
        check(response and int(response[1],16) and
              ((label=="installed")== (response[1]==meta["installed_boot"])),"boot binding")
        boot=response[1]
        check(boot not in boots,"boot replay")
        boots.add(boot)
        if label!="installed":
            extra.add(boot)
        else:
            check(row["boot"]==proof["begin"]["reply"].strip(),"phase mismatch")
        d=row["values"]
        startup(d)
        span=d["last_ns"]-d["first_ns"]-2*(d["edge_ns"]+d["skew_ns"])
        protection(row["protection"],span)
        v=row["protection"]
        check(abs(d["sensor_low_uv"]-v["valid_low_uv"])<=
              d["excitation_err_uv"]+v["voltage_err_uv"] and
              abs(d["sensor_high_uv"]-v["valid_high_uv"])<=
              d["excitation_err_uv"]+v["voltage_err_uv"],"UVLO reference")
        t,u=d["ambient_mc"],d["temp_err_mc"]
        low,high=deployment or (0,60000)
        check(0<u and -55000+u<=t<=150000-u and
              (label!="cold" or t+u<=min(0,low)) and
              (label!="hot" or t-u>=max(60000,high)),"temperature")
        host(row,Decimal(str(meta["measured_bounds"]["installed_limit_psi"]))*1000,
             boot,meta["calibration_crc"])
        if label=="installed":
            port_steps(row["steps"])
        else:
            check(row["steps"]=={},"unexpected steps")
    for i,row in enumerate(w):
        owner=read(root,row["scope"]+".owner.json")
        check(type(owner) is dict and type(owner.get("slot")) is int and
              owner==dict(step="A07",slot=i,index=key),"waveform ownership")
    return extra


def verify(folder,meta,token,proof,station,foreign,load_index):
    root=vault(folder)
    w=read(root,load_index+".json",load_index)["windows"][0]["samples"]
    deployed=(w["supported_cold_mc"],w["supported_hot_mc"])
    return verify_index(root,meta,token,proof,station,foreign,deployed)


def draft(meta,token):
    cases=[]
    for name in PROFILES:
        prefix="CAL BOOT "+challenge(meta,token,name) if name!="installed" else "phase begin"
        cases.append(dict(profile=name,boot=prefix,uart="",raw="",checks=dict.fromkeys(FLAGS),
               values=dict.fromkeys(FIELDS),protection=dict.fromkeys(LIMITS),
               steps={pin:{k:dict.fromkeys(PORT) for k in PULSES}for pin in PINS}
                       if name=="installed" else {}))
    return dict(profiles=cases)


def stage(meta,token,station,phase,sheet,output):
    from interlock_prepare import copy_raw,dump,write
    check(output.is_absolute() and output.resolve()==output and not output.exists(),
          "fresh output")
    check(phase.keys()=={"context","begin","finish"} and
          phase["context"].get("purpose")=="installed","complete installed phase")
    check(sheet.keys()=={"profiles"} and len(sheet["profiles"])==len(PROFILES),"profile count")
    with tempfile.TemporaryDirectory(dir=output.parent) as folder:
        path=Path(folder)
        raw=path/"raw"
        raw.mkdir()
        records=[]
        for row in sheet["profiles"]:
            r=row.copy()
            f=Path(r.pop("raw"))
            check(f.is_absolute() and f.resolve()==f and "scope" not in r,"raw path")
            r["scope"]=copy_raw(f,raw)
            records.append(r)
        data=dump(dict(identity=bind(meta,token,phase),profiles=records))
        key=sha256(data).hexdigest()
        write(raw,key+".json",data)
        for i,r in enumerate(records):
            write(raw,r["scope"]+".owner.json",dump(dict(step="A07",slot=i,index=key)))
        signed=dict(phase,oil_index=key)
        verify_index(raw,meta,token,signed,station)
        write(path,"phase",dump(signed))
        check(not output.exists(),"output collision")
        os.rename(path,output)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run",type=Path)
    parser.add_argument("--draft",type=Path)
    parser.add_argument("--station",type=Path)
    parser.add_argument("--phase",type=Path)
    parser.add_argument("--sheet",type=Path)
    parser.add_argument("--output",type=Path)
    args=parser.parse_args()
    def load(path):
        return json.loads(path.read_bytes(),object_pairs_hook=unique)
    meta=load(args.run)
    token=meta["artifacts"]["loom"]["acquisition_id"]
    if args.draft and not any((args.station,args.phase,args.sheet,args.output)):
        with args.draft.open("x") as fp:
            json.dump(draft(meta,token),fp,indent=2)
    elif not args.draft and all((args.station,args.phase,args.sheet,args.output)):
        stage(meta,token,load(args.station),load(args.phase),load(args.sheet),args.output)
        print("A07 raw files staged. Traveler binding and human review still required. HOLD.")
    else:
        parser.error("choose --draft or --station --phase --sheet --output")
