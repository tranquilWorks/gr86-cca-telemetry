"""A01 independent load survey with synthetic measurements. No authorization."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import sys
import tempfile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"operator"))
import fuse_sweep as fs


def wave(label,name,t=101000000):
    def branch(p,r,h):
        return dict(peak_ua=p,rms_ua=r,hot_rms_ua=h-10000,roll100_ua=h-10000,
                    ripple_pp_ua=12000,error_ua=10000,hot_limit_ua=h,
                    i2t_a2ns=r*r*t//10**12,pulse_a2ns=10000,
                    pulse_error_a2ns=500,pulse_limit_a2ns=10500)
    return dict(phase=label,raw=name,
        samples=dict(first_ns=-1000,last_ns=t-1000,time_error_ns=1000,voltage_error_uv=1000,
            raw_low_uv=12001000,raw_high_uv=15999000,local_low_uv=10001000,local_high_uv=15600000,
            box_low_uv=7001000,box_high_uv=35999000,ambient_mc=-32000 if label=="cold_service" else 67000,
            ambient_error_mc=2000,supported_cold_mc=-30000,supported_hot_mc=65000,
            raw_pp_uv=36000,local_pp_uv=25000,box_pp_uv=31000,
            box_peak_ua=883000,box_rms_ua=620000,box_ripple_pp_ua=65000,box_error_ua=10300,
            dips=2 if label=="repeated_dips" else 0,loss=0,clips=0,resets=0,missed_gaps=0,unqualified=0),
        branches=dict(F1=branch(1650000,1000000,1300000),F101=branch(790000,400000,600000),
                      F1101=branch(890000,600000,750000)),
        checks=dict.fromkeys(fs.FLAGS,True))


def verify(root):
    src=root/"raw"
    src.mkdir()
    run,form,post=(src/n for n in ("run","survey","post"))
    output=root/"export"
    token="7"*32
    ids=["COLD","CRANK"]
    boots=dict(COLD="C"*16,CRANK="B"*16)
    meta=dict(serial="NO-UNIT",lot="HOLD",unit="DUMMY",harness="NO-CABLE",board_sha="2"*64,
              logger_sha="4"*64,display_sha="6"*64,design_sha256="7"*64,instrument_record="I",
              channels=dict(reset_and_rail="test"),cycle_ids=ids)
    run.write_text(json.dumps(meta))
    data=dict({k:meta[k]for k in("serial","lot","unit","harness")},
              acquisition_id=token,boots=boots,load_index=None)
    post.write_text(json.dumps(data))
    labels=["cycle/COLD","cycle/CRANK","cold_service","hot_service","touch_ble","repeated_dips","ripple"]
    waves=[wave(key,f"capture-{i}.bin")for i,key in enumerate(labels)]
    for w in waves:
        (src/w["raw"]).write_bytes(b"No hardware "+w["phase"].encode())
    form.write_text(json.dumps(dict(windows=waves)))
    index=fs.stage(run,post,form,output)
    assert index==sha256((output/(index+".json")).read_bytes()).hexdigest()
    times=dict.fromkeys(ids,(0,100998))
    def check(span=times,when=101002):
        fs.verify_files(output,meta,token,boots,index,span,when)
    check()
    count=0
    def fail(reason,fn):
        nonlocal count
        try:fn()
        except ValueError as ex:
            assert str(ex) in ("interlock "+reason,"A01 load "+reason),(reason,str(ex))
            count+=1
        else:raise AssertionError(reason)
    fail("cycle coverage",lambda:check(dict(times,COLD=(-1,100998))))
    fail("cycle coverage",lambda:check(dict(times,CRANK=(0,100999))))
    fail("survey duration",lambda:check(when=101001))
    fail("fresh separate staging directory",lambda:fs.stage(run,post,form,output))
    invalid=root/"rejected"
    def generate():
        fs.stage(run,post,form,invalid)
    def bad(i,reason,fn):
        b=deepcopy(waves)
        fn(b[i])
        form.write_text(json.dumps(dict(windows=b)))
        fail(reason,generate)
        assert not invalid.exists()
    for i in range(len(waves)):
        bad(i,"scope name",lambda w:w.update(raw="../escape"))
        bad(i,"coverage",lambda w:w["checks"].update(raw_no_gaps=False))
        bad(i,"sample fields",lambda w:w["samples"].update(loss=False))
        bad(i,"coverage",lambda w:w["samples"].update(clips=1))
        bad(i,"service voltage",lambda w:w["samples"].update(box_high_uv=35999001))
        bad(i,"coverage",lambda w:w["samples"].update(missed_gaps=1))
        bad(i,"voltage ripple",lambda w:w["samples"].update(box_pp_uv=-1))
        bad(i,"current fields",lambda w:w["branches"]["F1101"].update(rms_ua=True))
        bad(i,"pulse energy F101",lambda w:w["branches"]["F101"].update(pulse_error_a2ns=250))
        bad(i,"hot RMS F1101",lambda w:w["branches"]["F1101"].update(hot_rms_ua=740001))
    bad(2,"temperature",lambda w:w["samples"].update(ambient_mc=-31999))
    bad(3,"temperature",lambda w:w["samples"].update(ambient_mc=66999))
    bad(3,"temperature",lambda w:w["samples"].update(ambient_mc=61999,supported_hot_mc=59000))
    bad(1,"repeated capture",lambda w:w.update(raw=waves[0]["raw"]))
    bad(1,"scope order",lambda w:w.update(phase=waves[0]["phase"]))
    bad(1,"integral or RMS F1",lambda w:w["branches"]["F1"].update(i2t_a2ns=100999000))
    doc=json.loads((output/(index+".json")).read_bytes())
    # A declared warm envelope cannot omit the 0 °C endpoint.
    # The exact quadratic current-error floor rejects the preceding
    # linear approximation, including the final single-count gap.
    cold=deepcopy(doc["windows"][2])
    cold["samples"].update(supported_cold_mc=20000,ambient_mc=-2000)
    fs.inspect_window(output,cold,"cold_service",set())
    cold["samples"].update(ambient_mc=-1999)
    fail("temperature",lambda:fs.inspect_window(output,cold,"cold_service",set()))
    for site in fs.PRIMARY:
        w=deepcopy(doc["windows"][0])
        b=w["branches"][site]
        if site!="F101":
            b.update(pulse_a2ns=100000,pulse_limit_a2ns=110000)
        p,e,t=b["peak_ua"],b["error_ua"],b["pulse_a2ns"]
        minimum=(t*((p+e)**2-p**2)+p**2-1)//p**2
        assert (minimum-1)*p>=2*t*e
        b["pulse_error_a2ns"]=minimum
        fs.inspect_window(output,w,w["phase"],set())
        b["pulse_error_a2ns"]=minimum-1
        fail("pulse energy "+site,lambda:fs.inspect_window(output,w,w["phase"],set()))
    def source(w,k,value):
        b=w["branches"]["F1"]
        b[k+"_ua"]=value
        if k=="hot_rms":
            b["hot_limit_ua"]=1800000
        if k=="rms":
            d=w["samples"]
            b["i2t_a2ns"]=value*value*(d["last_ns"]-d["first_ns"])//10**12
    # Each channel has a separate 10,000 µA error allowance. Reconstruct
    # the full-cycle energy before the RMS trial, so a stale integral cannot
    # cause the intended current-balance rejection.
    for k,limit in (("peak",1710000),("rms",1030000),("hot_rms",1360000),("roll100",1360000)):
        for value in (limit-1,limit):
            w=deepcopy(doc["windows"][0])
            source(w,k,value)
            fs.inspect_window(output,w,w["phase"],set())
        bad(0,"source exceeds branches "+k,lambda w:source(w,k,limit+1))
    for w in doc["windows"]:
        owner=output/(w["scope"]+".owner.json")
        good=owner.read_bytes()
        owner.write_text(json.dumps(dict(index=index,step="A01",slot=False)))
        fail("scope owner",check)
        owner.write_bytes(good)
        path=output/(w["scope"]+".scope")
        raw=path.read_bytes()
        path.write_bytes(raw+b"!")
        fail("waveform digest",check)
        path.write_bytes(raw)
    check()
    print("PASS",count,"independent A01 load refusals and staged energy survey. Synthetic HOLD.")


def run():
    with tempfile.TemporaryDirectory()as td:
        verify(Path(td).resolve())


if __name__=="__main__":
    if not __debug__:raise SystemExit("Assertions required")
    run()
