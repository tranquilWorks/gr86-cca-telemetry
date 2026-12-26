"""Simulated acquisition for isolated station challenges only."""
import hashlib
import json
import os
from pathlib import Path

def attach_oil(folder,meta,token,unbound=None):
    """Negative-test only. Refuse to touch an operator's raw repository."""
    import oil_capture as first
    raw=Path(os.environ["GR86_A08_RAW"])
    assert raw.name.startswith("synthetic-scope-") and not raw.is_symlink()
    def encode(doc):
        return json.dumps(doc,sort_keys=True,separators=(",",":")).encode()
    def store(doc,suffix):
        payload=encode(doc)
        h=hashlib.sha256(payload).hexdigest()
        path=raw/(h+suffix)
        if path.exists():assert path.read_bytes()==payload
        else:
            with path.open("xb") as out:out.write(payload)
        return h
    phase=json.loads(unbound or (folder/"phase").read_bytes())
    who=first.bind(meta,token,phase)
    fixture=first.draft(meta,token)
    code=int.from_bytes(bytes.fromhex(meta["unit"].replace(":","")),"little")
    crc=meta["calibration_crc"]
    for idx,row in enumerate(fixture["profiles"]):
        label=row["profile"]
        nonce=first.challenge(meta,token,label)
        boot=hashlib.sha256(encode([who,label])).hexdigest()[:16].upper()
        rate=2000 if label=="slow" else 20
        if label=="installed":
            boot=meta["installed_boot"]
            response=phase["begin"]["reply"].strip()
        else:
            response=f"BOOT {nonce} {code:016X} {boot}"
        row.pop("raw")
        row.update(scope=store(["NO MEASUREMENTS SYNTHETIC OIL",who,label],".scope"),
                   boot=response,uart=f"Oil first boot={boot} cal={crc} rate={rate} psi10=750 "
                   "ref_us=1743000 sig_us=1747000 calc_us=1749900 done_us=1750000 now_us=2200000",
                   checks=dict.fromkeys(first.FLAGS,True))
        row["values"].update(first_ns=-10000000,last_ns=5000000000,edge_ns=100,skew_ns=10,drift_ppm=100,
          high_ns=900000000,ramp_start_ns=1210000000,ramp_end_ns=2270000000,flt_ns=2700000000,
          ask_ns=3249500000,answer_ns=3264000000,recovered_ns=4100000000,fault_ns=3500000000,
          fault_seen_ns=3502000000,sd_disabled_ns=3550000000,restored_ns=3900000000,
          gate_off_ns=4500,gate_high_uv=1160000,gate_low_uv=340000,gate_rise_margin_ns=50000,
          gate_pf=50,gate_err_pf=3,logic_rise_ns=1800,fault_pf=49,fault_err_pf=2,shdn_mv_per_us=10,
          fresh_nf=14700,life_nf=11200,cap_err_nf=200,cold_uv=3750,current_min_na=3770,
          current_max_na=5510,current_err_na=20,static_ua=800,static_err_ua=20,c507_ua=260,
          inrush_ua=78900,aged_ua=79900,sensor_peak_ua=84400,peak_err_ua=100,
          sensor_low_uv=4970000,sensor_high_uv=5050000,board_low_uv=4940000,board_high_uv=5040000,
          remote_low_uv=4900000,remote_high_uv=5030000,drop_uv=65000,excitation_err_uv=10000,
          pin_err_uv=5000,residual_err_uv=150,pressure_mpsi=75000,pressure_err_mpsi=200,
          ambient_mc=-51000 if label=="cold" else 91000 if label=="hot" else 25000,temp_err_mc=1000,
          missing=0,clipped=0,false_valid=0,faults=0,extra_resets=0,stale=0,ambiguous=0)
        row["protection"].update(uvlo_uv=4690000,ovp_uv=5400000,valid_low_uv=4970000,valid_high_uv=5050000,
          voltage_err_uv=5000,rtn_uv=38000,sink_err_ua=100,dvdt_peak_ua=9800,low3_uv=-50000,low5_uv=-60000,
          over3_uv=190000,over5_uv=180000,peak3_ua=900,peak5_ua=830,clamp_err_ua=20,
          supply_min_uv=1000,sample_err_uv=120,settle_err_ns=200,nominal_dwell_ns=18000000,plus_dwell_ns=16000000,
          minus_dwell_ns=17000000,nominal_span_uv=300,plus_span_uv=560,minus_span_uv=630,
          low2_uv=-18000,low6_uv=-16000,over2_uv=213000,over6_uv=204000,peak2_ua=450,peak6_ua=460,
          sender_set_uv=5300000,reversal_set_uv=100000,bias_set_na=1000,sender_uv=5299300,
          before_uv=-49800,after_uv=50100,bias_err_na=20,bias3_pos_na=998,bias3_neg_na=-995,
          bias5_pos_na=1005,bias5_neg_na=-1002,shutdown_uv_ms=275000,shutdown_err_uv_ms=24000)
        for levels in row["steps"].values():
            for label,d in levels.items():
                d.update(effective_nf=850,error_nf=30,load_ua=75200,load_err_ua=200,
                         rise_ns=92 if label.endswith("100ns") else 990,rise_err_ns=8,
                         low_uv=4940000,high_uv=5040000,error_uv=5000)
    key=store(dict(fixture,identity=who),".json")
    for idx,row in enumerate(fixture["profiles"]):
        owner=raw/(row["scope"]+".owner.json")
        data=encode(dict(step="A07",index=key,slot=idx))
        if owner.exists():assert owner.read_bytes()==data
        else:
            with owner.open("xb") as item:item.write(data)
    phase["oil_index"]=key
    result=encode(phase)
    if unbound is not None:return result
    (folder/"phase").write_bytes(result)
    meta["artifacts"]["phase"]["sha256"]=hashlib.sha256(result).hexdigest()
