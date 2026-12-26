"""Synthetic checks only. Every scope and index lives in disposable directories."""
from copy import deepcopy
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

import card_sag as sag
import interlock_trial as base
from interlock_prepare import dump

count=0


def refuse(why,fn):
    global count
    try:
        fn()
    except ValueError as err:
        assert str(err)==why,(why,str(err))
        count+=1
    else:
        raise AssertionError(why)


def healthy(c):
    target=c["target_ua"]
    load=target if target!=244000 else 243800
    slope=round(load*1e6/8060000)
    error=3
    level={88000:30,183670:63,244000:84,248000:85}[target]
    gate=dict(base.retained("card010",c["speed_khz"]),
              base_pf=7970000,c812_pf=130000,c806_pf=130000,level_err_uv=1000,
              edge_err_ns=2,origin_err_ns=17,trigger_err_uv=10,gate_slew_uv_us=slope,
              slew_floor_uv_us={88000:1100,183670:3000,244000:4200,248000:4300}[target],
              gate_slew_err_uv_us=30,gate_rail_delta_uv=298000)
    opening=-round(224000000/slope)
    gate["switch_idle_ns"]=opening+19
    end=opening-(c["offset_ns"] or 0)
    values=dict(steady_ns=min(opening,end-100)-1000006,path_ns=opening,
                sink_ns=opening+50,level_before_uv=-5000+level,level_after_uv=-5000-level,
                bracket_ns=14,observed_contact_errors=0,pg_min_uv=3320000,
                request_min_uv=3350000,start_ua=183670,load_ua=load,feed_peak_ua=191000,
                current_error_ua=50,timing_error_ns=error,ceff_pf=8060000,ceff_error_pf=1000)
    for k,a,b in (("c201",240000,10000),("c204",233930,6000)):
        release=c["state"]=="release"
        values[k+"_from_ua"]=b if c["state"]=="low" else a
        values[k+"_to_ua"]=a if c["state"]=="high" else b
        values[k+"_start_ns"]=end-100 if release else 0
        values[k+"_end_ns"]=end if release else 0
    bands=[]
    guarded=opening+error+gate["edge_err_ns"]+gate["skew_ns"]+1
    transition=3330000-round(slope*(guarded-opening)/1000)
    for t0,t1,lo,hi in ((values["steady_ns"]-1000,opening,3330000,3330000),
                        (opening,guarded,transition,3330000),
                        (guarded,0,3106000,transition),(0,900,3072000,3106000)):
        bands.append(dict(zip(sag.RAIL,(t0,t1,3370000,3370000,lo,hi,
                                           3370000-hi,3370000-lo),strict=True)))
    return dict(c,event=gate,measure=values,bands=bands,checks=dict.fromkeys(sag.FLAGS,True))


