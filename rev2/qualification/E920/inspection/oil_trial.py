"""Exercise the production A07 packager and reviewer with disposable measurements."""
import copy
import hashlib
import json
import os
import re
from fractions import Fraction
from pathlib import Path
import subprocess
import sys
import tempfile
from unittest.mock import patch

from oil_mock import attach_oil
import oil_capture as oil


def run():
    with tempfile.TemporaryDirectory(prefix="synthetic-scope-") as tmp,patch.dict(
            os.environ,GR86_A08_RAW=tmp):
        here=Path(tmp)
        meta={k:"sample"for k in oil.BIND}
        meta.update(unit="02:00:00:00:00:09",run_id="example",installed_boot="0000000000000003",
                    calibration_crc="AABBCCDD",calibration_sha256="1"*64,media="media",harness="harness",
                    utc_date="2026-01-01",measured_bounds={"installed_limit_psi":1},
                    artifacts={"loom":{"acquisition_id":"e"*32}})
        tok=meta["artifacts"]["loom"]["acquisition_id"]
        station=dict(before_boot="0000000000000001",after_boot="0000000000000002")
        mac=int.from_bytes(bytes.fromhex(meta["unit"].replace(":","")),"little")
        phase=dict(context=dict(purpose="installed"),begin=dict(command="CAL BOOT 0123456789ABCDEF",
                   reply=f'BOOT 0123456789ABCDEF {mac:016X} {meta["installed_boot"]}\n'),finish={})
        bound=json.loads(attach_oil(here,meta,tok,json.dumps(phase)))
        index=bound["oil_index"]
        doc=json.loads((here/(index+".json")).read_bytes())
        assert len(oil.verify_index(here,meta,tok,bound,station))==4
        def cli(*args):
            return subprocess.run([sys.executable,"-B",oil.__file__,here/"run",*args],
                                  capture_output=True,text=True)
        for k,d in (("run",meta),("phase",phase),("station",station)):
            (here/k).write_text(json.dumps(d))
        blank=cli("--draft",here/"sheet")
        assert blank.returncode==0,blank.stderr
        assert json.loads((here/"sheet").read_bytes())==oil.draft(meta,tok)
        sheet=dict(profiles=copy.deepcopy(doc["profiles"]))
        for case in sheet["profiles"]:
            case["raw"]=str(here/(case.pop("scope")+".scope"))
        (here/"sheet").write_text(json.dumps(sheet))
        args=("--phase",here/"phase","--station",here/"station","--sheet",here/"sheet","--output",here/"stage")
        result=cli(*args)
        assert result.returncode==0,result.stderr
        s=here/"stage"
        accepted=json.loads((s/"phase").read_bytes())
        assert len(oil.verify_index(s/"raw",meta,tok,accepted,station))==4
        assert cli(*args).returncode!=0
        n=0
        def fail(why,fn):
            nonlocal n
            try:fn()
            except ValueError as exc:
                assert str(exc)=="A07 oil "+why,(str(exc),why)
                n+=1
                return
            raise AssertionError(why)
        def reject(why,edit):
            body=copy.deepcopy(doc)
            edit(body)
            data=json.dumps(body).encode()
            key=hashlib.sha256(data).hexdigest()
            (here/(key+".json")).write_bytes(data)
            fail(why,lambda:oil.verify_index(here,meta,tok,dict(bound,oil_index=key),station))
        reject("identity",lambda d:d["identity"].update(acquisition_id="a"*32))
        reject("profile count",lambda d:d["profiles"].pop())
        def one(why,action,i=0):
            reject(why,lambda d:action(d["profiles"][i]))
        one("coverage",lambda w:w["checks"].update(load_and_harness=1))
        one("duplicate or missing waveform",lambda w:w.update(scope=doc["profiles"][0]["scope"]),1)
        one("boot binding",lambda w:w.update(boot=doc["profiles"][1]["boot"]))
        one("boot or calibration witness",lambda w:w.update(uart=w["uart"].replace("AABBCCDD","BBCCDDEE")))
        one("rate",lambda w:w.update(uart=w["uart"].replace("rate=2000","rate=20")),3)
        one("stale conversion",lambda w:w.update(uart=w["uart"].replace("sig_us=1747000","sig_us=1739899")))
        one("calibrated pressure",lambda w:w.update(uart=w["uart"].replace("psi10=750","psi10=759")))
        one("before valid excitation",lambda w:w.update(uart=w["uart"].replace("now_us=2200000","now_us=2400000")))
        one("stale conversion",lambda w:w.update(uart=w["uart"].replace("ref_us=1743000","ref_us=1747000")))
        for pin,value in (("gate_low_uv",-5000000),("gate_high_uv",6000000),
                          ("gate_low_uv",-295001),("gate_high_uv",3995001)):
            one("SHDN timing",lambda w:w["values"].update({pin:value}))
        # Keep every relative age, boot identity and firmware field.
        def shifted(line,delta):
            def adjust(m):
                return m[1]+"="+str(int(m[2])+delta)
            out,n=re.subn(r"([a-z]+_us)=([0-9]+)",adjust,line)
            assert n==5
            return out
        old_epoch=copy.deepcopy(sheet)
        for w in old_epoch["profiles"]:
            w["uart"]=shifted(w["uart"],1<<32)
        (here/"sheet").write_text(json.dumps(old_epoch))
        trial=cli(*args[:-1],here/"old-boot")
        assert trial.returncode and "boot predates first power" in trial.stderr
        assert not (here/"old-boot").exists()
        one("boot predates first power",lambda w:w.update(uart=shifted(w["uart"],1<<32)))
        # Independently derive the largest admissible timer and the
        # earliest admissible reference acquisition as rational times.
        fresh=copy.deepcopy(doc["profiles"][0])
        timing=fresh["values"]
        error=timing["edge_ns"]+timing["skew_ns"]
        last=timing["ask_ns"]-error-1
        duration=Fraction(10**9,1000000-timing["drift_ppm"])
        limit=last//duration-1
        def evaluate(shift):
            row=dict(fresh,uart=shifted(fresh["uart"],shift))
            oil.host(row,1000,row["boot"].split()[-1],meta["calibration_crc"])
        evaluate(limit-2200000)
        fail("boot predates first power",lambda:evaluate(limit-2200000+1))
        elapsed=duration*(2200000-1743000+1)
        timing["ask_ns"]=timing["flt_ns"]+2*error-(-elapsed.numerator//elapsed.denominator)+1
        evaluate(0)
        timing["ask_ns"]-=1
        fail("before valid excitation",lambda:evaluate(0))
        print("PASS F1 boot epoch, independent UART cuts and simultaneous conversion refusal")

        expected={"integer measurements":{"edge_ns":True},"invalid observations":{"false_valid":1},
           "time uncertainty":{"skew_ns":0},"C501 C533 effective":{"fresh_nf":11399},
           "warm prebias":{"cold_uv":3751},"dVdT current":{"current_min_na":3769},
           "static load":{"static_ua":831},"port inrush":{"inrush_ua":78901},
           "F1 to excitation":{"high_ns":929999891},"port ramp":{"ramp_start_ns":1220460000},
           "FLT release":{"flt_ns":2712650000},"SHDN timing":{"gate_off_ns":4781},
           "FLT edge":{"logic_rise_ns":2781},"fixture capacitance":{"gate_pf":98},
           "excitation envelope":{"board_low_uv":4909999},"harness drop":{"drop_uv":75001},
           "stimulus sequence":{"fault_seen_ns":3504999781},"temperature":{"ambient_mc":-999},
           "UART interval":{"drift_ppm":0},"valid to dispatch":{"answer_ns":3400000000},
           "three second F1 deadline":{"answer_ns":3500000000,"fault_ns":3501000000}}
        for why,edits in expected.items():
            one(why,lambda w:w["values"].update(edits))
        for key in ("fresh_nf","life_nf","current_min_na","current_max_na","cold_uv","sensor_peak_ua"):
            x={"fresh_nf":11400,"life_nf":9600,"current_min_na":3770,"current_max_na":5530,"cold_uv":-3750,
               "sensor_peak_ua":84900}[key]
            healthy=dict(doc["profiles"][0]["values"],**{key:x})
            oil.startup(healthy)
            try:oil.startup(dict(healthy,**{key:x+(-1 if key in ("fresh_nf","life_nf","current_min_na","cold_uv")else 1)}))
            except ValueError:n+=1
            else:raise AssertionError(key)
        for key,why,val in (("uvlo_uv","UVLO OVP",4810001),("rtn_uv","private RTN",45001),
                            ("dvdt_peak_ua","dVdT discharge",9901),("low3_uv","U502 voltage",-295001),
                            ("over5_uv","U502 voltage",295001),("peak3_ua","U502 input current",981),
                            ("peak5_ua","U502 input current",981)):
            one(why,lambda w:w["protection"].update({key:val}))
        one("port coverage",lambda w:w["steps"].pop("J704"),-1)
        for pin in oil.PINS:
            for label in oil.PULSES:
                for key,why,val in (("effective_nf","socket bypass",379),("rise_ns","load edge",1001),
                                    ("rise_ns","load edge",87 if label.endswith("100ns") else 807),
                                    ("load_ua","load step",75199),("high_uv","socket excitation",5095001)):
                    one(why,lambda w:w["steps"][pin][label].update({key:val}),-1)
        one("waveform ownership",lambda w:w["values"].update(first_ns=-9999999))
        print("PASS",n,"independent A07 pressure refusals, archived scopes and first report timing")