def controls():
    seen=[]
    for c in sag.recipe():
        h=healthy(c)
        d,s,b=h["event"],h["measure"],h["bands"]
        def test(s=s,d=d,b=b):
            return sag.profile(c,d,s,b)
        result=test()
        assert result["delta_upper_uv"]==300000 and result["break_upper_ns"]==391
        assert 42000<result["delivery_upper_uv"]<42500
        seen.append(tuple(c.values()))
    assert len(set(seen))==len(seen)==216
    assert c["offset_ns"]==25000
    for key,value,why in (
        ("ceff_pf",8000999,"effective capacitance"),("ceff_pf",8159001,"effective capacitance"),
        ("ceff_error_pf",0,"effective capacitance"),("current_error_ua",0,"instrument errors"),("observed_contact_errors",1,"held baseline"),
        ("pg_min_uv",2200000,"held baseline"),("request_min_uv",0,"held baseline"),
        ("level_after_uv",-5010,"trigger bracket"),("bracket_ns",15,"trigger bracket"),
        ("sink_ns",s["path_ns"]+6,"path order"),("sink_ns",-17,"path order"),
        ("feed_peak_ua",243951,"upstream load"),("feed_peak_ua",248000,"upstream load"),
        ("load_ua",183670,"socket load"),("start_ua",180000,"socket load"),
        ("steady_ns",s["steady_ns"]+1,"settled prehistory"),
        ("c201_from_ua",10000,"host step"),("c204_to_ua",6061,"host step"),
        ("c201_start_ns",s["c201_start_ns"]-5,"host slew")):
        refuse("U801 "+why,lambda:test(s=dict(s,**{key:value})))
    for key,value,why in (
        ("switch_idle_ns",s["path_ns"]+35,"U801 path order"),
        ("level_err_uv",1001,"interlock veto rail mismatch"),
        ("origin_err_ns",18,"U801 instrument errors"),
        ("through_ns",2500,"interlock nonpositive rail slack"),
        ("gate_rebound",1,"interlock veto mask or continuity"),
        ("gate_early",1,"interlock veto mask or continuity"),
        ("link_rx_hold_ps",50,"interlock SD link host aperture"),
        ("trigger_err_uv",80,"interlock trigger uncertainty"),
        ("gate_slew_uv_us",30300,"U801 slew and charge disagree"),
        ("gate_slew_err_uv_us",232,"U801 socket slew"),
        ("base_pf",7739700,"U801 effective capacitance"),
        ("core75_ns",20,"U801 held baseline"),
        ("clock_supply_max_uv",3459001,"U801 socket ceiling"),
        ("gate_rail_delta_uv",298001,"interlock veto rail mismatch"),
        ("host_rises",202,"U801 clock count")):
        refuse(why,lambda:test(d=dict(d,**{key:value})))
    for change in (-1,1):
        def shifted(offset):
            shifted=dict(s)
            for name in ("c201","c204"):
                for key in ("_start_ns","_end_ns"):
                    shifted[name+key]+=offset*change
            shifted["steady_ns"]-=100
            return shifted
        test(s=shifted(14))
        refuse("U801 release offset",lambda:test(s=shifted(15)))
    moved=dict(s,c204_start_ns=s["c204_start_ns"]+7,c204_end_ns=s["c204_end_ns"]+7)
    refuse("U801 host alignment",lambda:test(s=moved))
    # Change only the positive delivery maximum. All of these still
    # clear the absolute mismatch limit. Include an interval starting
    # at the nominal high-Z marker, when the break may still be pending.
    for i in (0,1):
        for extra in (0,1,22000):
            bands=deepcopy(b)
            p=bands[i]
            p.update(source_max_uv=p["card_min_uv"]+48000+extra,delta_max_uv=48000+extra)
            if not extra:
                assert test(b=bands)["delivery_upper_uv"]==50000
            else:
                refuse("U801 pre-cut delivery",lambda:test(b=bands))
    late=deepcopy(b)
    late[1]["end_ns"]-=1
    late[2]["start_ns"]-=1
    refuse("U801 pre-cut delivery",lambda:test(b=late))
    reverse=dict(b[0],card_max_uv=3440000,delta_min_uv=-70000)
    assert test(b=[reverse,*b[1:]])["delivery_upper_uv"]<42500
    # A compliant 244 mA peak can still miss the historical V=IR screen.
    a=s["current_error_ua"]
    assert test(s=dict(s,feed_peak_ua=242130-a))["screen_upper_nv"]==49999845
    for ua in (242131,244000):
        refuse("U801 206.5 mOhm delivery screen",lambda:test(s=dict(s,feed_peak_ua=ua-a)))
    for changes,why in ((dict(delta_max_uv=298001,card_min_uv=3071999),"absolute rail mismatch"),
                        (dict(delta_max_uv=297999),"impossible simultaneous delta"),
                        (dict(start_ns=1),"rail gap"),(dict(end_ns=376),"missing rail interval"),
                        (dict(source_max_uv=3459001),"local rail")):
        refuse("U801 "+why,lambda:test(b=[*b[:-1],dict(b[-1],**changes)]))
    # The diode-fed C806 is not an extra reservoir after opening.
    refuse("U801 effective capacitance",lambda:test(d=dict(d,base_pf=7900000)))
    refuse("U801 instrument errors",lambda:test(d=dict(d,level_err_uv=1001,gate_rail_delta_uv=297998)))
    # At 4300 uV/us over 34 ns the guarded voltage drop must be
    # at least 146.2 uV, i.e. 147 integer uV. A 146 uV pair fails.
    test(s=dict(s,level_before_uv=-4918))
    refuse("U801 trigger bracket",lambda:test(s=dict(s,level_before_uv=-4919)))
    sag.profile(c,dict(d,bus_open_ns=780),s,b)
    refuse("interlock veto signal isolation",lambda:test(d=dict(d,bus_open_ns=781)))
    refuse("U801 integer fields",lambda:test(s=dict(s,observed_contact_errors=False)))
    refuse("U801 integer fields",lambda:test(s=dict(s,unknown=0)))
    c=next(sag.recipe())
    h=healthy(c)
    refuse("U801 stationary host",lambda:sag.profile(c,h["event"],
           dict(h["measure"],c201_to_ua=10000),h["bands"]))
    # 244 mA and 8.16 uF overlap above 30 mV/us only if charge or
    # measurement supports it. Do not award the requested nominal.
    c=next(c for c in sag.recipe() if c["target_ua"]==244000)
    h=healthy(c)
    d=dict(h["event"],base_pf=8100000,gate_slew_uv_us=29903,slew_floor_uv_us=4200)
    s=dict(h["measure"],ceff_pf=8159000,load_ua=244000)
    refuse("U801 socket slew",lambda:sag.profile(c,d,s,h["bands"]))
    sag.profile(c,dict(d,gate_slew_uv_us=30050),dict(s,load_ua=245200),h["bands"])


def exercise(root):
    work=root/"run"
    work.mkdir()
    run=work/"run.json"
    vault=root/"waveforms"
    os.environ["GR86_A08_RAW"]=str(vault)
    os.environ["GR86_I05_CUSTODY"]=str(root/"independent")
    meta=dict({k:"synthetic-"+k for k in sag.gate.BIND},artifacts=dict(
        interruption_review=dict(acquisition_id="3"*32)))
    meta.update(sag.product.run_fields())
    run.write_bytes(dump(meta))
    base.rows(work/"controls.csv")
    indices=base.prep.stage(run,work/"controls.csv",vault)
    cuts="phase,t_us,interlock_index\n"+"".join(f"{p},0,{k}\n" for p,k in indices.items())
    for name,b in (("power_cuts",cuts.encode()),("interruption_review",b"synthetic only")):
        (work/name).write_bytes(b)
        meta["artifacts"].setdefault(name,{}).update(file=name,sha256=sha256(b).hexdigest())
    run.write_bytes(dump(meta))
    doc=sag.audit(run)
    assert len(doc["cases"])==216
    for i,(case,c) in enumerate(zip(doc["cases"],sag.recipe(),strict=True)):
        b=dump(["synthetic supplemental",i,c])
        sha=sha256(b).hexdigest()
        (vault/(sha+".scope")).write_bytes(b)
        case.update(healthy(c),scope=sha)
    def save(obj):
        b=dump(obj)
        key=sha256(b).hexdigest()
        path=vault/(key+".json")
        path.write_bytes(b)
        for i,case in enumerate(obj["cases"]):
            (vault/(case["scope"]+".owner.json")).write_bytes(dump(dict(slot=i,index=key,
                parent=obj["run_sha256"],step="A08-U801")))
        return path
    index=save(doc)
    result=sag.audit(run,index)
    peak=max(x["bands"][1]["delta_max_uv"]+2000 for x in doc["cases"])
    assert result==dict(index=index.stem,cases=216,disposition="HOLD",
                        maximum=dict(delta_upper_uv=300000,delivery_upper_uv=peak,break_upper_ns=391,
                                     feed_upper_ua=191050,screen_upper_nv=39451825))
    def cli(key):
        return subprocess.run([sys.executable,"-B",sag.__file__,str(run),str(key)],
                              text=True,capture_output=True)
    good=cli(index)
    assert good.returncode==0 and json.loads(good.stdout)==result,good.stderr
    adverse=deepcopy(doc)
    adverse["cases"][-1]["bands"][0].update(source_max_uv=3400000,delta_max_uv=70000)
    refused=cli(save(adverse))
    assert refused.returncode!=0 and refused.stderr.rstrip().endswith("ValueError: U801 pre-cut delivery")
    print("PASS pre-cut 50 mV with opposing errors, 72 mV CLI refusal and original 300 mV whole-event limit")
    index=save(doc)
    raw=doc["cases"][-1]["scope"]
    owner=vault/(raw+".owner.json")
    scope=vault/(raw+".scope")
    def replay():
        return sag.audit(run,index)
    for path,why in ((owner,"U801 scope owner"),(scope,"interlock waveform digest"),
                     (index,"interlock index digest"),(work/"power_cuts","U801 parent artifact"),
                     (work/"interruption_review","U801 parent artifact")):
        data=path.read_bytes()
        path.write_bytes(b"{}" if path==owner else data+b" ")
        refuse(why,replay)
        path.write_bytes(data)
    original=run.read_bytes()
    run.write_bytes(dump(dict(meta,board_sha="a"*64)))
    refuse("U801 parent identity",replay)
    run.write_bytes(original)
    for field,value,why in (("target_ua",True,"slot order"),("offset_ns",1,"slot order"),
                            ("scope",doc["cases"][0]["scope"],"reused waveform"),
                            ("checks",{},"witnesses")):
        bad=deepcopy(doc)
        bad["cases"][-1][field]=value
        if field=="scope":
            bad["cases"][0]["scope"],bad["cases"][-1]["scope"]=raw,value
            data=json.loads((vault/(indices["mount"]+".json")).read_bytes())
            bad["cases"][-1]["scope"]=data["cases"][-1]["raw_sha256"]
            # Do not modify an original owner file while testing reuse.
            orig=vault/(bad["cases"][-1]["scope"]+".owner.json")
            old=orig.read_bytes()
        index=save(bad)
        if field=="scope":
            orig.write_bytes(old)
        refuse("U801 "+why,replay)
    index=save(dict(doc,cases=doc["cases"][:-1]))
    refuse("U801 parent or inventory",replay)
    index=save(doc)
    replay()


if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("Assertions required")
    controls()
    with tempfile.TemporaryDirectory() as scratch:
        exercise(Path(scratch).resolve())
    print("PASS 216 U801 opening captures, 42 retained A08 files and",count,"refusals. Synthetic HOLD.")
